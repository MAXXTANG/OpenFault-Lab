#!/usr/bin/env python3
"""Show and save validated feature-only acoustic telemetry, without raw audio (MIT)."""
import argparse
from contextlib import nullcontext
import json
from pathlib import Path
import sys
import time
from record_events import serial_lines

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"host"))
from openfault.events import record, validate, unwrap


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--port")
    inputs.add_argument("--input", type=Path)
    parser.add_argument("--source", choices=("microphone", "synthetic"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--session-id", required=True)
    parser.add_argument("--device-id", default="nucleo_c5a3zg_01")
    parser.add_argument("--seconds", type=float, default=30)
    parser.add_argument("--baud", type=int, choices=(115200, 230400), default=115200)
    args = parser.parse_args()
    if not 0 < args.seconds <= 86400:
        parser.error("--seconds must be finite, positive, at most 86400")
    if args.out.exists():
        parser.error("--out must be a new directory")
    boundary = {"leading_bytes": 0, "trailing_bytes": 0}
    last_state, last_print = None, -1.0
    def observed(lines):
        nonlocal last_state, last_print
        for line in lines:
            # Parse before displaying. The recorder independently validates before saving.
            if len(line) > 4096:
                raise ValueError("Oversized telemetry event")
            if not line.strip():
                continue
            event = unwrap(json.loads(line))
            kind = validate(event, args.source)
            now = time.monotonic()
            if kind == "features":
                if event["state"] != last_state or now-last_print >= 1:
                    energy = f"{event['rms_milli']:4d}/1000" if event['v'] == 1 else f"{event['rms_dbfs_centi']/100:.2f} dBFS"
                    print(f"{event['seq']:7d}  {event['state']:11s}  RMS {energy}"
                          f"  peak {event['dominant_hz']:4d} Hz  score {event['score_milli']/1000:7.2f}"
                          f"  clipped {event['clipped']}", flush=True)
                    last_print = now
                last_state = event["state"]
            else:
                print(json.dumps(event), flush=True)
            yield line
    manager = serial_lines(args.port, args.seconds, align=True, boundary_stats=boundary,
                           baud=args.baud) if args.port else nullcontext(None)
    try:
        print(f"{args.source.upper()} INPUT — derived features only; no raw audio", flush=True)
        with manager as live:
            if args.port:
                summary = record(observed(live), args.out, args.session_id, args.device_id, args.source, "serial")
            else:
                with args.input.open(encoding="utf-8") as replay:
                    summary = record(observed(replay), args.out, args.session_id, args.device_id, args.source)
        print(f"Saved {summary['feature_events']} events; missing {summary['missing_sequence_events']}; {args.out}")
    finally:
        if args.out.is_dir() and args.port:
            with (args.out/"serial_boundaries.json").open("x") as stream:
                json.dump(boundary, stream, indent=2)
                stream.write("\n")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, UnicodeError) as error:
        sys.exit(f"Monitor failed: {error}")
    except KeyboardInterrupt:
        sys.exit(130)
