"""Offline temporal experiments. Never load images or use a printer. MIT."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import tempfile

from p1s_regression import DATA, summarize
from phase_replay import compile_replay, run


def probe(source, path, start, length):
    """Feature-space control only: hold measured RMS, elevate one weak band."""
    with source.open() as src, path.open("x") as dest:
        for line in src:
            event = json.loads(line)
            if "bands_dbfs_centi" in event:
                seq = event["seq"]
                if seq >= start + length + 156:
                    break
                if start <= seq < start + length:
                    bands = event["bands_dbfs_centi"]
                    target = min(-6300, event["rms_dbfs_centi"] - 300)
                    bands[10] = max(bands[10], target)
            print(json.dumps(event), file=dest)


def summary(exe, journal, path):
    metrics = run(exe, journal, path)
    intervals = list(summarize(path))
    normal = sum(end-start+1 for start, end, phase, state in intervals
                 if (phase, state) == ("running", "normal"))
    return dict(windows=metrics["windows"], running=metrics["comparison"]["running_windows"],
                normal_running=normal,
                alert_windows=metrics["states"]["anomaly"], episodes=metrics["entries"],
                cooldown=metrics["phases"]["cooldown"], intervals=intervals)


def check(reports):
    """Require active monitoring and preserve the original interruption."""
    failures = []

    def require(ok, reason):
        if not ok:
            failures.append(reason)

    for job in ("1-boot", "2-boot", "2-resumed"):
        base, trial = reports["D-" + job], reports["v4-" + job]
        require(base["windows"] == trial["windows"], f"{job}: missing windows")
        if job != "2-resumed":
            require(base == trial, f"{job}: changed qualification or interruption")
    require([29586, 29845, "running", "anomaly"] in reports["v4-1-boot"]["intervals"],
            "lost interrupted-job warning")
    base = reports["D-2-resumed"]
    trial = reports["v4-2-resumed"]
    require(base["alert_windows"] == 747 and trial["alert_windows"] == 0,
            "unexpected finishing alarm count")
    require(trial["normal_running"] == base["normal_running"] == 47145,
            "lost normal coverage")
    require(trial["intervals"] == [[10261, 57405, "running", "normal"],
                                   [57406, 58152, "cooldown", "calibrating"],
                                   [58153, 63106, "idle", "normal"]],
            "unexpected transition or idle boundary")
    require(not reports["v4-brief"]["episodes"], "brief burst triggered")
    for job, start in (("persistent", 12000), ("during-finish", 57600)):
        alerts = [a for a, b, phase, state in reports["v4-" + job]["intervals"]
                  if state == "anomaly"]
        require(len(alerts) == 1 and start <= alerts[0] < start + 32,
                f"{job}: missed or late sustained change")
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cc", default="cc")
    parser.add_argument("--late-split", action="store_true", help="Experimental offline v4 only")
    args = parser.parse_args()
    for line in (DATA / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split()
        if hashlib.sha256((DATA / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Fixture mismatch: {name}")
    args.out.mkdir(parents=True, exist_ok=False)
    reports = {}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        jobs = ["1-boot", "2-boot", "2-resumed"]
        for job in jobs:
            (root / job).write_bytes(gzip.decompress((DATA / (job + ".jsonl.gz")).read_bytes()))
        # Separate counterfactual streams. No feature changes to either original.
        for name, start, duration in (("brief", 12000, 4), ("persistent", 12000, 78),
                                      ("during-finish", 57600, 78)):
            probe(root / "2-resumed", root / name, start, duration)
            jobs.append(name)
        for revision in ("D", "v4"):
            exe = compile_replay(root, DATA / "weights.h", DATA / "profiles.h", args.cc,
                                 revision_d=True, v4=revision == "v4",
                                 late_split=args.late_split and revision == "v4")
            for job in jobs:
                key = f"{revision}-{job}"
                result = summary(exe, root / job, args.out / (key + ".jsonl"))
                reports[key] = result
                print(key, result["alert_windows"], result["intervals"][-4:], flush=True)
    failures = check(reports)
    (args.out / "summary.json").write_text(
        json.dumps(dict(cases=reports, failures=failures), indent=2) + "\n")
    if failures:
        raise SystemExit("; ".join(failures))


if __name__ == "__main__":
    main()
