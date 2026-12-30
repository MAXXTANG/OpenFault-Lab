"""Offline feature consistency and band comparison; never infer labels (MIT)."""
import json
import math
from pathlib import Path
import statistics
from .events import unwrap, validate
from .pipeline import extract, dump


def compare_capture(session, extractor, output):
    session, output = Path(session), Path(output)
    summary = json.loads((session/"session.json").read_text())
    if (not summary.get("complete") or summary.get("error") or
        not (summary.get("audio_integrity_valid") is True or summary.get("valid_for_evaluation") is True)):
        raise ValueError("Capture is invalid/incomplete; do not join or evaluate its waveform")
    output.mkdir(parents=True, exist_ok=False)
    data, digest, dropped = extract(extractor, session/"audio.wav", output/"wav_features.jsonl", "error", acoustic=True)
    events = [unwrap(json.loads(line)) for line in (session/"events.jsonl").read_text().splitlines()]
    features = [e for e in events if "seq" in e and e.get("v") == 2]
    if len(features) != len(data):
        raise ValueError("WAV/MCU window count differs")
    errors, limited, frequency_checks, clip_checks = [], 0, [], []
    for i, (mcu, offline) in enumerate(zip(features, data, strict=True)):
        validate(mcu, summary["source"], allow_raw=True)
        if mcu["sample_rate_hz"] != offline["sample_rate_hz"]:
            raise ValueError("Sample rate differs")
        frequency_checks.append(abs(mcu["dominant_hz"]-offline["dominant_hz"]) <= mcu["sample_rate_hz"]/1024+1)
        if summary["raw_bits"] == 24:
            clip_checks.append(mcu["clipped"] == offline["clipped"])
        pairs = [("rms", mcu["rms_dbfs_centi"]/100, offline["rms_dbfs"])]
        pairs += [(f"band_{b}", mcu["bands_dbfs_centi"][b]/100, offline["bands_dbfs"][b]) for b in range(12)]
        for name, actual, calculated in pairs:
            tolerance = .03
            if summary["raw_bits"] == 16:
                rms = 10**(actual/20)
                epsilon = 2/32768
                if rms <= epsilon:
                    limited += 1
                    continue
                tolerance += 20*math.log10((rms+epsilon)/(rms-epsilon))
            errors.append({"window": i, "seq": mcu["seq"], "feature": name,
                           "absolute_error_db": abs(actual-calculated), "tolerance_db": tolerance,
                           "pass": abs(actual-calculated) <= tolerance})
    result = {"method": "Identical 1024-sample windows; same shared C analyzer; native vs MCU float, centi-dB rounding",
              "baseline_valid": summary.get("baseline_valid"),
              "valid_for_evaluation": summary.get("valid_for_evaluation") is True and summary.get("baseline_valid") is True,
              "assessment_scope": "WAV/MCU consistency only; audio integrity does not establish calibration or detection acceptance",
              "pcm_sha256": digest, "dropped_tail_samples": dropped, "windows": len(data),
              "raw_bits": summary["raw_bits"], "quantization_limited_comparisons": limited,
              "passed": all(e["pass"] for e in errors) and bool(errors) and all(frequency_checks) and all(clip_checks),
              "dominant_frequency_within_one_bin": all(frequency_checks),
              "clipping_matches": all(clip_checks) if clip_checks else None,
              "max_error_db": max(e["absolute_error_db"] for e in errors), "comparisons": errors,
              "limit": "PCM16 excludes comparisons below the conservative quantization bound; not a full 24-bit fidelity claim"}
    dump(output/"comparison.json", result)
    return result


def band_difference(off, on):
    def values(path):
        summary = json.loads((Path(path)/"session.json").read_text())
        if not summary.get("complete") or summary.get("error") or summary.get("missing_sequence_events", 0) or summary.get("overruns", 0):
            raise ValueError("Only complete clean independent sessions may be compared")
        features = []
        for line in (Path(path)/"events.jsonl").read_text().splitlines():
            event = unwrap(json.loads(line))
            if event.get("v") == 2 and "seq" in event:
                validate(event, event["source"])
                if event["state"] != "calibrating" and not event["clipped"] and not event["overruns"]:
                    features.append(event)
        if not features:
            raise ValueError("No unclipped post-calibration v2 windows")
        return [statistics.median(e["bands_dbfs_centi"][b]/100 for e in features) for b in range(12)], len(features)
    a, na = values(off); b, nb = values(on)
    return {"off_windows": na, "on_windows": nb,
            "method": "Median per-band dB, independent operator-declared fan-off/on sessions; all post-calibration states included",
            "bands": [{"low_hz": 60*125**(i/12), "high_hz": 60*125**((i+1)/12),
                       "off_dbfs": a[i], "on_dbfs": b[i], "on_minus_off_db": b[i]-a[i]} for i in range(12)]}


def linear_reference(path):
    """Reapply the historical 32-window/0.005/6/3 rule to stored RMS values."""
    n = consecutive = 0
    mean = m2 = 0.0
    rows = []
    for line in Path(path).read_text().splitlines():
        event = unwrap(json.loads(line))
        if event.get("type") == "marker":
            continue
        if event.get("type") in ("boot", "calibration_reset"):
            n = consecutive = 0; mean = m2 = 0.0
        if "seq" not in event:
            continue
        validate(event, event["source"])
        rms = event["rms_ppb"]/1e9 if event["v"] == 2 else event["rms_milli"]/1000
        score = 0.0
        state = "calibrating"
        if n < 32:
            n += 1; delta = rms-mean; mean += delta/n; m2 += delta*(rms-mean)
        else:
            score = abs(rms-mean)/max(.005, math.sqrt(max(0.0, m2/(n-1))))
            consecutive = min(3, consecutive+1) if score >= 6 else 0
            state = "anomaly" if consecutive >= 3 else "normal"
        rows.append({"seq": event["seq"], "reference_state": state, "reference_score": score,
                     "firmware_state": event["state"], "firmware_score": event["score_milli"]/1000})
    return {"method": "Historical linear RMS rule: first 32 windows, frozen sample std, floor 0.005, entry 6 for 3, immediate recovery",
            "limitations": "V2 uses unamplified 24-bit RMS; v1 uses truncated gain-8 PCM16 RMS. This compares rules, not identical preprocessing. Gain-8 saturation cannot be reconstructed from RMS alone.",
            "rows": rows}
