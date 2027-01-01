#!/usr/bin/env python3
"""Run pinned, independent microphone journals against one native build (MIT)."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import tempfile

from phase_replay import compile_replay, run


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def evaluate(exe, manifest, temp):
    config = json.loads(manifest.read_text())
    reports, totals, failures = [], {}, []
    seen = set()
    for case in config["cases"]:
        label = case["name"]
        journal = manifest.parent / case["journal"]
        if label in seen or digest(journal) != case["sha256"]:
            raise ValueError(f"Duplicate case or changed input: {label}")
        seen.add(label)
        dest = temp / f"{len(reports)}.jsonl"
        result = run(exe, journal, dest)
        if digest(journal) != case["sha256"]:
            raise ValueError(f"Input changed during replay: {label}")
        group = case["group"]
        total = totals.setdefault(group, Counter())
        total.update(cases=1, windows=result["windows"],
                     armed_cases=int(result["comparison"]["running_windows"] > 0),
                     running=result["comparison"]["running_windows"],
                     alerts=result["entries"], blue=result["states"].get("calibrating", 0))
        events = []
        # Events inherit the full journal's history. Never reboot at a labeled sound.
        intervals = case.get("events", [])
        counts = [Counter() for _ in intervals]
        paths = [[] for _ in intervals]
        if intervals:
            with dest.open() as stream:
                for line in stream:
                    row = json.loads(line)
                    for event, tally, path in zip(intervals, counts, paths):
                        if event["first"] <= row["seq"] <= event["last"]:
                            # A fourth phase already violates a clean stop.
                            if len(path) < 4 and (not path or path[-1] != row["phase"]):
                                path.append(row["phase"])
                            tally.update(windows=1, running=int(row["phase"] == "running"),
                                         cooldown=int(row["phase"] == "cooldown"),
                                         idle=int(row["phase"] == "idle"),
                                         alert=int(row["state"] == "anomaly"),
                                         base_alert=int(row["base_state"] == "anomaly"))
        for event, tally, path in zip(intervals, counts, paths):
            if not tally or tally["windows"] != event["last"] - event["first"] + 1:
                raise ValueError(f"Missing event interval: {label} / {event['name']}")
            if event.get("expect_normal") and (tally["alert"] or tally["running"] != tally["windows"]):
                failures.append(f"{label} / {event['name']}: expected active normal monitoring")
            if event.get("expect_cooldown") and (tally["alert"] or path != ["running", "cooldown", "idle"]):
                failures.append(f"{label} / {event['name']}: expected running, cooldown, idle without alert")
            events.append(dict(name=event["name"], counts=tally))
        reports.append(dict(name=label, group=group, sha256=case["sha256"],
                            events=events, replay=result))
    if not reports:
        raise ValueError("No regression cases")
    for group, limits in config.get("limits", {}).items():
        total = totals[group]
        if total["windows"] != limits["windows"]:
            raise ValueError(f"Changed denominator: {group}")
        if total["running"] < limits["min_running"]:
            failures.append(f"{group}: running coverage below reference")
        if total["armed_cases"] < limits.get("min_armed_cases", 0):
            failures.append(f"{group}: too few cases reached running")
    return dict(groups=totals, cases=reports, failures=failures)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("manifest", "weights", "profiles", "out"):
        p.add_argument("--"+key, type=Path, required=True)
    revisions = p.add_mutually_exclusive_group()
    revisions.add_argument("--revision-c", action="store_true", help="Use experimental ae_v3 C policy")
    revisions.add_argument("--revision-d", action="store_true", help="Use experimental ae_v3 D policy")
    revisions.add_argument("--v4", action="store_true", help="Offline D + temporal candidate")
    p.add_argument("--cc", default="cc")
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=args.out) as folder:
        tmp = Path(folder)
        exe = compile_replay(tmp, args.weights, args.profiles, args.cc, args.revision_c, args.revision_d, v4=args.v4)
        result = evaluate(exe, args.manifest, tmp)
    if args.v4:
        result["revision"] = "ae_v4_offline"
    elif args.revision_d:
        result["revision"] = "D"
    elif args.revision_c:
        result["revision"] = "C"
    result["inputs"] = {k: digest(getattr(args, k)) for k in ("manifest", "weights", "profiles")}
    (args.out / "summary.json").write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(dict(groups=result["groups"], failures=result["failures"])))
    return int(bool(result["failures"]))


if __name__ == "__main__":
    raise SystemExit(main())
