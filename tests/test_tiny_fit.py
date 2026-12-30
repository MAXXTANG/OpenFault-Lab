"""Synthetic training and C replay only (MIT)."""
import json
import random
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tools"))
from train_tiny_audio import fit, frames, header, score
from check_tiny_audio import check

CC = sys.argv.pop() if len(sys.argv)>1 else "cc"


def feature(i):
    return dict(v=2, source="microphone", seq=i, uptime_ms=64*i, state="normal", rms_dbfs_centi=-5000,
                rms_ppb=3162278, dominant_hz=100, score_milli=0, clipped=0, sample_rate_hz=15957,
                overruns=0, cal_seen=468, cal_target=468, cal_accepted=468, cal_rejected=0,
                settling=False, bands_dbfs_centi=[-6100]*12)


class TinyFit(unittest.TestCase):
    def test_band_reference_header(self):
        model = fit([[-60.]*12]*64, epochs=1)
        original = header(model)
        self.assertNotIn("of_training_median", original)
        self.assertTrue(header(model, [-55.005]*12).startswith(original))
        for bad in ([-50.]*11, [-50.]*13, [float("nan")]*12, [1]*12, [-161]*12):
            with self.assertRaises(ValueError):
                header(model, bad)

    def test_early_rejections(self):
        self.assertEqual(len(list(frames([json.dumps(feature(1))]))), 1)
        for change in [dict(seq=4), dict(overruns=1), dict(clipped=1), dict(sample_rate_hz=16000),
                       dict(source="synthetic"), dict(rms_dbfs_centi=-14100)]:
            with self.assertRaises(ValueError):
                list(frames(map(json.dumps, [feature(1), dict(feature(2), **change)])))
        with self.assertRaises(ValueError):
            fit([[0.]*12])

    def test_fixed_seed_and_replay(self):
        rng = random.Random(5)
        rows = [[round(rng.uniform(-70,-30),2) for _ in range(12)] for _ in range(80)]
        a = fit(rows[:64], epochs=8)
        self.assertEqual(header(a), header(fit(rows[:64], epochs=8)))
        different = [list(v) for v in rows]
        different[-1][0] = -140.
        self.assertEqual(fit(different[:64], epochs=8), a)
        self.assertTrue(all(score(a, row) >= 0 for row in rows))
        self.assertEqual(check(list(enumerate(rows)), a, CC)["n"], len(rows))


if __name__ == "__main__":
    unittest.main()
