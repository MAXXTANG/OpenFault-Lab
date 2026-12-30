"""Explicit experimental framed audio capture. Corruption invalidates the session (MIT)."""
from datetime import datetime, timezone
import json
import hashlib
from pathlib import Path
import struct
import time
import zlib
from .events import validate, Continuity
from .pipeline import dump
from .session import MarkerState
from .wav import CheckpointWav

HEADER = struct.Struct("<4sBBHIII")


def check_interruption(frames, interrupted):
    """A signalled dashboard worker stop must not become a clean raw EOF."""
    yield from frames
    if interrupted():
        raise InterruptedError("Raw dashboard interrupted by SIGTERM")


class FrameError(ValueError):
    def __init__(self, message, category="framing_errors"):
        super().__init__(message)
        self.category = category


def serial_reader(device):
    def read(count):
        data = device.read(count)
        if not data:
            raise FrameError("Serial timeout/disconnect before requested capture endpoint")
        return data
    return read


def serial_frames(device, output, seconds, stop=lambda: False, boot_timeout=120):
    """Retain pre-boot serial bytes separately; strict framing begins at a CRC-valid v2 boot."""
    output = Path(output)
    pending = bytearray()
    digest = hashlib.sha256()
    stats = {"discarded_pre_boot_bytes": 0, "invalid_boot_candidates": 0,
             "method": "Explicit startup alignment only; no recovery or dropping after validated raw boot"}
    started = time.monotonic()
    aligned = False
    def discard(stream, n):
        data = pending[:n]; stream.write(data); digest.update(data)
        del pending[:n]
        stats["discarded_pre_boot_bytes"] += n
        if stats["discarded_pre_boot_bytes"] > 2*1024*1024:
            raise FrameError("Excessive pre-boot serial bytes")
    try:
        with (output/"startup_prefix.bin").open("xb") as prefix:
            while True:
                if stop() or time.monotonic()-started > boot_timeout:
                    raise FrameError("Raw boot not observed before startup deadline")
                if len(pending) >= 4:
                    at = pending.find(b"OFR2")
                    if at < 0:
                        discard(prefix, len(pending)-3)
                    elif at:
                        discard(prefix, at)
                    elif len(pending) >= HEADER.size:
                        magic, kind, bits, count, seq, length, crc = HEADER.unpack(pending[:HEADER.size])
                        if kind != 2 or bits != 0 or count != 0 or seq != 0 or not 0 < length <= 3072:
                            stats["invalid_boot_candidates"] += 1; discard(prefix, 1); continue
                        if len(pending) >= HEADER.size+length:
                            payload = bytes(pending[HEADER.size:HEADER.size+length])
                            valid_crc = zlib.crc32(payload, zlib.crc32(pending[:16])) == crc
                            try:
                                boot = json.loads(payload)
                            except (ValueError, UnicodeError):
                                boot = None
                            if not valid_crc or not isinstance(boot, dict) or boot.get("type") != "boot" or boot.get("v") != 2 or boot.get("raw_capture") is not True:
                                stats["invalid_boot_candidates"] += 1; discard(prefix, 1); continue
                            del pending[:HEADER.size+length]
                            stats["boot_wait_seconds"] = time.monotonic()-started
                            stats["prefix_sha256"] = digest.hexdigest()
                            aligned = True
                            break
                chunk = device.read(4096)
                if chunk:
                    pending.extend(chunk)
    finally:
        if not aligned and pending:
            with (output/"startup_prefix.bin").open("ab") as prefix:
                discard(prefix, len(pending))
        stats["prefix_sha256"] = digest.hexdigest()
        (output/"startup.json").write_text(json.dumps(stats, indent=2)+"\n")
    boot_started = time.monotonic()
    yield kind, bits, count, seq, payload
    strict = serial_reader(device)
    def buffered(n):
        if pending:
            data = bytes(pending[:n]); del pending[:n]; return data
        return strict(n)
    yield from read_frames(buffered, lambda: stop() or time.monotonic()-boot_started >= seconds)


def encode(kind, bits, count, seq, payload):
    header = struct.pack("<4sBBHII", b"OFR2", kind, bits, count, seq, len(payload))
    crc = zlib.crc32(payload, zlib.crc32(header))
    return header+struct.pack("<I", crc)+payload


def read_frames(reader, stop=lambda: False):
    def exact(n, eof=False):
        data = bytearray()
        while len(data) < n:
            part = reader(n-len(data))
            if not part:
                if eof and not data:
                    return None
                raise FrameError("Truncated frame or serial timeout")
            data.extend(part)
        return bytes(data)
    while True:
        header = exact(HEADER.size, eof=True)
        if header is None:
            return
        magic, kind, bits, count, seq, length, crc = HEADER.unpack(header)
        if magic != b"OFR2" or kind not in (1, 2) or not 0 < length <= 3072:
            raise FrameError("Invalid frame header; no automatic resynchronization")
        if ((kind == 1 and (bits not in (16, 24) or count != 1024 or length != count*(bits//8))) or
                (kind == 2 and (bits != 0 or count != 0))):
            raise FrameError("Inconsistent frame type/length")
        payload = exact(length)
        if zlib.crc32(payload, zlib.crc32(header[:16])) != crc:
            raise FrameError("CRC mismatch", "crc_errors")
        yield kind, bits, count, seq, payload
        # Timed serial capture ends after an audio/feature pair, never inside a frame.
        if stop() and kind == 2 and "seq" in json.loads(payload):
            return


def spike_payload(seq, count, bits):
    payload = bytearray()
    for i in range(count):
        value = (((seq*1024+i)*1664525+1013904223) & 0xffffff)-8388608
        if bits == 16:
            value = (abs(value)//256)*(-1 if value < 0 else 1)
        payload.extend(value.to_bytes(bits//8, "little", signed=True))
    return bytes(payload)


def capture(frames, output, metadata, source="microphone", expect_spike=False, on_event=lambda row: None,
            markers=lambda: [], started=None, stop_markers=lambda: None):
    """Abort on the first error. WAV remains a contiguous valid prefix, never a splice."""
    if metadata.get("raw_capture") is not True or metadata.get("schema_version") != 2:
        raise ValueError("Experimental metadata must declare raw capture and schema 2")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    summary = dict(metadata, source=source, capture_kind="experimental_raw", complete=False, valid_for_evaluation=False,
                   audio_integrity_valid=False,
                   crc_errors=0, framing_errors=0, missing_audio_frames=0, missing_json_frames=0,
                   pattern_errors=0, audio_frames=0, feature_events=0, error=None, raw_capture=True,
                   clipped_samples=0, overruns=0, boot_events=0, calibration_resets=0,
                   calibration_failures=0, baseline_valid=None,
                   publication="private_unreleased", segments=[{"wav": "audio.wav", "valid": False}])
    started = time.monotonic() if started is None else started
    marker_state = MarkerState()
    continuity = Continuity()
    boot = None
    pending_audio = None
    previous_audio = previous_json = None
    wav = None
    capture_error = None
    finalize_error = None
    first_audio_time = last_audio_time = None
    def sequence(current, previous, counter):
        if previous is not None:
            delta = (current-previous) % 2**32
            if delta != 1:
                summary[counter] += delta-1 if 1 < delta < 2**31 else 1
                raise FrameError("Missing/duplicate/backward " + counter)
        return current
    try:
        with (output/"events.jsonl").open("x", encoding="utf-8") as events:
            for kind, bits, count, seq, payload in frames:
                for row in markers():
                    marker_state.apply(row["event"])
                    events.write(json.dumps(row, allow_nan=False)+"\n"); events.flush()
                if kind == 2:
                    previous_json = sequence(seq, previous_json, "missing_json_frames")
                    if len(payload) > 4096:
                        raise FrameError("Oversized JSON frame")
                    event = json.loads(payload)
                    event_kind = validate(event, source, allow_raw=True)
                    continuity.update(event, event_kind)
                    if event_kind == "boot":
                        if boot is not None or summary["audio_frames"]:
                            raise FrameError("A reset splits the experiment; start a new session")
                        if event.get("v") != 2 or not event["raw_capture"] or event["transport_spike"] != expect_spike:
                            raise FrameError("Wrong experimental firmware mode")
                        boot = event
                        summary["boot_events"] += 1
                        summary.update(sample_rate_hz=boot["sample_rate"], raw_bits=boot["raw_bits"], schema_version=2,
                                       reset_flags=boot["reset_flags"], transport_spike=expect_spike, baud=boot["baud"])
                        wav = CheckpointWav(output/"audio.wav", boot["raw_bits"], boot["sample_rate"])
                    elif boot is None:
                        raise FrameError("Start capture before the boot header")
                    row = {"host_elapsed_ms": round((time.monotonic()-started)*1000, 3),
                           "host_time_utc": datetime.now(timezone.utc).isoformat(), "event": event}
                    events.write(json.dumps(row, allow_nan=False)+"\n"); events.flush()
                    on_event(row)
                    if event_kind == "features":
                        if pending_audio != event["seq"] or event["v"] != 2 or event["sample_rate_hz"] != boot["sample_rate"]:
                            raise FrameError("Audio/feature sequence or clock mismatch")
                        pending_audio = None
                        summary["feature_events"] += 1
                        summary["clipped_samples"] += event["clipped"]
                    elif event_kind == "calibration_reset":
                        summary["calibration_resets"] += 1
                        summary["baseline_valid"] = None
                    elif event_kind == "calibration_summary":
                        summary["calibration_summary"] = event
                        summary["baseline_valid"] = event["valid"]
                        summary["calibration_failures"] += not event["valid"]
                    summary["overruns"] = max(summary["overruns"], event.get("overruns", 0))
                    if event_kind == "error" or event.get("overruns", 0):
                        raise FrameError("Device error, overrun or invalid calibration")
                else:
                    if boot is None or bits != boot["raw_bits"] or pending_audio is not None:
                        raise FrameError("Audio without matching boot/feature event")
                    previous_audio = sequence(seq, previous_audio, "missing_audio_frames")
                    if expect_spike and payload != spike_payload(seq, count, bits):
                        summary["pattern_errors"] += 1
                        raise FrameError("Spike pattern mismatch")
                    wav.writeframesraw(payload)
                    summary["audio_frames"] += 1
                    pending_audio = seq
                    now = time.monotonic()
                    first_audio_time = now if first_audio_time is None else first_audio_time
                    last_audio_time = now
            if boot is None or not summary["audio_frames"] or pending_audio is not None:
                raise FrameError("Empty capture or audio without final feature")
            if continuity.missing:
                raise FrameError("Feature sequence gaps")
            summary["complete"] = summary["audio_integrity_valid"] = True
            summary["valid_for_evaluation"] = summary["baseline_valid"] is True
            summary["segments"][0]["valid"] = True
    except BaseException as error:
        capture_error = error
        summary["error"] = str(error) or "interrupted"
        if isinstance(error, FrameError):
            summary[error.category] += 1
        raise
    finally:
        def failed_finalization(key, error):
            nonlocal finalize_error
            summary[key] = f"{type(error).__name__}: {error}"
            if getattr(error, "__notes__", None):
                summary[key+"_notes"] = list(error.__notes__)
            summary["complete"] = summary["audio_integrity_valid"] = summary["valid_for_evaluation"] = False
            summary["segments"][0]["valid"] = False
            if summary["error"] is None:
                summary["error"] = summary[key]
            if finalize_error is None:
                finalize_error = error
        try:
            stop_markers()
            # The primary journal is closed here; append queued labels before final metadata.
            remaining_markers = markers()
            if remaining_markers:
                with (output/"events.jsonl").open("a") as events:
                    for row in remaining_markers:
                        marker_state.apply(row["event"])
                        events.write(json.dumps(row, allow_nan=False)+"\n")
        except BaseException as error:
            failed_finalization("marker_finalize_error", error)
        try:
            if wav is not None:
                wav.close()
                summary["wav_sample_frames"] = wav.sample_frames
        except BaseException as error:
            failed_finalization("wav_finalize_error", error)
        summary["host_duration_seconds"] = time.monotonic()-started
        summary["audio_exposure_seconds"] = summary["audio_frames"]*1024/summary.get("sample_rate_hz", 16000)
        summary["first_to_last_audio_host_seconds"] = 0 if first_audio_time is None else last_audio_time-first_audio_time
        summary["feature_sequence_gaps"] = continuity.missing
        summary["labels_complete"] = marker_state.active is None
        summary["active_scene"] = marker_state.active
        try:
            if (output/"startup.json").exists():
                summary["startup_alignment"] = json.loads((output/"startup.json").read_text())
        except BaseException as error:
            failed_finalization("startup_finalize_error", error)
        try:
            dump(output/"session.json", summary)
        except BaseException as error:
            primary = capture_error if capture_error is not None else finalize_error
            if primary is None:
                raise
            if hasattr(primary, "add_note"):
                primary.add_note(f"session.json write failed: {type(error).__name__}: {error}")
        if capture_error is None and finalize_error is not None:
            raise finalize_error
    return summary
