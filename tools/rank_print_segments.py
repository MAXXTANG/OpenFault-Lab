"""Create a review queue of ten-second feature intervals. No raw microphone access (MIT)."""
import argparse
import csv
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"host"))
from openfault.segments import BANDS, segments, fit_print_reference, score
from openfault.pipeline import SLUG


def run(levels, observations, session, channel, cutoff):
    if not all(SLUG.fullmatch(x) for x in (session, channel)):
        raise ValueError("Use anonymous session and channel identifiers")
    def seconds():
        for item in levels:
            if item["usable"] not in ("0", "1"):
                raise ValueError("Missing quality flag")
            bands = [float(item[f"b{i:02d}"]) for i in range(BANDS)] if item["usable"] == "1" else None
            yield int(item["unix_sec"]), bands
    marks = {}
    for row in observations:
        t = int(row["unix_sec"])
        if t in marks:
            raise ValueError("Duplicate observation time")
        state = row["studio"]
        marks[t] = state if state in ("printing", "changing", "paused", "finished", "failed",
                                     "warning", "offline", "stopped", "cancelled") else "unknown"
    rows = list(segments(seconds(), marks, session=session, channel=channel))
    ref = fit_print_reference(rows, cutoff)
    manifest = []
    for r in rows:
        distances = score(r, ref)
        manifest.append(dict(session=session, channel=channel, start=r["start"], end=r["end"],
                             observed=r["observed"], points=" ".join(map(str, r["point_times"])),
                             evidence="ui_point" if r["point_times"] else "none",
                             anchor=int(r["start"] in ref["starts"]), level=round(r["level"], 3),
                             peak_excess_db=round(r["peak_excess"], 3),
                             elevated_seconds=r["elevated_seconds"],
                             band_distance=round(distances["bands"], 4) if distances else None,
                             shape_distance=round(distances["shape"], 4) if distances else None,
                             typical_shape_distance=round(distances["typical_shape"], 4) if distances else None))
    return ref, manifest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--levels", type=Path, required=True)
    p.add_argument("--observations", type=Path, required=True)
    p.add_argument("--cutoff", type=int, required=True)
    p.add_argument("--session", required=True)
    p.add_argument("--channel", required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    with args.levels.open(newline="") as a, args.observations.open(newline="") as b:
        ref, rows = run(csv.DictReader(a), csv.DictReader(b), args.session, args.channel, args.cutoff)
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out/"reference.json").write_text(json.dumps(ref, indent=2, allow_nan=False)+"\n")
    with (args.out/"segments.csv").open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows), "complete segments,", len(ref["starts"]), "printing anchors")


if __name__ == "__main__":
    main()
