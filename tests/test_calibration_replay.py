"""Offline calibration replay uses validated windows, never the prior verdict (MIT)."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
from audit_calibration import audit

DRIVER, DEMO = sys.argv[1:]


class CalibrationReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        events = subprocess.check_output([DEMO], text=True).splitlines()
        cls.features = [dict(json.loads(line), source="microphone") for line in events[1:501]]
        cls.summary = {"type": "calibration_summary", "v": 2, "seen": 468, "accepted": 468,
                       "rejected_clipped": 0, "rejected_outlier": 0, "clipped_samples": 0,
                       "mean_dbfs_centi": -6000, "std_db_centi": 0, "valid": True}

    def run_audit(self, events):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"events.jsonl"
            with path.open("w") as stream:
                for i, event in enumerate(events+[self.summary]):
                    stream.write(json.dumps({"event": event, "host_elapsed_ms": i*64})+"\n")
            return audit(path, DRIVER)

    def test_recorded_valid_but_alternating_levels(self):
        changed = [dict(e, rms_dbfs_centi=-6000 if i % 2 else -7000) for i, e in enumerate(self.features)]
        result = self.run_audit(changed+[self.summary, {"type": "calibration_reset"}]+self.features)
        self.assertTrue(result[0]["recorded"]["valid"])
        self.assertEqual(result[0]["replay"]["reason"], "unstable_baseline")
        self.assertFalse(result[0]["replay"]["valid"])
        self.assertTrue(result[1]["replay"]["valid"])

    def test_discontinuous_windows_are_never_stitched(self):
        for middle in ([], [{"type": "calibration_reset"}], [dict(self.features[33], seq=88)],
                       [dict(self.features[33], overruns=1)], [dict(self.features[33], cal_seen=10)]):
            with self.assertRaises(ValueError):
                self.run_audit(self.features[:33]+middle+self.features[34:])


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
