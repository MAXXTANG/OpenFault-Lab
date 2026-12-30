#!/usr/bin/env python3
"""Recompute the historical v1 baseline limitations; no device access (MIT)."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "host"))
from openfault.events import validate, record


def audit(path):
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    events = [row.get("event", row) for row in rows]
    for event in events:
        validate(event, "microphone")
    reset = [i for i, e in enumerate(events) if e.get("type") == "calibration_reset"]
    if len(reset) != 1:
        raise ValueError("Expected exactly one B1 calibration reset")
    post = [e for e in events[reset[0]+1:] if "seq" in e]
    calibration = [e for e in post if e["state"] == "calibrating"]
    if len(calibration) != 32:
        raise ValueError("Expected 32 calibration windows")
    rms = [e["rms_milli"]/1000 for e in calibration]
    mean, std = statistics.mean(rms), statistics.stdev(rms)
    denominator = max(std, .005)
    threshold = mean + 6*denominator
    normal = [e for e in post if e["state"] == "normal"]
    tail = post[-160:]
    def longest(key, threshold):
        run = best = 0
        for e in tail:
            run = run+1 if e[key] >= threshold else 0
            best = max(best, run)
        return best
    return {
        "source_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "method": "Offline recomputation from truncated v1 rms_milli, not original PCM or exact MCU floats",
        "calibration_windows": len(rms), "mean_fs": mean, "sample_stdev_fs": std,
        "denominator_fs": denominator, "approximate_trigger_fs": threshold,
        "trigger_ratio": threshold/mean, "trigger_db_above_baseline": 20*math.log10(threshold/mean),
        "calibration_rms_milli_1": sum(e["rms_milli"] == 1 for e in calibration),
        "calibration_rms_milli_16": sum(e["rms_milli"] == 16 for e in calibration),
        "post_b1_windows": len(post), "normal_windows": len(normal),
        "normal_at_least_5x_baseline": sum(e["rms_milli"]/1000 >= 5*mean for e in normal),
        "anomaly_min_rms_milli": min(e["rms_milli"] for e in post if e["state"] == "anomaly"),
        "tail_windows": len(tail), "tail_rms_milli_range": [min(e["rms_milli"] for e in tail), max(e["rms_milli"] for e in tail)],
        "tail_median_rms_milli": statistics.median(e["rms_milli"] for e in tail),
        "tail_median_db_above_baseline": 20*math.log10(statistics.median(e["rms_milli"] for e in tail)/1000/mean),
        "tail_at_least_32": sum(e["rms_milli"] >= 32 for e in tail),
        "tail_rms_at_least_32_longest_run": longest("rms_milli", 32),
        "tail_score_at_least_6": sum(e["score_milli"] >= 6000 for e in tail),
        "tail_score_at_least_6_longest_run": longest("score_milli", 6000),
        "tail_all_normal": all(e["state"] == "normal" for e in tail),
        "maximum_score_at_zero_rms": mean/denominator,
    }, events


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result, events = audit(args.input)
    args.out.mkdir(parents=True, exist_ok=False)
    result["strict_replay"] = record((json.dumps(e) for e in events), args.out/"replay",
                                     "historical_v1", "bench_fan_01", "microphone")
    (args.out/"audit.json").write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
