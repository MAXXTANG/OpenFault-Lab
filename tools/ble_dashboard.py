#!/usr/bin/env python3
"""Serve one independent BLE receiver or replay an existing journal on loopback (MIT)."""
import argparse
import contextlib
import json
import os
from pathlib import Path
import signal
import sys
import threading
import time
import uuid
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"host"))
from openfault.server import make_server
from openfault.wireless import Wireless, stamp
import ble_mac


def journal(path):
    """Merge observer times from the matching live session without loading it into RAM."""
    sidecar = path.parent.parent/"markers.jsonl"
    with path.open() as f, contextlib.ExitStack() as stack:
        markers = iter(())
        if path.parent.name == "ble" and path.name == "events.jsonl" and sidecar.is_file():
            markers = map(json.loads, stack.enter_context(sidecar.open()))
        marker = next(markers, None)
        for line in f:
            row = json.loads(line)
            if row["type"] != "summary":
                while marker and stamp(marker) <= stamp(row):
                    yield dict(marker, type="marker")
                    marker = next(markers, None)
            yield row


def replay(session, path, speed):
    previous = None
    deadline = time.monotonic()
    for row in journal(path):
        if session.stop.is_set() or session.restart.is_set():
            return
        if row["type"] != "summary":
            current = stamp(row)
            if speed and previous is not None:
                deadline += max(0, current-previous)/speed
                while time.monotonic() < deadline or session.paused.is_set():
                    if session.stop.is_set() or session.restart.is_set():
                        return
                    if session.paused.is_set():
                        before = time.monotonic()
                        time.sleep(.05)
                        deadline += time.monotonic()-before
                    else:
                        time.sleep(max(0, min(.1, deadline-time.monotonic())))
            previous = current
        session.consume(row)
    session.finish()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--device", type=uuid.UUID)
    source.add_argument("--replay", type=Path)
    source.add_argument("--latest", action="store_true", help="Replay the latest completed dashboard capture")
    parser.add_argument("--seconds", type=int, default=28800)
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--exit-on-end", action="store_true", help="Close the server when capture ends")
    parser.add_argument("--open", action="store_true", help="Open the dashboard in the default browser")
    args = parser.parse_args()
    if args.latest:
        for f in sorted((ROOT/"outputs").glob("**/ble/events.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True):
            summary = f.parent.parent/"summary.json"
            if summary.is_file() and json.loads(summary.read_text()).get("status") == "complete":
                args.replay = f
                break
        if not args.replay:
            parser.error("No completed BLE dashboard capture found in outputs/")
    if not 1 <= args.seconds <= 86400 or not 0 <= args.port <= 65535:
        parser.error("Invalid port or capture duration")
    if args.device and sys.platform != "darwin":
        parser.error("Live capture requires macOS")
    if args.replay and (args.out or not args.replay.is_file()):
        parser.error("Replay requires a readable journal and no output path")
    os.umask(0o077)
    out = (args.out or ROOT/"outputs"/time.strftime("ble-live-%Y%m%d-%H%M%S")) if args.device else None
    session = Wireless(out)
    server = make_server(session, args.port, assets=ROOT/"host/openfault/wireless_web")
    if out:
        out.mkdir(parents=True, exist_ok=False)
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: session.stop.set())
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}/"
    print(url, flush=True)
    if args.open:
        webbrowser.open(url)
    try:
        speed = 0
        while not session.stop.is_set():
            try:
                if out:
                    ble_mac.capture(str(args.device), args.seconds, out/"ble",
                                    on_event=session.consume,
                                    stopping=lambda: session.stop.is_set() or session.stop_receiver.is_set())
                    session.finish()
                else:
                    replay(session, args.replay, speed)
            except (ValueError, KeyError, TypeError, OSError, SystemExit) as exc:
                print(str(exc), file=sys.stderr, flush=True)
                session.finish("capture" if out else "replay")
            if args.exit_on_end:
                break
            while not session.restart.wait(.2) and not session.stop.is_set():
                pass
            if out or session.stop.is_set():
                break
            session.restart.clear()
            session.reset()
            speed = 1
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
    return int(bool(session.error))


if __name__ == "__main__":
    raise SystemExit(main())
