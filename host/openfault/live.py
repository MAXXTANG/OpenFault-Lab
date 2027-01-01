"""Transport-independent local live/replay session model and dashboard (MIT)."""
from collections import deque
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import threading
import time
from .events import validate, unwrap, Continuity
from .pipeline import dump
from .session import MarkerState, marker_row, validate_marker, printer_baseline_usable, PRINTER_STD_LIMIT_CENTI

LED_TIMEOUT_S = 2.0


class ReplaySource:
    def __init__(self, path, speed=1.0, stop=None):
        if not math.isfinite(speed) or speed <= 0:
            raise ValueError("Replay speed must be finite and positive")
        self.path, self.speed = Path(path), speed
        self.stop = stop or threading.Event()

    def rows(self):
        previous_time = None
        with self.path.open() as stream:
            for line in stream:
                if self.stop.is_set():
                    return
                if len(line) > 4096:
                    raise ValueError("Oversized replay row")
                if not line.strip():
                    continue
                row = json.loads(line)
                event = unwrap(row)
                elapsed = row.get("host_elapsed_ms", 0) if "event" in row else None
                if elapsed is not None:
                    if previous_time is not None:
                        delay = (elapsed-previous_time)/1000/self.speed
                        if delay < 0:
                            raise ValueError("Replay host time moved backwards")
                        if delay and self.stop.wait(delay):
                            return
                    previous_time = elapsed
                else:
                    if self.stop.wait(.064/self.speed):
                        return
                yield row if "event" in row else {"event": event, "host_elapsed_ms": 0}


class SerialSource:
    def __init__(self, port, seconds, baud=115200, stop=None):
        self.port, self.seconds, self.baud = port, seconds, baud
        self.stop = stop or threading.Event()

    def rows(self):
        import serial
        device = serial.Serial(port=None, baudrate=self.baud, timeout=.5, exclusive=True)
        device.dtr = False; device.rts = False; device.port = self.port
        with device:
            start = time.monotonic()
            pending = bytearray()
            # Attach at the first complete line. Discard exactly one initial partial line if needed.
            first = True
            while time.monotonic()-start < self.seconds and not self.stop.is_set():
                data = device.read(device.in_waiting or 1)
                pending.extend(data)
                if len(pending) > 4096 and b"\n" not in pending:
                    raise ValueError("Oversized serial line")
                while b"\n" in pending:
                    line, _, rest = pending.partition(b"\n")
                    pending = bytearray(rest)
                    if len(line) > 4096:
                        raise ValueError("Oversized serial line")
                    try:
                        event = json.loads(line)
                    except (ValueError, UnicodeError):
                        if first:
                            first = False
                            yield {"leading_boundary_bytes": len(line)+1}
                            continue
                        raise ValueError("Invalid interior serial JSON") from None
                    first = False
                    yield {"host_elapsed_ms": round((time.monotonic()-start)*1000, 3), "event": event}
            # Intentional deadline may cut the final line. Preserve its boundary count in a host event.
            if pending:
                yield {"boundary_bytes": len(pending)}


class LiveSession:
    def __init__(self, output, metadata, source, replay=False, external_writer=False):
        if "printer_model" in metadata and (source != "microphone" or external_writer):
            raise ValueError("Printer sessions require microphone features")
        self.output = Path(output)
        if not external_writer:
            self.output.mkdir(parents=True, exist_ok=False)
        self.metadata = dict(metadata)
        self.source, self.replay, self.external_writer = source, replay, external_writer
        self.lock = threading.RLock()
        self.rows = deque(maxlen=1200)
        self.continuity = Continuity()
        self.markers = MarkerState()
        self.pending_markers = deque()
        self.start = time.monotonic()
        self.started_at = datetime.now(timezone.utc).isoformat()
        self.last_input_ms = 0
        self.feature_count = self.clipped = self.overruns = self.resets = 0
        self.calibration = None
        self.calibration_failures = 0
        self.latest_boot = None
        self.last_feature = None
        self.last_feature_time = None
        self.finished = False
        self.markers_stopped = False
        self.error = None
        self.leading_boundary_bytes = self.trailing_boundary_bytes = 0
        self.stream = None if external_writer else (self.output/"events.jsonl").open("x")
        self._summary()

    def _summary(self, *, persist=True):
        baseline_valid = self.calibration["valid"] if self.calibration else None
        printer = "printer_model" in self.metadata
        baseline_ok = printer_baseline_usable(self.calibration) if printer else baseline_valid is not False
        summary = dict(self.metadata, source=self.source, transport="replay" if self.replay else "serial", started_at=self.started_at,
                       feature_events=self.feature_count, missing_sequence_events=self.continuity.missing,
                       boot_events=self.continuity.boots, calibration_resets=self.resets,
                       overruns=self.overruns, clipped_samples=self.clipped, error=self.error,
                       complete=self.finished and self.error is None and bool(self.feature_count),
                       capture_healthy=self.finished and self.error is None and bool(self.feature_count) and self.continuity.missing == 0 and self.overruns == 0 and baseline_ok,
                       calibration_failures=self.calibration_failures,
                       baseline_valid=baseline_valid,
                       active_scene=self.markers.active, labels_complete=self.markers.active is None,
                       leading_boundary_bytes=self.leading_boundary_bytes, trailing_boundary_bytes=self.trailing_boundary_bytes,
                       provenance="replay_demo" if self.replay else "measured_features")
        if printer:
            summary.update(printer_baseline_usable=baseline_ok, printer_std_limit_centi=PRINTER_STD_LIMIT_CENTI)
        if persist and not self.external_writer:
            temp = self.output/"session.json.tmp"
            temp.write_text(json.dumps(summary, indent=2, allow_nan=False)+"\n")
            temp.replace(self.output/"session.json")
        return summary

    def _append(self, row):
        if self.stream:
            self.stream.write(json.dumps(row, allow_nan=False)+"\n"); self.stream.flush()
        self.rows.append(row)

    def consume(self, row):
        with self.lock:
            if "boundary_bytes" in row:
                self.trailing_boundary_bytes += row["boundary_bytes"]
                return
            if "leading_boundary_bytes" in row:
                self.leading_boundary_bytes += row["leading_boundary_bytes"]
                return
            if not self.replay and not self.external_writer:
                # SerialSource construction/open takes time; markers and features need one clock origin.
                row = dict(row, host_elapsed_ms=round((time.monotonic()-self.start)*1000, 3))
            event = unwrap(row)
            if event.get("type") == "marker":
                if not self.replay:
                    raise ValueError("Firmware cannot provide operator labels")
                validate_marker(event); self.markers.apply(event)
                kind = "marker"
            else:
                # Replaying a raw session's JSON journal never opens or plays its WAV.
                kind = validate(event, self.source, allow_raw=self.external_writer or self.replay)
                if (self.latest_boot and kind == "features" and
                        (self.latest_boot.get("decision") in ("ae_v3", "ae_v4")) != ("phase" in event)):
                    raise ValueError("Boot and feature phase policy differ")
                if ("printer_model" in self.metadata and kind in ("features", "boot") and
                        (event.get("v") != 2 or event.get("raw_capture", False))):
                    raise ValueError("Printer sessions require normal v2 firmware")
                self.continuity.update(event, kind)
            self.last_input_ms = row.get("host_elapsed_ms", 0)
            if kind == "features":
                self.feature_count += 1
                self.last_feature = event
                self.last_feature_time = time.monotonic()
                self.clipped += event["clipped"]
                self.overruns = max(self.overruns, event.get("overruns", 0))
            elif kind == "health":
                self.overruns = max(self.overruns, event["overruns"])
            elif kind == "boot":
                self.latest_boot = event
                self.calibration = None
                self.last_feature = self.last_feature_time = None
            elif kind == "calibration_reset":
                self.resets += 1
                self.calibration = None
                self.last_feature = self.last_feature_time = None
            elif kind == "calibration_summary":
                self.calibration = event
                self.calibration_failures += not event["valid"]
            saved = dict(row, host_time_utc=row.get("host_time_utc", datetime.now(timezone.utc).isoformat()))
            self._append(saved)
            if kind == "error" or self.overruns:
                raise ValueError("Device error or capture overrun")

    def mark(self, scene, edge):
        with self.lock:
            if self.finished or self.error or self.markers_stopped:
                raise ValueError("Session is no longer recording")
            if self.replay:
                raise ValueError("Replay displays existing labels; it cannot create ground truth")
            row = marker_row(scene, edge, self.markers.last_id+1, round((time.monotonic()-self.start)*1000, 3))
            self.markers.apply(row["event"])
            if self.external_writer:
                self.pending_markers.append(row)
            else:
                self._append(row)
            self._summary()
            return row

    def drain_markers(self):
        with self.lock:
            rows = list(self.pending_markers); self.pending_markers.clear()
            for row in rows:
                self.rows.append(row)
            return rows

    def stop_markers(self):
        with self.lock:
            self.markers_stopped = True

    def run(self, source):
        try:
            for row in source.rows():
                self.consume(row)
        except (OSError, ValueError, UnicodeError) as error:
            self.error = str(error)
        finally:
            self.finish()

    def finish(self):
        with self.lock:
            self.finished = True
            self._summary()
            if self.stream:
                self.stream.close(); self.stream = None

    def _indicator(self):
        """Expected normal-v2 LED command, independent of the host's baseline screen."""
        feature = self.last_feature
        age = None if self.last_feature_time is None else time.monotonic() - self.last_feature_time
        pattern = None
        if self.error or self.overruns:
            status = "error"
        elif self.finished and not self.replay:
            status = "ended"
        elif self.source != "microphone" or self.external_writer or self.metadata.get("raw_capture") or (
                self.latest_boot and self.latest_boot.get("raw_capture")):
            status = "unsupported"
        elif feature is None:
            status = "waiting"
        elif feature["v"] != 2:
            status = "unsupported"
        elif not self.replay and age >= LED_TIMEOUT_S:
            status = "stale"
        else:
            status = "replay" if self.replay else "live"
            if self.calibration and not self.calibration["valid"]:
                pattern = "LD2_LD3"
            elif (feature["state"] == "calibrating" and feature.get("phase", "startup") == "startup"
                  and feature["cal_seen"] == feature["cal_target"] and not self.calibration):
                # Attaching after a rejection misses the one-time summary.
                status = "missing_summary"
            else:
                pattern = {"normal": "LD1", "anomaly": "LD2", "calibrating": "LD3"}[feature["state"]]
        return {"status": status, "pattern": pattern,
                "age_ms": round(age * 1000) if age is not None and not self.replay else None}

    def snapshot(self):
        with self.lock:
            # finish() owns the final checkpoint. Late polls must not rewrite it.
            summary = self._summary(persist=not self.finished)
            return {"rows": list(self.rows), "summary": summary, "boot": self.latest_boot,
                    "calibration": self.calibration, "finished": self.finished, "replay": self.replay,
                    "indicator": self._indicator()}
