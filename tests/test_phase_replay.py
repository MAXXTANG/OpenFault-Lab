"""Exercise profile export, full C replay, strict events and device comparison (MIT)."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from phase_profiles import export
from phase_replay import compile_replay, run
from phase_regression import digest, evaluate
from openfault.events import validate
from test_shadow_audit import feature

CC = sys.argv.pop() if __name__ == "__main__" else "cc"


def sample(n, db):
    return dict(feature(n), rms_dbfs_centi=db*100, bands_dbfs_centi=[(db-10)*100]*12)


def write(path, rows):
    path.write_text("".join(json.dumps(e) + "\n" for e in rows))


class PhaseReplay(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.journal = self.root/"input.jsonl"
        self.out = self.root/"profiles"
        self.manifest = self.root/"train.json"
        self.ranges = [dict(label=k, journal="input.jsonl", first=i*78, last=i*78+77)
                       for i, k in enumerate(["idle", "transition", "running"])]
        self.manifest.write_text(json.dumps(self.ranges))
        write(self.journal, (sample(i, [-70, -35, -55][i//78]) for i in range(234)))

    def test_screen(self):
        for bad in [dict(clipped=1), dict(seq=999), dict(uptime_ms=12), dict(overruns=1)]:
            data = [sample(i, -70) for i in range(234)]
            data[50].update(bad)
            write(self.journal, data)
            with self.assertRaises(ValueError):
                export(self.manifest, self.out)
        write(self.journal, (sample(i, -70) for i in range(234)))
        self.ranges[1]["first"] = 77
        self.manifest.write_text(json.dumps(self.ranges))
        with self.assertRaises(ValueError):
            export(self.manifest, self.out)

    def test_schema(self):
        e = dict(sample(500, -55), phase="learning", base_state="anomaly", base_milli=9000,
                 cal_target=436, cal_seen=436, cal_accepted=430, cal_rejected=6, state="calibrating")
        self.assertEqual(validate(e, "microphone"), "features")
        self.assertEqual(validate(dict(e, phase="cooldown"), "microphone"), "features")
        for bad in [dict(phase="active"), dict(base_milli=True), dict(phase="running"), dict(score_milli=1),
                    dict(phase="cooldown", state="normal"), dict(phase="cooldown", score_milli=1),
                    dict(base_state="calibrating"), dict(raw_audio=[]), dict(phase="signal_loss", state="anomaly")]:
            with self.assertRaises(ValueError):
                validate(dict(e, **bad), "microphone")
        del e["base_milli"]
        with self.assertRaises(ValueError):
            validate(e, "microphone")

    def test_full_replay(self):
        export(self.manifest, self.out)
        weights = self.root/"weights.h"
        weights.write_text("static const of_audio_model of_local_model = {"
                           ".mean={" + ",".join(["-65.f"]*12) + "},"
                           ".inv_std={" + ",".join(["1.f"]*12) + "}};\n"
                           "static const float of_training_median[OF_BANDS] = {"
                           + ",".join(["-65.f"]*12) + "};\n")
        exe = compile_replay(self.root, weights, self.out/"profiles.h", CC)
        frames = [sample(i, -70 if i < 468 else -35 if i < 780 else -55) for i in range(2000)]
        for i in range(1700, 1740):
            frames[i]["bands_dbfs_centi"][3] -= 2000
        write(self.journal, frames)
        pred = self.root/"predictions.jsonl"
        res = run(exe, self.journal, pred)
        self.assertEqual(res["entries"], 1)
        self.assertEqual(res["longest_alert_windows"], 40)
        self.assertTrue(all(k in res["phases"] for k in
                            ("startup", "transition", "idle", "learning", "checking", "running")))
        c = res["comparison"]
        self.assertEqual(c["running_windows"], res["phases"]["running"])
        self.assertEqual(c["running_fraction"], res["phases"]["running"]/len(frames))
        self.assertEqual(c["first_running_seq"], len(frames)-res["phases"]["running"])
        self.assertEqual(c["both_alert"] + c["only_v3_alert"], 40)
        self.assertEqual(sum(c[k] for k in ("both_normal", "both_alert", "only_base_alert",
                                            "only_v3_alert")), c["running_windows"])
        self.assertEqual(sum(c["base_states"].values()), len(frames))
        self.assertGreater(c["base_entries"], 0)
        write(self.journal, frames[:100])
        short = run(exe, self.journal, self.root/"short")
        self.assertIsNone(short["comparison"]["first_running_seq"])
        self.assertEqual(short["comparison"]["running_fraction"], 0)
        self.assertEqual(short["comparison"]["both_normal"], 0)
        boot = dict(type="boot", v=2, mode="microphone", target="NUCLEO-C5A3ZG", decision="ae_v3",
                    window=1024, raw_audio_storage=False, raw_capture=False, raw_bits=0, baud=230400,
                    sample_rate=15957, reset_flags=0, transport_spike=False, std_floor_db_centi=50,
                    enter_milli=3000, exit_milli=1500, enter_windows=3, exit_windows=8)
        for i, line in enumerate(pred.read_text().splitlines()):
            frames[i].update(json.loads(line), cal_target=436, cal_seen=min(436, max(0, i-23)),
                             cal_accepted=436 if i>=459 else 0, settling=i<23)
        write(self.journal, [boot]+frames)
        self.assertEqual(validate(dict(boot, revision="C"), "microphone"), "boot")
        with self.assertRaises(ValueError):
            validate(dict(boot, revision="C", decision="ae_v2"), "microphone")
        with self.assertRaisesRegex(ValueError, "revision"):
            run(exe, self.journal, self.root/"wrong", verify=True, revision_c=True)
        self.assertEqual(validate(dict(boot, revision="D"), "microphone"), "boot")
        with self.assertRaises(ValueError):
            validate(dict(boot, revision="E"), "microphone")
        with self.assertRaisesRegex(ValueError, "revision"):
            run(exe, self.journal, self.root/"wrong-d", verify=True, revision_d=True)
        for bad in (dict(boot, decision="ae_v4"), dict(boot, revision="A"),
                    dict(boot, decision="ae_v4", revision="D")):
            with self.assertRaises(ValueError):
                validate(bad, "microphone")
        with self.assertRaises(ValueError):
            run(exe, self.journal, self.root/"wrong-v4", verify=True, v4=True)
        v4dir = self.root/"v4"
        v4dir.mkdir()
        v4exe = compile_replay(v4dir, weights, self.out/"profiles.h", CC, v4=True)
        run(v4exe, self.journal, v4dir/"pred")
        rows = [dict(frame, **json.loads(line)) for frame, line in
                zip(frames, (v4dir/"pred").read_text().splitlines(), strict=True)]
        write(v4dir/"journal", [dict(boot, decision="ae_v4", revision="A")]+rows)
        self.assertEqual(run(v4exe, v4dir/"journal", v4dir/"check", verify=True,
                             v4=True)["mode"], "check_ae_v4")
        checked = run(exe, self.journal, self.root/"checked", verify=True)
        self.assertEqual(checked["states"], res["states"])
        self.assertEqual(checked["comparison"], c)
        manifest = self.root/"regression.json"
        event = dict(name="steady", first=1600, last=1649, expect_normal=True)
        case = dict(name="trial", group="jobs", journal=self.journal.name,
                    sha256=digest(self.journal), events=[event])
        limits = dict(windows=len(frames), min_running=c["running_windows"])

        def suite(name):
            folder = self.root/name
            folder.mkdir()
            manifest.write_text(json.dumps(dict(cases=[case], limits=dict(jobs=limits))))
            return evaluate(exe, manifest, folder)

        self.assertEqual(suite("good")["failures"], [])
        limits["min_running"] += 1
        event.update(first=1700, last=1749)
        failed = suite("regressed")
        self.assertEqual(len(failed["failures"]), 2)
        self.assertGreater(failed["cases"][0]["events"][0]["counts"]["alert"], 0)
        event.update(first=0, last=20)
        self.assertEqual(len(suite("unarmed")["failures"]), 2)
        event.update(last=len(frames))
        with self.assertRaisesRegex(ValueError, "Missing event interval"):
            suite("outside")
        frames[-1]["score_milli"] += 100
        write(self.journal, [boot]+frames)
        with self.assertRaisesRegex(ValueError, "changed input"):
            suite("changed")
        with self.assertRaisesRegex(ValueError, "score_milli"):
            run(exe, self.journal, self.root/"bad", verify=True)
        write(self.journal, [boot]+frames[:50]+frames[51:])
        with self.assertRaisesRegex(ValueError, "gap"):
            run(exe, self.journal, self.root/"gap", verify=True)
        write(self.journal, frames)
        with self.assertRaisesRegex(ValueError, "boot"):
            run(exe, self.journal, self.root/"boot", verify=True)

        # A silent or permanently disarmed detector must fail the finish gate.
        write(self.journal, (sample(i, -55 if i < 680 else -70) for i in range(900)))
        case["sha256"] = digest(self.journal)
        limits.update(windows=900, min_running=1, min_armed_cases=1)
        event.update(first=640, last=899, expect_normal=False, expect_cooldown=True)
        stop = suite("stop")
        self.assertEqual(stop["failures"], [])
        tally = stop["cases"][0]["events"][0]["counts"]
        self.assertTrue(all(tally[k] for k in ("running", "cooldown", "idle")))
        event.update(first=820)
        self.assertEqual(len(suite("only_idle")["failures"]), 1)
        event.update(first=640, last=670)
        self.assertEqual(len(suite("only_running")["failures"]), 1)
        limits["min_armed_cases"] = 2
        self.assertEqual(len(suite("too_few")["failures"]), 2)


if __name__ == "__main__":
    unittest.main()
