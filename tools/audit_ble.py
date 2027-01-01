#!/usr/bin/env python3
"""Compare one Mac BLE trial against an overlapping, continuous acoustic phase USB journal (MIT)."""
import argparse
from datetime import datetime
import json
from pathlib import Path

from phase_replay import records
from openfault.events import unwrap


def same(usb, ble):
    if "phase" not in usb or usb["cal_target"] != 436:
        raise ValueError("Need acoustic phase USB telemetry")
    return (ble["phase"] == usb["phase"] and ble["state"] == usb["state"]
            and ble["score_milli"] == min(65535, usb["score_milli"])
            and ble["boot_cal_pct"] == usb["cal_seen"]*100//436
            and ble["clipped"] == bool(usb["clipped"])
            and abs(ble["rms_dbfs"]*100-usb["rms_dbfs_centi"]) <= 50
            and len(ble["bands_dbfs"]) == 12
            and all(abs(100*b-max(-12600, u)) <= 100 for b, u in
                    zip(ble["bands_dbfs"], usb["bands_dbfs_centi"], strict=True)))


def align_boot(reference, event, last, last_time):
    """A single early subscription anchors 16-bit sequences to a continuous USB boot."""
    seq = event["seq16"]
    when = datetime.fromisoformat(event["host_time_utc"].replace("Z", "+00:00")).timestamp()
    if type(seq) is not int or not 0 <= seq < 65536:
        raise ValueError("Invalid sequence")
    if last is None:
        if seq >= 460 or event["phase"] != "startup":
            raise ValueError("First notification must arrive during initial calibration")
        n = seq
    else:
        if not 0 <= when-last_time <= 3:
            raise ValueError("Clock discontinuity or stale stream")
        delta = (seq-last) % 65536
        if not 0 < delta < 32768 or delta != event["gap"]+1:
            raise ValueError("Ambiguous wrap or inconsistent gap")
        n = last + delta
    for row, reset in reference:
        if reset:
            raise ValueError("Calibration reset during trial")
        if row["seq"] == n:
            return row, when
    raise ValueError("BLE outside USB reference")


def audit(usb, wireless, from_boot=False, revision_c=False, revision_d=False, v4=False):
    if (revision_c or revision_d or v4) and not from_boot:
        raise ValueError("Revision check requires USB from boot")
    reference = {}
    health = {}
    last_time = None
    if from_boot:
        def observe():
            for line in usb:
                item = unwrap(json.loads(line))
                if item.get("type") == "health":
                    health.clear()
                    health.update(item)
                yield line
        stream = records(observe(), verify=True, revision_c=revision_c, revision_d=revision_d, v4=v4)
    else:
        for row, _ in records(usb, verify=False):
            seq = row["seq"] & 65535
            if seq in reference:
                raise ValueError("Ambiguous sequence. Use --from-boot for a qualified long trial.")
            if "phase" not in row:
                raise ValueError("Need acoustic phase USB telemetry")
            reference[seq] = row
    first = last = summary = None
    count = mismatches = losses = subscriptions = interruptions = 0
    for line in wireless:
        event = json.loads(line)
        kind = event["type"]
        if summary is not None:
            raise ValueError("Extra data after summary")
        if kind == "summary":
            summary = event
        elif kind == "subscribed":
            subscriptions += 1
            if from_boot and subscriptions != 1:
                raise ValueError("Multiple subscriptions cannot share a boot alignment")
        elif kind in ("invalid", "duplicate", "disconnected", "stale"):
            interruptions += 1
        elif kind == "of_ble_v1":
            seq = event["seq16"]
            if not subscriptions or (not from_boot and seq not in reference):
                raise ValueError("BLE outside USB reference or before subscription")
            if from_boot:
                row, last_time = align_boot(stream, event, last, last_time)
            else:
                row = reference[seq]
            n = row["seq"]
            if last is not None:
                if n <= last:
                    raise ValueError("Non-monotonic sequence. Check for resets or duplicates.")
                losses += n-last-1
            if first is None:
                first = n
            last = n
            mismatches += int(not same(row, event))
            count += 1
    if not count or not summary or summary["received"] != count:
        raise ValueError("Missing BLE data or incomplete summary")
    ok = (subscriptions == summary["segments"] == 1 and not interruptions and not losses
          and not summary["invalid"] and not summary["duplicates"]
          and not summary["missingWithinSegments"] and not mismatches)
    result = dict(first=first, last=last, received=count, missing=losses, mismatches=mismatches,
                  subscriptions=subscriptions, interruptions=interruptions, contiguous_match=ok)
    if from_boot:
        for _, reset in stream:
            if reset:
                raise ValueError("Trailing calibration reset")
        if health.get("ble_flags") != 0 or health["processed_windows"] <= last:
            raise ValueError("Keep USB open until a disconnected radio health record")
        result.update(module_confirmed=health["ble_cnf"], confirmation_delta=health["ble_cnf"]-count,
                      radio_rejected=health["ble_reject"], radio_malformed=health["ble_bad"],
                      wraps=last//65536)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--usb", type=Path, required=True)
    parser.add_argument("--ble", type=Path, required=True)
    parser.add_argument("--from-boot", action="store_true",
                        help="Stream a single early native BLE subscription and USB from boot through disconnect")
    revisions = parser.add_mutually_exclusive_group()
    revisions.add_argument("--revision-c", action="store_true", help="Require the C boot tag with --from-boot")
    revisions.add_argument("--revision-d", action="store_true", help="Require the D boot tag with --from-boot")
    revisions.add_argument("--v4", action="store_true", help="Require ae_v4 A with --from-boot")
    args = parser.parse_args()
    if (args.revision_c or args.revision_d or args.v4) and not args.from_boot:
        parser.error("Revision selection requires --from-boot")
    with args.usb.open() as u, args.ble.open() as b:
        result = audit(u, b, args.from_boot, args.revision_c, args.revision_d, args.v4)
    print(json.dumps(result))
    raise SystemExit(0 if result["contiguous_match"] else 1)
