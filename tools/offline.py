#!/usr/bin/env python3
"""Run a local synthetic demonstration or evaluate controlled WAV sessions (MIT)."""
import argparse
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"host"))
from openfault.pipeline import evaluate, make_demo, extract
from openfault.comparison import compare_capture, band_difference, linear_reference
from openfault.review import review_session


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("demo", "evaluate"):
        command = commands.add_parser(name)
        command.add_argument("--out", type=Path, required=True, help="A new output directory; never overwrites")
        command.add_argument("--extractor", type=Path, default=ROOT/"build/host/pcm_features")
        if name == "evaluate":
            command.add_argument("--manifest", type=Path, required=True)
    command = commands.add_parser("capture", help="Compare experimental WAV and same-session MCU features")
    command.add_argument("--session", type=Path, required=True)
    command.add_argument("--out", type=Path, required=True)
    command.add_argument("--extractor", type=Path, default=ROOT/"build/host/pcm_features")
    command = commands.add_parser("bands", help="Compare separate fan-off and fan-on v2 sessions")
    command.add_argument("--off", type=Path, required=True)
    command.add_argument("--on", type=Path, required=True)
    command.add_argument("--out", type=Path, required=True)
    command = commands.add_parser("session", help="Event counts from explicit operator scene categories")
    command.add_argument("--session", type=Path, required=True)
    command.add_argument("--labels", type=Path, required=True)
    command.add_argument("--out", type=Path, required=True)
    command = commands.add_parser("linear", help="Reapply the retained historical linear rule to stored RMS")
    command.add_argument("--input", type=Path, required=True)
    command.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "linear":
            from openfault.pipeline import dump
            result = linear_reference(args.input)
            dump(args.out, result)
            print(f"Compared {len(result['rows'])} windows; {result['limitations']}")
            return
        if args.command == "session":
            result = review_session(args.session, json.loads(args.labels.read_text()), args.out)
            print(json.dumps(result, indent=2))
            return
        if args.command == "capture":
            result = compare_capture(args.session, args.extractor.resolve(), args.out)
            print(json.dumps({k: v for k, v in result.items() if k != "comparisons"}, indent=2))
            return
        if args.command == "bands":
            from openfault.pipeline import dump
            result = band_difference(args.off, args.on)
            dump(args.out, result)
            print(json.dumps(result, indent=2))
            return
        if args.command == "demo":
            args.out.mkdir(parents=True, exist_ok=False)
            manifest = make_demo(args.out/"synthetic_inputs")
            result = evaluate(manifest, args.extractor, args.out/"evaluation")
            report = args.out/"evaluation/report.html"
        else:
            result = evaluate(args.manifest, args.extractor, args.out)
            report = args.out/"report.html"
        print(json.dumps({"provenance": result["provenance"], "metrics": result["metrics"], "report": str(report.resolve())}, indent=2, allow_nan=False))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(2, f"Offline evaluation failed: {error}\n")
if __name__ == "__main__":
    main()
