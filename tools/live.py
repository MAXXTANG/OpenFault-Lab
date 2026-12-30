#!/usr/bin/env python3
"""Start the offline-capable USB/replay dashboard on loopback only (MIT)."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import threading
import time
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"host"))
from openfault.live import LiveSession, SerialSource, ReplaySource
from openfault.server import make_server
from openfault.session import load_metadata
from openfault.raw import capture, serial_frames, check_interruption
from openfault.wav import finalize_on_sigterm


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--input", type=Path)
    inputs.add_argument("--port")
    parser.add_argument("--source", choices=("microphone", "synthetic"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--metadata", type=Path)
    parser.add_argument("--elf", type=Path)
    parser.add_argument("--seconds", type=float, default=1800)
    parser.add_argument("--speed", type=float, default=1)
    parser.add_argument("--http-port", type=int, default=8765)
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--raw", action="store_true")
    parser.add_argument("--consent-controlled-audio", action="store_true")
    args = parser.parse_args()
    if not 0 < args.seconds <= 86400 or not 1 <= args.http_port <= 65535:
        parser.error("Invalid time/HTTP port")
    if args.port and not args.metadata:
        parser.error("Serial recording requires --metadata")
    if args.raw and (not args.port or not args.consent_controlled_audio or not args.elf):
        parser.error("--raw requires --port, --elf and --consent-controlled-audio")
    metadata = load_metadata(args.metadata) if args.metadata else {"session_id": "replay_demo", "raw_capture": False}
    if args.port and metadata["raw_capture"] != args.raw:
        parser.error("Metadata raw mode mismatch")
    if args.elf and metadata.get("elf_sha256") != hashlib.sha256(args.elf.read_bytes()).hexdigest():
        parser.error("ELF hash differs from metadata")
    session = LiveSession(args.out, metadata, args.source, replay=bool(args.input), external_writer=args.raw)
    server = make_server(session, args.http_port)
    stop = threading.Event()
    aborted = threading.Event()
    if args.raw:
        def run():
            try:
                import serial
                device = serial.Serial(port=None, baudrate=args.baud, timeout=2, exclusive=True)
                device.dtr = False; device.rts = False; device.port = args.port
                with device:
                    capture(check_interruption(serial_frames(device, args.out, args.seconds, stop.is_set), aborted.is_set),
                            args.out, metadata, args.source, on_event=session.consume,
                            markers=session.drain_markers, started=session.start, stop_markers=session.stop_markers)
            except (ValueError, OSError, ImportError) as error:
                session.error = str(error)
            finally:
                session.finish()
        worker = threading.Thread(target=run)
    else:
        source = ReplaySource(args.input, args.speed, stop) if args.input else SerialSource(args.port, args.seconds, args.baud, stop)
        worker = threading.Thread(target=session.run, args=(source,))
    worker.start()
    print(f"Open http://127.0.0.1:{args.http_port} — {'REPLAY' if args.input else 'LIVE USB'}; outputs: {args.out}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopping the data source and finalizing the session...", flush=True)
    except InterruptedError:
        aborted.set()
        raise
    finally:
        stop.set()
        worker.join(timeout=5)
        server.server_close()


if __name__ == "__main__":
    try:
        with finalize_on_sigterm():
            main()
    except (OSError, ValueError, ImportError) as error:
        sys.exit(f"Dashboard failed: {error}")
