#!/usr/bin/env python3
"""Replay a contiguous C5 feature journal using the native ae_v3 decision code (MIT)."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "host"))
from openfault.events import unwrap, validate


def compile_replay(folder, weights, profiles, cc="cc", revision_c=False, revision_d=False, v4=False,
                   *, late_split=False):
    if late_split and not v4:
        raise ValueError("Late split requires v4")
    revision_d = revision_d or v4
    core = ROOT / "firmware/common"
    exe = folder / "phase_replay"
    shutil.copyfile(weights, folder / "of_model_weights.h")
    shutil.copyfile(profiles, folder / "of_phase_profiles.h")
    files = ["phase", "model_led", "band_fit", "tiny_audio", "acoustic", "telemetry_v2"]
    if v4:
        files.append("temporal")
    subprocess.run([cc, "-std=c11", "-O2", "-Wall", "-Wextra", "-Wconversion", "-Werror",
                    *(["-DOF_OFFLINE_LATE_SPLIT=1"] if late_split else []),
                    *(["-DOF_AE_V4=1"] if v4 else []),
                    *(["-DOF_AE_V3_C=1"] if revision_c or revision_d else []),
                    *(["-DOF_AE_V3_D=1"] if revision_d else []),
                    "-DOF_BAND_FIT=1", "-DOF_MODEL_LED=1", "-DOF_AE_V2=1", "-DOF_AE_V3=1", "-I", str(folder), "-I", str(core),
                    str(ROOT / "tools/replay_phase.c"), *(str(core / (s+".c")) for s in files),
                    "-lm", "-o", str(exe)], check=True)
    return exe


def records(lines, verify, revision_c=False, revision_d=False, v4=False):
    last = None
    boot = reset = False
    for line in lines:
        item = json.loads(line)
        event = unwrap(item)
        if event.get("type") == "marker":
            continue
        kind = validate(event, "microphone")
        if kind == "error" or event.get("overruns"):
            raise ValueError("Capture error or overrun")
        if kind == "boot":
            if last or boot or (verify and event.get("decision") != ("ae_v4" if v4 else "ae_v3")):
                raise ValueError("Require one uninterrupted boot of the selected policy")
            if verify and event.get("revision") != ("A" if v4 else "D" if revision_d else "C" if revision_c else None):
                raise ValueError("Boot and replay revision differ")
            boot = True
        elif kind == "calibration_reset":
            if not event.get("reason"):
                reset = True
        elif kind == "features":
            if event["v"] != 2 or event["sample_rate_hz"] != 15957:
                raise ValueError("C5 v2 microphone features at 15957 Hz required")
            if verify and (not boot or (last is None and event["seq"] != 0) or "phase" not in event):
                raise ValueError("Verification requires a phase journal from boot and sequence zero")
            if last and ((event["seq"]-last["seq"]) % 2**32 != 1
                         or not 0 < (event["uptime_ms"]-last["uptime_ms"]) % 2**32 < 130):
                raise ValueError("Split recordings at a sequence gap or clock discontinuity")
            yield event, reset
            last, reset = event, False
    if not last or reset:
        raise ValueError("Empty recording or trailing manual reset")


def compare(expected, actual):
    for k in ("seq", "phase", "state", "base_state", "cal_seen", "settling"):
        if expected[k] != actual[k]:
            raise ValueError(f"Mismatch at sequence {actual['seq']} in {k}")
    for k in ("score_milli", "base_milli"):
        if abs(actual[k]-expected[k]) > 1.01+abs(actual[k])*1e-5:
            raise ValueError(f"Mismatch at sequence {actual['seq']} in {k}")


def run(exe, journal, output, verify=False, revision_c=False, revision_d=False, v4=False):
    # Stream through files so a multi-hour job cannot exhaust process memory.
    with tempfile.TemporaryFile(mode="w+") as source, tempfile.TemporaryFile(mode="w+") as result:
        with journal.open() as f:
            for e, reset in records(f, verify, revision_c, revision_d, v4):
                print(int(reset), e["seq"], e["uptime_ms"], e["rms_dbfs_centi"],
                      e["clipped"], *e["bands_dbfs_centi"], file=source)
        source.seek(0)
        subprocess.run([str(exe)], stdin=source, stdout=result, check=True)
        result.seek(0)
        states, phases = Counter(), Counter()
        base_states, running_pairs = Counter(), Counter()
        first_running = None
        base_entries = 0
        base_alert = False
        first = last = None
        alerts = longest = streak = 0
        with journal.open() as f, output.open("x") as w:
            for (e, _), line in zip(records(f, verify, revision_c, revision_d, v4), result, strict=True):
                pred = json.loads(line)
                if validate(pred, "microphone") != "features" or pred["seq"] != e["seq"]:
                    raise ValueError("Invalid phase replay output")
                if verify:
                    compare(e, pred)
                if first is None:
                    first = e["seq"]
                last = e["seq"]
                states[pred["state"]] += 1
                phases[pred["phase"]] += 1
                base_states[pred["base_state"]] += 1
                base_entries += int(pred["base_state"] == "anomaly" and not base_alert)
                base_alert = pred["base_state"] == "anomaly"
                if pred["phase"] == "running":
                    if first_running is None:
                        first_running = pred["seq"]
                    running_pairs[pred["base_state"], pred["state"]] += 1
                if pred["state"] == "anomaly":
                    alerts += int(streak == 0)
                    streak += 1
                    longest = max(streak, longest)
                else:
                    streak = 0
                print(json.dumps({k: pred[k] for k in ("seq", "phase", "state", "score_milli",
                                                         "base_state", "base_milli")}), file=w)
    windows = sum(states.values())
    running = sum(running_pairs.values())
    comparison = dict(
        first_running_seq=first_running, running_windows=running,
        running_fraction=running/windows, base_states=base_states, base_entries=base_entries,
        both_normal=running_pairs["normal", "normal"],
        both_alert=running_pairs["anomaly", "anomaly"],
        only_base_alert=running_pairs["anomaly", "normal"],
        only_v3_alert=running_pairs["normal", "anomaly"])
    return dict(mode=("check_ae_v4" if v4 else "check_ae_v3") if verify else "simulate_fresh_start", first=first, last=last,
                windows=windows, phases=phases, states=states, comparison=comparison,
                entries=alerts, longest_alert_windows=longest)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("journal", "weights", "profiles", "out"):
        p.add_argument("--"+name, type=Path, required=True)
    revisions = p.add_mutually_exclusive_group()
    revisions.add_argument("--revision-c", action="store_true", help="Use experimental ae_v3 C policy")
    revisions.add_argument("--revision-d", action="store_true", help="Use experimental ae_v3 D policy")
    revisions.add_argument("--v4", action="store_true", help="ae_v4 A temporal policy")
    p.add_argument("--cc", default="cc")
    p.add_argument("--verify", action="store_true", help="Compare phase scores and commands from boot")
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=args.out) as temp:
        exe = compile_replay(Path(temp), args.weights, args.profiles, args.cc, args.revision_c, args.revision_d, v4=args.v4)
        res = run(exe, args.journal, args.out/"predictions.jsonl", args.verify, args.revision_c, args.revision_d, args.v4)
    if args.v4:
        res["revision"] = "ae_v4_A"
    elif args.revision_d:
        res["revision"] = "D"
    elif args.revision_c:
        res["revision"] = "C"
    for name in ("journal", "weights", "profiles"):
        res[name+"_sha256"] = hashlib.sha256(getattr(args, name).read_bytes()).hexdigest()
    (args.out/"summary.json").write_text(json.dumps(res, indent=2)+"\n")
    print(json.dumps(res))


if __name__ == "__main__":
    main()
