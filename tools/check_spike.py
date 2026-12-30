#!/usr/bin/env python3
"""Fail a physical transport spike on insufficient volume/cadence, even with perfect CRC (MIT)."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"host"))
from openfault.events import validate, unwrap
from openfault.spike import assess_spike
from openfault.pipeline import dump
from openfault.raw import spike_payload


def interrupted_analysis(session, metadata_path, elf, rows, events, expected_sha256):
    """Audit preserved evidence without repairing WAV headers or inventing a session."""
    metadata = json.loads(metadata_path.read_text())
    digest = hashlib.sha256(elf.read_bytes()).hexdigest()
    if digest != expected_sha256 or metadata.get("elf_sha256") != digest:
        raise ValueError("Post-hoc ELF/metadata does not match the expected SHA-256")
    boots = [e for e in events if e.get("type") == "boot"]
    if len(boots) != 1 or boots[0].get("mode") != "synthetic" or not boots[0].get("transport_spike"):
        raise ValueError("Post-hoc mode requires one recorded synthetic transport boot")
    boot = boots[0]
    audio = (session/"audio.wav").read_bytes()
    # This recorder writes canonical 44-byte PCM headers. After abrupt termination
    # RIFF/data lengths can be stale; inspect physical bytes only in this explicit mode.
    if (len(audio) < 44 or audio[:4] != b"RIFF" or audio[8:16] != b"WAVEfmt " or
        audio[36:40] != b"data" or struct.unpack_from("<IHHIIHH", audio, 16) !=
            (16, 1, 1, boot["sample_rate"], boot["sample_rate"]*3, 3, 24) or boot["raw_bits"] != 24):
        raise ValueError("Unsupported post-hoc WAV layout (requires canonical mono PCM24)")
    payload = audio[44:]
    stored, trailing = divmod(len(payload), 3072)
    mismatches = sum(payload[i*3072:(i+1)*3072] != spike_payload(i, 1024, 24) for i in range(stored))
    gaps = sum((b["event"]["seq"]-a["event"]["seq"]) % 2**32 != 1 for a, b in zip(rows, rows[1:]))
    summary = dict(metadata, source="synthetic", transport="serial", transport_spike=True,
                   baud=boot["baud"], raw_bits=boot["raw_bits"], complete=False, valid_for_evaluation=False,
                   error="Interrupted capture: final session.json absent", audio_frames=len(rows),
                   feature_events=len(rows), boot_events=len(boots),
                   calibration_resets=sum(e.get("type") == "calibration_reset" for e in events),
                   crc_errors=None, framing_errors=None, missing_audio_frames=None, missing_json_frames=None,
                   pattern_errors=mismatches, feature_sequence_gaps=gaps,
                   overruns=max((e.get("overruns", 0) for e in events), default=0))
    result = assess_spike(summary, rows, expected_sha256)
    result.update(analysis_mode="post_hoc_interrupted_prefix", valid_for_evaluation=False,
                  audio_frame_count_basis="Recorder-validated pairs inferred from feature journal; not persisted WAV count",
                  persisted_audio_frames=stored, persisted_trailing_audio_bytes=trailing,
                  persisted_pattern_mismatches=mismatches,
                  wav_header_data_bytes=struct.unpack_from("<I", audio, 40)[0],
                  physical_wav_data_bytes=len(payload),
                  first_feature_host_seconds=rows[0]["host_elapsed_ms"]/1000 if rows else None,
                  last_feature_host_seconds=rows[-1]["host_elapsed_ms"]/1000 if rows else None,
                  crc_framing_evidence="No recorded failure before interruption; recorder fails immediately. Original wire frames are unavailable for independent CRC replay.",
                  completion_scenario="A full nominal 605 s post-boot capture would pass only if cadence/device-time volume met the corrected rule, integrity counters were zero and final files closed cleanly. Closing a prefix shorter than 600 s still fails duration; missing PCM cannot be recovered by final metadata.",
                  input_sha256={str(p): hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in (session/"events.jsonl", session/"audio.wav", metadata_path, elf)})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", type=Path, required=True)
    parser.add_argument("--expected-elf-sha256", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--post-hoc", action="store_true", help="Analyze an interrupted synthetic prefix; never declares a completed pass")
    parser.add_argument("--metadata", type=Path, help="Original metadata, required with --post-hoc")
    parser.add_argument("--elf", type=Path, help="Original frozen ELF, required with --post-hoc")
    args = parser.parse_args()
    if args.post_hoc and (args.metadata is None or args.elf is None):
        parser.error("--post-hoc requires --metadata and --elf")
    if args.post_hoc and (args.session/"session.json").exists():
        parser.error("Use the normal gate for a session with final metadata")
    rows, events = [], []
    for line in (args.session/"events.jsonl").read_text().splitlines():
        row = json.loads(line); event = unwrap(row)
        validate(event, "synthetic", allow_raw=True)
        events.append(event)
        if "seq" in event:
            rows.append(row)
    if args.post_hoc:
        result = interrupted_analysis(args.session, args.metadata, args.elf, rows, events, args.expected_elf_sha256)
    else:
        summary = json.loads((args.session/"session.json").read_text())
        result = assess_spike(summary, rows, args.expected_elf_sha256)
    dump(args.out, result)
    print(json.dumps(result, indent=2))
    return 0 if result["passed"] else 2


if __name__ == "__main__":
    sys.exit(main())
