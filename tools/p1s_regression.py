"""Replay the two January P1S sessions separately. No device access."""
import argparse
import gzip
import hashlib
import json
from itertools import groupby
from pathlib import Path
import tempfile

from phase_replay import compile_replay, run

DATA = Path(__file__).resolve().parents[1] / "dataset/p1s-20270101"


def summarize(predictions):
    with predictions.open() as f:
        for key, rows in groupby(map(json.loads, f), lambda x: (x["phase"], x["state"])):
            first = last = next(rows)["seq"]
            for row in rows:
                last = row["seq"]
            if key[0] in ("running", "idle", "cooldown") or key[1] == "anomaly":
                yield [first, last, *key]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    for line in (DATA / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split()
        if hashlib.sha256((DATA / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Changed fixture: {name}")
    args.out.mkdir(parents=True, exist_ok=False)
    result = {}
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        for revision in ("C", "D"):
            exe = compile_replay(tmp, DATA / "weights.h", DATA / "profiles.h",
                                 revision_c=revision == "C", revision_d=revision == "D")
            for name in ("1-boot", "2-boot", "2-resumed"):
                journal = tmp / "input"
                with gzip.open(DATA / f"{name}.jsonl.gz") as src:
                    journal.write_bytes(src.read())
                key = f"{revision}-{name}"
                out = args.out / f"{key}.jsonl"
                verify = revision == "C" and name.endswith("boot")
                report = run(exe, journal, out, verify, revision_c=revision == "C",
                             revision_d=revision == "D")
                result[key] = dict(windows=report["windows"], verified_board=verify,
                                   running=report["comparison"]["running_windows"],
                                   alerts=report["states"]["anomaly"],
                                   intervals=list(summarize(out)))
                print(key, result[key], flush=True)
    # Pin observed coverage and alert boundaries. A detector that never
    # arms or silently suppresses the interrupted job must fail regression.
    expected = json.loads((DATA / "expected.json").read_text())
    (args.out / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    if result != expected:
        raise SystemExit("Unexpected replay result. Compare summary.json with expected.json")


if __name__ == "__main__":
    main()
