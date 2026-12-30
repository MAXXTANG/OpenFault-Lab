#!/usr/bin/env python3
"""Record explicitly consented experimental audio, or check a binary transport spike (MIT)."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"host"))
from openfault.raw import capture, read_frames, serial_frames
from openfault.session import load_metadata
from openfault.wav import finalize_on_sigterm


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--port")
    inputs.add_argument("--input", type=Path, help="Previously captured OFR2 binary stream; not measured serial evidence")
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--elf", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=605)
    parser.add_argument("--baud", type=int, default=921600)
    parser.add_argument("--spike", action="store_true", help="Expect deterministic synthetic transport firmware")
    parser.add_argument("--consent-controlled-audio", action="store_true")
    args = parser.parse_args()
    if not args.spike and not args.consent_controlled_audio:
        parser.error("Explicit --consent-controlled-audio is required for microphone raw capture")
    if not 0 < args.seconds <= 86400:
        parser.error("Invalid --seconds")
    metadata = load_metadata(args.metadata, transport_spike=args.spike)
    if not metadata["raw_capture"]:
        parser.error("Metadata must declare raw_capture=true")
    digest = hashlib.sha256(args.elf.read_bytes()).hexdigest()
    if digest != metadata["elf_sha256"]:
        parser.error("ELF hash differs from metadata")
    source = "synthetic" if args.spike else "microphone"
    metadata.update(transport="serial" if args.port else "binary_replay", source=source)
    if args.port:
        import serial
        # Explicit port; do not send data or toggle DTR/RTS. OS open may still affect lines.
        port = serial.Serial(port=None, baudrate=args.baud, timeout=2, exclusive=True)
        port.dtr = False; port.rts = False; port.port = args.port
        with port:
            summary = capture(serial_frames(port, args.out, args.seconds),
                              args.out, metadata, source, args.spike)
    else:
        with args.input.open("rb") as stream:
            summary = capture(read_frames(stream.read), args.out, metadata, source, args.spike)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    try:
        with finalize_on_sigterm():
            main()
    except (ValueError, OSError, ImportError) as error:
        sys.exit(f"Raw capture failed; inspect the preserved session: {error}")
