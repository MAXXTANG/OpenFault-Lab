#!/usr/bin/env python3
"""Replay recorded microphone v2 dB features through a causal 1-second mean (MIT)."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'host'))
from openfault.smoothing import analyze_rows, crosscheck_thresholds
from openfault.pipeline import dump


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,nargs='+',required=True)
    parser.add_argument('--phase',help='Optional explicit phase label in the operator journal')
    parser.add_argument('--compare-to',type=Path,help='Frozen long-record journal for short-calibration band cross-checks')
    parser.add_argument('--comparison-phase',help='Phase filter only for --compare-to (does not filter calibration inputs)')
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();results=[]
    if args.comparison_phase and not args.compare_to:parser.error('--comparison-phase requires --compare-to')
    for path in args.input:
        payload=path.read_bytes()
        rows=[json.loads(line) for line in payload.splitlines() if line.strip()]
        results.append({'input':str(path),'input_sha256':hashlib.sha256(payload).hexdigest(),
                        **analyze_rows(rows,args.phase)})
    report={'firmware_changed':False,'analysis_only':True,'files':results}
    if args.compare_to:
        payload=args.compare_to.read_bytes();rows=[json.loads(line) for line in payload.splitlines() if line.strip()]
        references=[{'source':item['input'],'calibration':cal} for item in results for cal in item['calibrations']]
        report['crosscheck']={'input':str(args.compare_to),'input_sha256':hashlib.sha256(payload).hexdigest(),
                             **crosscheck_thresholds(rows,references,args.comparison_phase)}
    dump(args.out,report)
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
