"""Unit and CLI checks for the exploratory host comparison (MIT)."""
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"host"))
from openfault.phase import contexts, fit, compare, predict


class PhaseChecks(unittest.TestCase):
    def setUp(self):
        self.printing = (-50., -60.)
        self.changing = (-60., -70.)
        self.vectors = {100: self.printing, 110: self.changing, 160: self.printing, 170: self.changing}
        self.labels = {t: "printing" if t in (100, 160) else "changing" for t in self.vectors}
        self.profile = fit(self.vectors, self.labels, 170)

    def test_only_past_seconds(self):
        data = [(i, self.printing) for i in range(5)]
        baseline = dict(contexts(data))
        self.assertEqual(baseline[5], self.printing)
        self.assertIsNone(baseline[4])
        self.assertEqual(dict(contexts(data + [(5, self.changing)]))[5], self.printing)

    def test_gaps_and_bad_quality_clear_history(self):
        data = [(i, self.printing if i != 6 else None) for i in range(19) if i != 12]
        v = dict(contexts(data))
        for t in (7, 8, 11, 14, 17):
            self.assertIsNone(v[t])
        for t in (5, 12, 18):
            self.assertEqual(v[t], self.printing)
        with self.assertRaises(ValueError):
            dict(contexts([(1, self.printing), (1, self.printing)]))

    def test_ambiguous_and_unseen_are_not_faults(self):
        self.assertEqual(predict(self.profile, self.printing), 'printing_like')
        self.assertEqual(predict(self.profile, self.changing), 'changing_like')
        self.assertEqual(predict(self.profile, None), 'unavailable')
        for bands in ((-55., -65.), (-12., -10.)):
            self.assertEqual(predict(self.profile, bands), 'uncertain')
        for bands in ((float("nan"), -32.), (-160., -60.), (-50., 1.)):
            with self.assertRaises(ValueError):
                predict(self.profile, bands)
            with self.assertRaises(ValueError):
                dict(contexts([(0, bands)]))

    def test_markers_are_sparse_and_frozen(self):
        self.labels.update({105: "printing", 200: "printing"})
        self.vectors.update({105: self.changing, 200: self.changing})
        self.assertEqual(self.profile, fit(self.vectors, self.labels, 170))
        with self.assertRaises(ValueError):
            fit(self.vectors, self.labels, 159)

    def test_observation_cannot_override_audio(self):
        self.labels.update({172: "changing", 175: "printing", 180: "changing",
                            185: "paused", 190: "printing", 195: "printing"})
        self.vectors.update({175: self.printing, 180: self.printing, 185: self.changing, 190: (-55., -65.)})
        checks = compare(self.profile, self.vectors, self.labels)
        self.assertEqual([r["comparison"] for r in checks[4:]], [
            "overlap", "agree", "disagree", "other_status", "uncertain", "unavailable"])
        self.assertEqual(checks[6]["acoustic"], "printing_like")

    def test_fixed_scale_does_not_favor_a_more_variable_but_farther_class(self):
        # Both band levels are closer to printing. A broad changing profile
        # would still dominate the original standardized distance.
        profile = self.profile
        profile["model"]["changing"]["scale"] = [8., 8.]
        vector = (-42., -60.)
        self.assertEqual(predict(profile, vector), "changing_like")
        self.assertEqual(predict(profile, vector, shared=True), "printing_like")
        self.assertEqual(predict(profile, (-20., -30.), shared=True), "uncertain")
        self.assertEqual(predict(profile, None, shared=True), "unavailable")
        check = compare(profile, {200: vector}, {200: "printing"}, shared=True)
        self.assertEqual(check[0]["comparison"], "agree")
        self.assertEqual(predict(profile, vector), "changing_like")

    def test_feature_only_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            with (path/"levels.csv").open('w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(["unix_sec", "usable", "band_60_1500", "band_1500_7500"])
                for t in range(200):
                    writer.writerow([t, 1, *(self.changing if t in range(105,110) or t in range(165,170) else self.printing)])
            (path/"markers.csv").write_text("unix_sec,studio\n100,printing\n110,changing\n160,printing\n170,changing\n200,printing\n")
            cmd = [sys.executable, str(ROOT/'tools/phase_check.py'), '--levels', str(path/'levels.csv'),
                   '--observations', str(path/'markers.csv'), '--cutoff', '170', '--out', str(path/'new')]
            subprocess.run(cmd, check=True, capture_output=True)
            self.assertEqual(json.loads((path/'new/profile.json').read_text())['counts'],
                             {"calibration_period": 4, "agree": 1})
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)


if __name__ == "__main__":
    unittest.main()
