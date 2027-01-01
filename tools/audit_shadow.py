"""Audit an existing feature journal. Never connect to a board or infer a fault (MIT)."""
import argparse
import json
import math
from pathlib import Path
from train_tiny_audio import score
from band_replay import BandReplay
from openfault.events import SHADOW_TIMES, Continuity, unwrap, validate
from openfault.session import validate_marker

RATE = 15957
PERIOD_US = 1024 * 1_000_000 / RATE
MOD = 2**32


def check_model(model):
    def finite(x):
        return type(x) in (int, float) and math.isfinite(x)
    dims = {"mean": (12,), "inv_std": (12,), "enc_bias": (6,), "dec_bias": (12,),
            "encoder": (6, 12), "decoder": (12, 6)}

    def shape(x, dim):
        if not dim:
            return finite(x)
        return isinstance(x, list) and len(x) == dim[0] and all(shape(y, dim[1:]) for y in x)

    if (not isinstance(model, dict) or set(model) != set(dims) or
            not all(shape(model[k], dim) for k, dim in dims.items()) or min(model["inv_std"]) <= 0):
        raise ValueError("Expected a finite 12-6-12 model with positive normalization scales")


def audit(lines, model, min_seconds=600, *, session=None, check_link=False, band_reference=None):
    """Conservative journal check. A run can start or stop mid-cycle."""
    check_model(model)
    if not math.isfinite(min_seconds) or min_seconds <= 0:
        raise ValueError("Duration must be positive")
    issues = set()
    fit = BandReplay(model, band_reference) if band_reference is not None else None
    stream = Continuity()
    last = last_report = pending = None
    first_report = None
    late_in_span = skipped_in_span = 0
    first_late_interval = None
    first_seq = None
    calibration_seq = None
    host_first = host_last = None
    host_max_gap = 0.
    host_issues = set()
    if check_link and session is None:
        raise ValueError("Link check requires a serial session summary")
    reports = checked = features = health = resets = clipped = 0
    max_error = max_ms = duration_ms = 0
    worst = {k: 0 for k in SHADOW_TIMES}
    for line in lines:
        row = json.loads(line)
        e = unwrap(row)
        if isinstance(e, dict) and e.get("type") == "marker":
            validate_marker(e)
            continue
        kind = validate(e, "microphone")
        if fit and (kind != "shadow" or last is not None):
            fit.consume(kind, e)
        elif kind == "shadow" and "fit_state" in e and not fit:
            issues.add("fit_reference_required")
        if e.get("overruns") or kind == "error":
            issues.add("capture_error")
        if kind == "boot":
            if e.get("decision") in ("ae_v1", "ae_v2", "ae_v3", "ae_v4") and not fit:
                issues.add("fit_reference_required")
            if e.get("decision") in ("ae_v3", "ae_v4"):
                issues.add("phase_replay_required")
            if features or stream.boots:
                issues.add("reboot")
            last = last_report = pending = None
            calibration_seq = None
        stream.update(e, kind)
        if kind == "calibration_reset":
            resets += 1
            calibration_seq = None
        elif kind == "calibration_summary":
            calibration_seq = last["seq"] if last else None
        elif kind == "features":
            if "phase" in e:
                issues.add("phase_replay_required")
            if e["v"] != 2 or e["sample_rate_hz"] != RATE:
                raise ValueError("Expected 15957 Hz v2 microphone features")
            if check_link:
                # Only validated host wrappers can supply a monotonic arrival clock.
                t = row.get("host_elapsed_ms")
                if t is None:
                    host_issues.add("missing_host_time")
                else:
                    if host_first is None:
                        host_first = t
                    if host_last is not None:
                        if t < host_last:
                            host_issues.add("host_clock_reversed")
                        host_max_gap = max(host_max_gap, t - host_last)
                    host_last = t
            if pending:
                issues.add("missing_" + pending)
            if last:
                delta = (e["uptime_ms"] - last["uptime_ms"]) % MOD
                if not 1 <= delta <= 150:
                    issues.add("clock_discontinuity")
                duration_ms += delta
            if first_seq is None:
                first_seq = e["seq"]
            features += 1
            clipped += e["clipped"]
            pending = {31: "shadow", 63: "health"}.get(e["seq"] % 64)
            last = e
        elif kind in ("health", "shadow"):
            if not last:  # A leading control row has no feature to compare.
                continue
            if pending != kind:
                issues.add("misplaced_" + kind)
                continue
            pending = None
            if kind == "health":
                health += 1
                max_ms = max(max_ms, e["process_ms_max"])
                if (e["sample_rate_hz"] != RATE or
                        e["processed_windows"] != (last["seq"] + 1) % MOD or
                        (e["captured_windows"] - e["processed_windows"]) % MOD > 4):
                    issues.add("inconsistent_health")
                continue
            reports += 1
            if e["feature_seq"] != last["seq"]:
                issues.add("unpaired_score")
            if first_report is None:
                first_report = e
            if last_report:
                new_late = (e["late"] - last_report["late"]) % MOD
                late_in_span += new_late
                # Peaks are cumulative. Bound a *change* between reports,
                # without assigning a cause or treating it as a second peak.
                if (first_late_interval is None and 0 < new_late <= 64 and
                        (e["feature_seq"] - last_report["feature_seq"]) % MOD == 64):
                    start = (last_report["feature_seq"] + 1) % MOD
                    first_late_interval = dict(first_seq=start, last_seq=e["feature_seq"], count=new_late,
                                               calibration_in_interval=calibration_seq is not None and
                                               (calibration_seq - start) % MOD < 64)
                skipped_in_span += (e["skipped"] - last_report["skipped"]) % MOD
                if ((e["feature_seq"] - last_report["feature_seq"]) % MOD != 64 or
                        sum((e[k] - last_report[k]) % MOD for k in ("valid", "skipped")) != 64 or
                        (e["late"] - last_report["late"]) % MOD > 64 or
                        any(e[k] < last_report[k] for k in SHADOW_TIMES)):
                    issues.add("counter_discontinuity")
            last_report = e
            for k in worst:
                worst[k] = max(worst[k], e[k])
            if e["late"] or e["loop_us"] > PERIOD_US:
                issues.add("timing_review")
            if not e["tx_us"] or not e["dsp_us"] or not e["infer_us"]:
                issues.add("incomplete_timing")
            if e["skipped"]:
                issues.add("skipped_windows")
            if last["clipped"] or last["rms_dbfs_centi"] < -12000 or e["mse_milli"] < 0:
                issues.add("unscored_sample")
                continue
            expected = score(model, [x/100 for x in last["bands_dbfs_centi"]])
            measured = e["mse_milli"] / 1000
            if not math.isfinite(expected):
                raise ValueError("Non-finite model output")
            max_error = max(max_error, abs(expected - measured))
            # Match float32 rounding plus one half milli-unit of transport quantization.
            if abs(expected - measured) > 0.00051 + 1e-5 * abs(expected):
                issues.add("score_mismatch")
            checked += 1
    if stream.missing:
        issues.add("missing_features")
    if clipped:
        issues.add("clipping")
    if min(duration_ms / 1000, features * PERIOD_US / 1e6) < min_seconds:
        issues.add("too_short")
    if not health:
        issues.add("no_health")
    if not checked:
        issues.add("no_compared_scores")
    if not reports:
        issues.discard("missing_shadow")
        issues.add("no_shadow")
    if session is not None:
        if not isinstance(session, dict):
            raise ValueError("Expected a session summary object")
        if session.get("complete") is not True or session.get("error") is not None:
            issues.add("capture_incomplete")
        if (session.get("transport") != "serial" or session.get("source") != "microphone" or
                session.get("raw_capture", False) is not False):
            issues.add("not_feature_capture")
        counts = dict(feature_events=features, missing_sequence_events=stream.missing,
                      boot_events=stream.boots, calibration_resets=resets)
        if any(type(session.get(k)) is not int or session[k] != n for k, n in counts.items()):
            issues.add("session_mismatch")
    extra = {}
    if check_link:
        host_ms = host_last - host_first if host_first is not None else None
        if host_ms is None or host_ms < min_seconds * 1000:
            host_issues.add("host_too_short")
        if host_max_gap >= 1000:
            host_issues.add("host_stall")
        if host_ms is not None and abs(duration_ms - host_ms) >= 1000:
            host_issues.add("host_device_span_mismatch")
        if abs(duration_ms - max(0, features - 1) * PERIOD_US / 1000) > max(1000, duration_ms * .01):
            host_issues.add("cadence_mismatch")
        issues.update(host_issues)
        # Do not clear the overall timing verdict when the peak predates this attachment.
        blockers = issues - {"timing_review", "score_mismatch", "skipped_windows", "unscored_sample", "fit_reference_required",
                             "clipping", "incomplete_timing", "no_compared_scores"}
        extra["link"] = dict(check="review" if blockers else "pass", issues=sorted(blockers),
                             host_span_s=round(host_ms / 1000, 6) if host_ms is not None else None,
                             max_host_gap_ms=round(host_max_gap, 3) if features >= 2 else None,
                             stall_limit_ms=1000,
                             scope="Serial delivery of diagnostic feature records during this attachment only.")
    if fit:
        extra["band_fit"] = fit.summary()
        issues.update(fit.issues)
    return dict(journal_check="review" if issues else "pass", issues=sorted(issues), **extra,
                session_checked=session is not None, first_seq=first_seq, last_seq=last["seq"] if last else None,
                first_late_interval=first_late_interval,
                features=features, missing=stream.missing, boot_events=stream.boots,
                calibration_resets=resets, clipped_samples=clipped, health_reports=health,
                legacy_process_ms_max=max_ms if health else None, duration_s=duration_ms/1000,
                window_budget_us=round(PERIOD_US, 2), shadow_reports=reports, paired_scores=checked,
                max_abs_mse_difference=max_error if checked else None,
                max_us=worst if reports else None, last_shadow=last_report,
                late_at_first_report=first_report["late"] if first_report else None,
                additional_late=late_in_span if reports >= 2 else None,
                additional_skipped=skipped_in_span if reports >= 2 else None,
                scope=(f"Journal continuity, timing and {fit.policy} score/state replay. No physical LED or fault labels."
                       if fit and fit.auto else "Journal continuity, sampled reconstruction and timing only. No fault labels or LED policy."))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--session", type=Path, help="Verify serial capture completion and counts against session.json")
    p.add_argument("--check-link", action="store_true", help="Also assess continuous serial delivery using host arrival times")
    p.add_argument("--band-reference", type=Path, help="Training metrics.json for a band-fit diagnostic build")
    p.add_argument("--min-seconds", type=float, default=600)
    a = p.parse_args()
    try:
        session = None
        sidecar = a.input.with_name("session.json")
        if a.session is not None or (a.input.name == "events.jsonl" and sidecar.exists()):
            session = json.loads((a.session or sidecar).read_text())
            if not isinstance(session, dict):
                raise ValueError("Expected a session summary object")
        reference = None
        if a.band_reference:
            metrics = json.loads(a.band_reference.read_text())
            if not isinstance(metrics, dict) or metrics.get("training_median_dbfs") is None:
                raise ValueError("Missing band reference in metrics")
            reference = metrics["training_median_dbfs"]
        with a.input.open() as f:
            result = audit(f, json.loads(a.model.read_text()), a.min_seconds,
                           session=session, check_link=a.check_link, band_reference=reference)
    except (ValueError, OSError, OverflowError) as error:
        p.error(str(error))
    print(json.dumps(result, indent=2, allow_nan=False))
    return int(bool(result["issues"]))


if __name__ == "__main__":
    raise SystemExit(main())
