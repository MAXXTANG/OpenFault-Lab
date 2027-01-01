"""Compare two separate private fallback journals with frozen A and a late split. MIT."""
import argparse
import json
import tempfile
from pathlib import Path

from p1s_regression import DATA
from phase_regression import digest, evaluate
from phase_replay import compile_replay
from v4_regression import summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    files = {i: args.input / f"fallback_{i}.jsonl" for i in ("01", "02")}
    hashes = {i: digest(src) for i, src in files.items()}
    cases = {}
    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        for mode in ("A", "late"):
            exe = compile_replay(Path(tmp), DATA/"weights.h", DATA/"profiles.h",
                                 v4=True, late_split=mode == "late")
            for i, src in files.items():
                key = f"{mode}-{i}"
                cases[key] = summary(exe, src, args.out / (key + ".jsonl"))
                if digest(src) != hashes[i]:
                    raise ValueError("Journal changed during replay")
            if args.manifest and mode == "late":
                suite = evaluate(exe, args.manifest, Path(tmp))
                failures.extend(suite["failures"])
                (args.out/"legacy.json").write_text(json.dumps(suite, indent=2))
    if digest(args.out/"A-01.jsonl") != digest(args.out/"late-01.jsonl"):
        failures.append("Unlabeled warning or surrounding decisions changed")
    if cases["A-01"]["alert_windows"] != 41 or cases["A-02"]["alert_windows"] != 708:
        failures.append("Unexpected reference")
    changed = []
    with (args.out/"A-02.jsonl").open() as a, (args.out/"late-02.jsonl").open() as b:
        for old, new in zip(a, b, strict=True):
            if old != new:
                event = json.loads(old)
                changed.append(event["seq"])
                if event["state"] != "anomaly" or json.loads(new) != dict(
                        event, phase="cooldown", state="calibrating", score_milli=0):
                    raise ValueError("Unexpected output change")
    if changed != list(range(257563, 258167)):
        failures.append("Review changed interval")
    result = dict(hashes=hashes, cases=cases, changed=len(changed), failures=failures)
    (args.out/"review.json").write_text(json.dumps(result, indent=2))
    print({k: v["alert_windows"] for k, v in cases.items()}, len(changed), failures)
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
