"""Exercise the C diagnostic wire format and offline acceptance checks (MIT)."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tools"))
from audit_shadow import audit
from openfault.events import validate
from openfault.live import LiveSession

EXE = sys.argv.pop() if __name__ == "__main__" else None
MODEL = dict(mean=[-60.]*12, inv_std=[1.]*12, enc_bias=[0.]*6, dec_bias=[0.]*12,
             encoder=[[0.]*12 for _ in range(6)], decoder=[[0.]*6 for _ in range(12)])


def feature(i):
    return dict(v=2, source="microphone", seq=i, uptime_ms=round(i*1024000/15957), state="normal",
                rms_dbfs_centi=-5000, rms_ppb=3162278, dominant_hz=100, score_milli=0, clipped=0,
                sample_rate_hz=15957, overruns=0, cal_seen=468, cal_target=468, cal_accepted=468,
                cal_rejected=0, settling=False, bands_dbfs_centi=[-6100]*12)


def stream(report, n=161):
    for i in range(n):
        yield feature(i)
        if i % 64 == 31:
            yield dict(report, valid=i+1, feature_seq=i)
        if i % 64 == 63:
            yield dict(type="health", captured_windows=i+1, processed_windows=i+1, sample_rate_hz=15957,
                       overruns=0, process_ms_max=64)


def inspect(rows, seconds=10):
    return audit(map(json.dumps, rows), MODEL, seconds)


@unittest.skipUnless(EXE, "CTest supplies the C reporter fixture")
class TestShadow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report, cls.skipped = map(json.loads, subprocess.check_output([EXE]).splitlines())

    def test_wire(self):
        for row in self.report, self.skipped:
            self.assertEqual(validate(row, "microphone"), "shadow")
            with self.assertRaises(ValueError):
                validate(row, "synthetic")
        self.assertEqual(self.report["mse_milli"], 1000)
        self.assertEqual(self.skipped["mse_milli"], -1)
        self.assertEqual(self.skipped["late"], 1)
        for change in (dict(valid=31), dict(feature_seq=30), dict(loop_us=5), dict(tx_us=True),
                       dict(mse_milli=-2), dict(payload=[]), dict(infer_us=-1)):
            with self.assertRaises(ValueError):
                validate(dict(self.report, **change), "microphone")

    def test_complete_session(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/"synthetic"
            session = LiveSession(path, {}, "microphone", replay=True)
            for i, e in enumerate(stream(self.report)):
                session.consume({"host_elapsed_ms": i*60, "event": e})
            session.finish()
            with (path/"events.jsonl").open() as rows:
                s = audit(rows, MODEL, 10)
            self.assertEqual((s["journal_check"], s["features"], s["paired_scores"]), ("pass", 161, 3))
            self.assertEqual(s["max_us"]["infer_us"], 12)
            self.assertEqual(s["max_abs_mse_difference"], 0)
            self.assertEqual(session.snapshot()["summary"]["feature_events"], 161)

    def test_missing_or_corrupt_evidence(self):
        rows = list(stream(self.report))
        self.assertIn("no_shadow", inspect(e for e in rows if e.get("type") != "shadow")["issues"])
        self.assertIn("too_short", inspect(rows, 600)["issues"])
        for change, reason in [(dict(mse_milli=500), "score_mismatch"), (dict(late=1), "timing_review"),
                               (dict(infer_us=0), "incomplete_timing")]:
            self.assertIn(reason, inspect(stream(dict(self.report, **change)))["issues"])
        for key, reason in [("shadow", "missing_shadow"), ("health", "missing_health")]:
            i = next(i for i, r in enumerate(rows) if r.get("type") == key)
            self.assertIn(reason, inspect(rows[:i]+rows[i+1:])["issues"])
        self.assertIn("missing_features", inspect(rows[:10]+rows[11:])["issues"])
        self.assertIn("capture_error", inspect([dict(rows[0], overruns=1)]+rows[1:])["issues"])
        self.assertIn("clipping", inspect([dict(rows[0], clipped=2)]+rows[1:])["issues"])
        self.assertIn("reboot", inspect(rows+[{"type":"boot", "target":"NUCLEO-C5A3ZG",
                                               "mode":"microphone"}]+rows)["issues"])
        self.assertIn("timing_review", inspect([self.skipped if e.get("feature_seq")==95 else e
                                               for e in rows])["issues"])
        with self.assertRaises(ValueError):
            audit([], dict(MODEL, inv_std=[0.]*12))

    def test_cumulative_peaks_and_new_delays(self):
        rows = list(stream(self.report))
        for e in rows:
            if e.get("type") == "shadow":
                e.update(loop_us=66000, late=1 + int(e["feature_seq"] >= 95))
        s = inspect(rows)
        self.assertEqual(s["late_at_first_report"], 1)
        self.assertEqual(s["additional_late"], 1)
        self.assertEqual(s["additional_skipped"], 0)
        self.assertEqual(s["first_late_interval"], dict(first_seq=32, last_seq=95, count=1,
                                                       calibration_in_interval=False))
        self.assertEqual(s["issues"], ["timing_review"])
        rows[32]["loop_us"] = 70000
        self.assertIn("counter_discontinuity", inspect(rows)["issues"])

    def test_inherited_peak_does_not_count_as_new(self):
        rows = list(stream(dict(self.report, late=1, loop_us=66000)))
        s = inspect(rows)
        self.assertEqual(s["additional_late"], 0)
        self.assertIsNone(s["first_late_interval"])
        self.assertEqual(s["issues"], ["timing_review"])
        cal = dict(type="calibration_summary", v=2, seen=468, accepted=468, rejected_clipped=0,
                   rejected_outlier=0, clipped_samples=0, mean_dbfs_centi=-5100, std_db_centi=190, valid=True)
        rows.insert(48, cal)
        for row in rows:
            if row.get("feature_seq", 0) >= 95:
                row.update(late=2)
        self.assertTrue(inspect(rows)["first_late_interval"]["calibration_in_interval"])

    def test_serial_sidecar_guards_complete_prefix(self):
        meta = dict(complete=True, error=None, transport="serial", source="microphone", raw_capture=False,
                    feature_events=161, missing_sequence_events=0, boot_events=0, calibration_resets=0)
        def check(**change):
            return audit(map(json.dumps, stream(self.report)), MODEL, 10, session=dict(meta, **change))
        self.assertEqual(check()["journal_check"], "pass")
        self.assertEqual(check(complete=False)["issues"], ["capture_incomplete"])
        self.assertEqual(check(error="USB disconnected")["issues"], ["capture_incomplete"])
        self.assertEqual(check(transport="replay")["issues"], ["not_feature_capture"])
        self.assertEqual(check(raw_capture=True)["issues"], ["not_feature_capture"])
        self.assertEqual(check(feature_events=162)["issues"], ["session_mismatch"])
        self.assertEqual(check(boot_events=False)["issues"], ["session_mismatch"])

    def test_attach_mid_cycle(self):
        rows = list(stream(self.report))
        self.assertEqual(inspect(rows[32:-1], 5)["journal_check"], "pass")
        rows[32] = dict(self.report, feature_seq=95, valid=96)
        self.assertIn("unpaired_score", inspect(rows)["issues"])
        with self.assertRaises(ValueError):
            inspect([feature(1),feature(1)])

    def test_link_and_inherited_timing_are_separate(self):
        meta = dict(complete=True, error=None, transport="serial", source="microphone", raw_capture=False,
                    feature_events=161, missing_sequence_events=0, boot_events=0, calibration_resets=0)
        def wrapped():
            t = 0
            for event in stream(dict(self.report, late=1, loop_us=66055)):
                t = event.get("uptime_ms", t)
                yield dict(host_elapsed_ms=t, event=event)
        def check(rows, **changed):
            return audit(map(json.dumps, rows), MODEL, 10, session=dict(meta, **changed), check_link=True)
        result = check(wrapped())
        self.assertEqual(result["link"]["check"], "pass")
        self.assertEqual(result["issues"], ["timing_review"])
        self.assertEqual(result["journal_check"], "review")
        self.assertEqual(result["link"]["max_host_gap_ms"], 65)
        self.assertEqual(check(wrapped(), complete=False)["link"]["check"], "review")
        self.assertIn("missing_host_time", check(stream(self.report))["link"]["issues"])
        with self.assertRaisesRegex(ValueError, "session summary"):
            audit(map(json.dumps, wrapped()), MODEL, 10, check_link=True)
        rows = list(wrapped())
        for row in rows[40:]:
            row["host_elapsed_ms"] += 1100
        self.assertEqual(check(rows)["link"]["issues"], ["host_device_span_mismatch", "host_stall"])
        rows = list(wrapped())
        rows[41]["host_elapsed_ms"] = rows[40]["host_elapsed_ms"]-1
        self.assertEqual(check(rows)["link"]["issues"], ["host_clock_reversed"])
        for row in rows:
            row["host_elapsed_ms"] = 0
        self.assertIn("host_too_short", check(rows)["link"]["issues"])

    def test_b1_fit_control_and_replay(self):
        rows = [dict(type="calibration_reset"),
                dict(type="calibration_summary", v=2, seen=468, accepted=468, rejected_clipped=0,
                     rejected_outlier=0, clipped_samples=0, mean_dbfs_centi=-5000, std_db_centi=170, valid=True)]
        for e in stream(self.report, n=641):
            if e.get("type") == "shadow":
                seq = e["feature_seq"]
                state = "collecting" if seq < 467 else "guard" if seq < 483 else "ready"
                e.update(fit_state=state, fit_milli=-1 if seq < 484 else 0)
            rows.append(e)
        def replay(data):
            return audit(map(json.dumps, data), MODEL, 30, band_reference=[-60.]*12)
        s = replay(rows)
        self.assertEqual(s["journal_check"], "pass")
        self.assertEqual(s["band_fit"]["compared"], 2)
        self.assertIn("fit_reference_required", inspect(rows)["issues"])
        self.assertIn("fit_phase_mismatch", replay(rows[1:])["issues"])
        self.assertIn("no_adjusted_scores", replay(rows[:100])["issues"])
        last = next(r for r in reversed(rows) if r.get("type") == "shadow")
        last["fit_milli"] = 500
        self.assertIn("fit_score_mismatch", replay(rows)["issues"])
        last["fit_milli"] = -1
        self.assertIn("fit_score_presence", replay(rows)["issues"])
        for k in (dict(fit_state="invalid"), dict(fit_state="guard", fit_milli=1),
                  dict(fit_milli=True), dict(extra=42), dict(fit_milli=1, mse_milli=-1)):
            with self.assertRaises(ValueError):
                validate(dict(last, **k), "microphone")

    def test_automatic_led_policy(self):
        boot = dict(type="boot", v=2, mode="microphone", target="NUCLEO-C5A3ZG", decision="ae_v1",
                    window=1024, raw_audio_storage=False, raw_capture=False, raw_bits=0, baud=230400,
                    sample_rate=15957, reset_flags=0, transport_spike=False, std_floor_db_centi=50,
                    enter_milli=3000, exit_milli=1500, enter_windows=3, exit_windows=8)
        for bad in [dict(decision="ae_unknown"), dict(baud=115200), dict(raw_capture=True, raw_bits=16)]:
            with self.assertRaises(ValueError):
                validate(dict(boot, **bad), "microphone", allow_raw=True)
        cal = dict(type="calibration_summary", v=2, seen=436, accepted=436,
                   rejected_clipped=0, rejected_outlier=0, clipped_samples=0, mean_dbfs_centi=-5000,
                   std_db_centi=0, min_signal_dbfs_centi=-12000, valid=True, reason="none")
        validate(dict(cal, valid=False, reason="invalid_band_reference"), "microphone")
        rows = [boot]
        for e in stream(self.report, 610):
            if "seq" in e:
                i = e["seq"]
                e.update(cal_target=436, cal_seen=min(436, max(0, i-23)), cal_accepted=436 if i>=459 else 0,
                         settling=i < 23, state="calibrating" if i<460 else "anomaly" if 466<=i<474 else "normal")
                if 464 <= i < 467:
                    e.update(bands_dbfs_centi=[-5900]*12, score_milli=4000)
            elif e["type"] == "shadow":
                seq = e["feature_seq"]
                state = "collecting" if seq < 443 else "guard" if seq < 459 else "ready"
                e.update(mse_milli=1000, fit_state=state, fit_milli=0 if seq>=460 else -1)
            rows.append(e)
            if e.get("seq") == 459:
                rows.append(cal)
        def replay():
            return audit(map(json.dumps, rows), MODEL, 30, band_reference=[-60.]*12)
        result = replay()
        self.assertEqual(result["issues"], [])
        summary = result["band_fit"]["decision"]
        self.assertEqual((summary["checked"], summary["entries"], summary["recoveries"]), (150, 1, 1))
        clean, = result["band_fit"]["reference_checks"]
        self.assertEqual((clean["windows"], clean["check"], clean["simulated_entries"]), (420, "no_self_alert", 0))
        boot["decision"] = "ae_v2"
        self.assertIn("reference_schema_mismatch", replay()["issues"])
        cal.update(fit_high=0, hf_comp=False)
        self.assertEqual(replay()["issues"], [])
        boot["decision"] = "ae_v3"
        for e in rows:
            if "seq" in e:
                e.update(phase="startup" if e["seq"] < 460 else "transition",
                         base_state=e["state"], base_milli=e["score_milli"],
                         state="calibrating", score_milli=0)
        v3 = replay()
        self.assertEqual(v3["issues"], ["phase_replay_required"])
        self.assertEqual(v3["band_fit"]["decision_scope"], "boot_reference_only")
        self.assertEqual(v3["band_fit"]["decision"]["entries"], 1)
        for e in rows:
            if "seq" in e:
                e.update(state=e.pop("base_state"), score_milli=e.pop("base_milli"))
                del e["phase"]
        self.assertIn("phase_schema_mismatch", replay()["issues"])
        boot["decision"] = "ae_v2"
        for bad in [dict(hf_comp=1), dict(fit_high=22), dict(fit_high=-1), dict(fit_high=True)]:
            with self.assertRaises(ValueError):
                validate(dict(cal, **bad), "microphone")
        cal["hf_comp"] = True
        self.assertIn("reference_mismatch", replay()["issues"])
        boot["decision"] = "ae_v1"
        del cal["fit_high"], cal["hf_comp"]
        # Only the three fit vectors count. Discard settling and guard data.
        for e in rows:
            if e.get("seq") in (1, 2, 3, 24, 25, 26, 450, 451, 452):
                e["bands_dbfs_centi"] = [-5900]*12
        result = replay()
        check, = result["band_fit"]["reference_checks"]
        self.assertEqual((check["check"], check["at_or_above_entry"], check["simulated_entries"],
                          check["simulated_alert_windows"]), ("review", 3, 1, 8))
        self.assertEqual(result["issues"], [])
        self.assertEqual(summary, result["band_fit"]["decision"])
        self.assertEqual(check["training_scale_db"], [1.]*12)
        self.assertGreater(min(check["local_std_db"]), 0)
        changed = next(e for e in rows if e.get("seq") == 466)
        changed.update(score_milli=0, state="normal")
        self.assertTrue({"decision_state_mismatch", "decision_score_mismatch"} <= set(replay()["issues"]))
        rows.remove(cal)
        self.assertIn("missing_auto_summary", replay()["issues"])
        self.assertEqual(replay()["band_fit"]["reference_checks"], [])

    def test_v2_bounded_common_shift(self):
        from band_replay import v2_fit, fitted_score
        ref = [[-6000]*8 + [-6000+(400 if i%2 else -400)]*4 for i in range(420)]
        fit, center = v2_fit(MODEL, ref)
        self.assertEqual(center, [-6000]*4)
        self.assertEqual(fit["inv_std"], [1.]*8 + [1/1.5]*4)
        self.assertLess(fitted_score(fit, ref[0], center), 1.5)
        shifted = list(ref[0])
        shifted[10] -= 1200
        self.assertGreater(fitted_score(fit, shifted, center), 3.)
        self.assertGreater(fitted_score(fit, [-6000]*8+[-3000]*4, center), 3.)
        for row in ref:
            row[11] = -6000
        self.assertIsNone(v2_fit(MODEL, ref)[1])

    def test_v2_retry_policy(self):
        from band_replay import BandReplay
        auto = dict(type="calibration_reset", reason="auto_retry")
        self.assertEqual(validate(auto, "microphone"), "calibration_reset")
        with self.assertRaises(ValueError):
            validate(dict(auto, reason="unknown"), "microphone")
        h = BandReplay(MODEL, [-60.]*12)
        h.consume("boot", dict(decision="ae_v2", enter_milli=3000, exit_milli=1500,
                               enter_windows=3, exit_windows=8))
        for retry in range(3):
            for i in range(492):
                e = dict(feature(i), cal_seen=min(436, max(0, i-23)), cal_target=436,
                         state="calibrating", settling=i<23, clipped=1 if i==25 else 0)
                h.consume("features", e)
                if i==459:
                    h.consume("calibration_summary", dict(valid=False, seen=436, fit_high=-1, hf_comp=False))
            h.consume("calibration_reset", auto)
            self.assertEqual("unexpected_auto_retry" in h.issues, retry==2)
            self.assertEqual((h.age, h.phase, h.collection), (0, "collecting", []))

    def test_delayed_retry_requires_c_and_unstable_summary(self):
        from band_replay import BandReplay
        for revision, reason, age, valid in [
            ("C", "unstable_baseline", 3691, True),
            ("D", "unstable_baseline", 3691, True),
            ("A", "unstable_baseline", 3691, True),
            ("C", "unstable_baseline", 3690, False),
            ("C", "no_signal", 3691, False),
            (None, "unstable_baseline", 3691, False),
        ]:
            h = BandReplay(MODEL, [-60.]*12)
            h.consume("boot", dict(decision="ae_v4" if revision == "A" else "ae_v3", revision=revision, enter_milli=3000,
                                   exit_milli=1500, enter_windows=3, exit_windows=8))
            h.retries, h.age = 2, 460
            h.consume("calibration_summary", dict(valid=False, reason=reason, seen=436,
                                                  fit_high=-1, hf_comp=False))
            h.age = age
            h.consume("calibration_reset", dict(reason="auto_retry"))
            self.assertEqual("unexpected_auto_retry" not in h.issues, valid)

    def test_fit_rejection_and_retry(self):
        from band_replay import BandReplay
        fit = BandReplay(MODEL, [-60.]*12)
        fit.consume("calibration_summary", {"valid": True})
        self.assertEqual(fit.phase, "idle")
        for bad in (dict(state="anomaly"), dict(clipped=1), dict(rms_dbfs_centi=-13000)):
            fit.consume("calibration_reset", {})
            fit.consume("calibration_summary", {"valid": True})
            fit.consume("features", dict(feature(0), **bad))
            self.assertEqual(fit.phase, "rejected")
        fit.consume("calibration_reset", {})
        fit.consume("calibration_summary", {"valid": False})
        self.assertEqual(fit.phase, "rejected")
        fit.consume("calibration_reset", {})
        fit.consume("calibration_summary", {"valid": True})
        self.assertEqual(fit.phase, "collecting")
        self.assertEqual(fit.collection, [])
        self.assertEqual(fit.summary()["issues"], ["fit_incomplete", "fit_rejected", "no_adjusted_scores"])


if __name__ == "__main__":
    unittest.main()
