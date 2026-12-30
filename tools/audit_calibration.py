#!/usr/bin/env python3
"""Replay completed 15957 Hz v2 microphone calibrations from feature journals only (MIT)."""
import argparse
from collections import deque
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"host"))
from openfault.events import validate, unwrap
from openfault.session import validate_marker


def replay(windows, summary, driver):
    if len(windows) != 500 or summary["seen"] != 468:
        raise ValueError("Incomplete calibration or unsupported window count")
    inputs = []
    for i, event in enumerate(windows):
        if (event["v"] != 2 or event["sample_rate_hz"] != 15957 or event["overruns"] or
                event["state"] != "calibrating" or event["cal_target"] != 468 or
                event["cal_seen"] != max(0, i-31) or event["settling"] != (i < 31) or
                (event["seq"]-windows[0]["seq"]) % 2**32 != i):
            raise ValueError("Expected one continuous settling and calibration interval")
        inputs.append(f'{event["rms_dbfs_centi"]} {event["clipped"]}\n')
    return json.loads(subprocess.check_output([str(driver)], input="".join(inputs), text=True))


def audit(path, driver):
    windows = deque(maxlen=500)
    results = []
    # December 2 bench observer used an earlier wrapper. Keep live validation strict.
    observer_fields = {"event", "connection", "host_elapsed_s", "host_time_utc", "phase"}
    connection = None
    with path.open(encoding="utf-8") as stream:
        for line, data in enumerate(stream, 1):
            row = json.loads(data)
            if isinstance(row, dict) and set(row) == observer_fields:
                if connection != row["connection"]:
                    windows.clear()
                    connection = row["connection"]
                event = row["event"]
            else:
                event = unwrap(row)
            if isinstance(event, dict) and event.get("type") == "marker":
                validate_marker(event)
                continue
            kind = validate(event, "microphone")
            if kind in ("boot", "calibration_reset", "error") or event.get("overruns"):
                windows.clear()
            elif kind == "features":
                windows.append(event)
            elif kind == "calibration_summary":
                result = replay(windows, event, driver)
                results.append({"line": line, "phase": row.get("phase"), "recorded": event, "replay": result})
                windows.clear()
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=ROOT/"build/host/replay_calibration")
    parser.add_argument("journals", type=Path, nargs="+")
    args = parser.parse_args()
    try:
        reports = {str(path): audit(path, args.driver) for path in args.journals}
        if not any(reports.values()):
            parser.error("No calibration summary observed")
        print(json.dumps(reports, indent=2, allow_nan=False))
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(2, f"Replay failed: {error}\n")
