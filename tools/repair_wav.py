#!/usr/bin/env python3
"""Recover canonical experimental WAV lengths in a new copy; never upgrade validity (MIT)."""
import argparse
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"host"))
from openfault.wav import repair_pcm_wav
from openfault.pipeline import dump


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    if args.report.exists():
        parser.error("--report must be a new file")
    result = repair_pcm_wav(args.input, args.output)
    dump(args.report, result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
