#!/usr/bin/env python3
"""Build or run the macOS OpenFault BLE receiver. No USB or device writes."""
import argparse
import json
from pathlib import Path
import plistlib
import subprocess
import sys
import tempfile
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "build/ble-mac/OpenFaultBLE.app"
EXE = APP / "Contents/MacOS/OpenFaultBLE"
SOURCES = [ROOT / "host/mac" / f for f in ("Packet.swift", "main.swift")]


def build():
    EXE.parent.mkdir(parents=True, exist_ok=True)
    info = dict(CFBundleExecutable=EXE.name, CFBundleName=EXE.name,
                CFBundleIdentifier="local.openfault.ble", CFBundleVersion="1",
                CFBundlePackageType="APPL", LSUIElement=True,
                NSBluetoothAlwaysUsageDescription="Receive acoustic features from the selected Proteus-IV.")
    (APP/"Contents/Info.plist").write_bytes(plistlib.dumps(info))
    subprocess.run(["swiftc", "-warnings-as-errors", "-O", *SOURCES, "-o", EXE], check=True)
    subprocess.run(["codesign", "--force", "--sign", "-", APP], check=True)
    subprocess.run(["codesign", "--verify", "--strict", APP], check=True)
    print(APP)


def check_capture(device, returncode, reason, summary, scanning):
    if returncode or reason not in ("end", "stopped") or not summary:
        raise SystemExit("Incomplete capture. Check the session and macOS Bluetooth permission.")
    if not scanning:
        raise SystemExit("Bluetooth scan never started. Check Bluetooth power and the OpenFaultBLE permission prompt.")
    if device != "scan" and not summary["received"]:
        raise SystemExit("No valid OpenFault packets. A subscription alone is insufficient.")


def capture(device, seconds, out, *, on_event=None, stopping=None):
    if not EXE.is_file() or any(p.stat().st_mtime > EXE.stat().st_mtime for p in SOURCES):
        raise SystemExit("Run the build subcommand before capture.")
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    print("Session", out.resolve(), flush=True)
    summary = reason = None
    scanning = False
    last_print = 0.0
    prior = None
    with tempfile.TemporaryDirectory() as folder, (out/"events.jsonl").open("x") as log:
        transfer = Path(folder)/"events"
        transfer.touch(mode=0o600)
        stop = Path(folder)/"events.stop"
        proc = subprocess.Popen(["/usr/bin/open", "-n", "-g", "-W", APP, "--args",
                                 device, str(seconds), transfer], start_new_session=True)
        end = time.monotonic() + seconds + 30
        try:
            with transfer.open() as stream:
                while True:
                    try:
                        if stopping and stopping() and not stop.exists():
                            stop.touch()
                            end = time.monotonic()+7
                        done = proc.poll() is not None
                        pos = stream.tell()
                        line = stream.readline()
                        if not line.endswith("\n"):
                            stream.seek(pos)
                            if done:
                                break
                            if time.monotonic() >= end:
                                raise SystemExit("Receiver did not finish within its time limit")
                            time.sleep(.05)
                            continue
                        row = json.loads(line)
                        log.write(line)
                        log.flush()
                        if on_event:
                            on_event(row)
                        if row["type"] == "of_ble_v1":
                            now = time.monotonic()
                            key = row["phase"], row["led"]
                            if key != prior or now-last_print >= 1 or row.get("gap"):
                                print(row["host_time_utc"], *key, row["seq16"],
                                      row["rms_dbfs"], "dBFS", row["score_milli"]/1000,
                                      "boot", row["boot_cal_pct"], "%", "gap", row.get("gap","-"),
                                      flush=True)
                                prior, last_print = key, now
                        else:
                            print(line.rstrip(), flush=True)
                            if row["type"] == "scanning":
                                scanning = True
                            elif row["type"] == "summary":
                                summary = row
                            if row["type"] == "end":
                                reason = row["reason"]
                    except KeyboardInterrupt:
                        stop.touch()
                        end = time.monotonic()+5
        finally:
            stop.touch()
            if proc.poll() is None:
                proc.wait(timeout=5)
    check_capture(device, proc.returncode, reason, summary, scanning)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest="mode", required=True)
    commands.add_parser("build")
    for name in ("scan", "receive"):
        command = commands.add_parser(name)
        if name == "receive":
            command.add_argument("identifier", type=uuid.UUID, help="Exact CoreBluetooth peripheral UUID")
        command.add_argument("--seconds", type=int, default=12 if name == "scan" else 120)
        command.add_argument("--out", type=Path, help="New directory, defaults to outputs/")
    args = p.parse_args()
    if sys.platform != "darwin":
        p.error("Requires macOS")
    if args.mode == "build":
        build()
        return
    if not 1 <= args.seconds <= 86400:
        p.error("Use 1 to 86400 seconds")
    out = args.out or ROOT/"outputs"/time.strftime("ble-"+args.mode+"-%Y%m%d-%H%M%S")
    capture(str(getattr(args, "identifier", "scan")), args.seconds, out)


if __name__ == "__main__":
    main()
