"""Compare a local feature-only export against sparse printer observations (MIT)."""
import argparse
import csv
import json
from pathlib import Path
import sys
from collections import Counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"host"))
from openfault.phase import contexts, fit, compare, predict


def read_seconds(stream):
    for row in csv.DictReader(stream):
        if row['usable'] not in ('0', '1'):
            raise ValueError('Invalid quality flag')
        yield (int(row['unix_sec']), None if row['usable'] == '0' else
               (float(row['band_60_1500']), float(row['band_1500_7500'])))


def read_labels(stream):
    labels = {}
    for row in csv.DictReader(stream):
        sec = int(row["unix_sec"])
        if sec in labels:
            raise ValueError("Ambiguous markers in the same second")
        labels[sec] = row["studio"]
    return labels


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--levels', type=Path, required=True)
    p.add_argument('--observations', type=Path, required=True)
    p.add_argument('--cutoff', type=int, required=True, help='Last allowed calibration instant, Unix seconds')
    p.add_argument('--shared-scale', action='store_true', help='Use the same fixed dB scale for both phases')
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    with args.levels.open(newline='') as f:
        vectors = dict(contexts(read_seconds(f)))
    with args.observations.open(newline='') as f:
        labels = read_labels(f)
    profile = fit(vectors, labels, args.cutoff)
    checks = compare(profile, vectors, labels, shared=args.shared_scale)
    args.out.mkdir(parents=True, exist_ok=False)
    doc = dict(profile, scale_policy="shared" if args.shared_scale else "per_phase",
               counts=dict(Counter(o["comparison"] for o in checks)),
               interpretation="Exploratory comparison within a session. No fault labels or accuracy estimate.")
    (args.out/"profile.json").write_text(json.dumps(doc, indent=2, allow_nan=False)+"\n")
    with (args.out/"observations.csv").open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(checks[0]))
        writer.writeheader()
        writer.writerows(checks)
    with (args.out/"estimates.csv").open("x", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["unix_sec", "acoustic"])
        for t, vector in vectors.items():
            if t > args.cutoff:
                writer.writerow([t, predict(profile, vector, shared=args.shared_scale)])
    print(json.dumps(doc['counts']))


if __name__ == "__main__":
    main()
