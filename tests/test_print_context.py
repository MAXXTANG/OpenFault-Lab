"""Test derived data only. No device, network, audio or credentials (MIT)."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"host"))
from openfault.printer import snapshot
from openfault.segments import segments, mean_bands, fit_print_reference, score


class SnapshotTests(unittest.TestCase):
    def test_terminal_status_and_errors(self):
        for code, expected in (("FINISH", "finished"), ("FAILED", "failed"),
                               ("PAUSE", "paused"), ("IDLE", "unknown")):
            self.assertEqual(snapshot({"gcode_state": code, "stg_cur": 0})["status"], expected)
        self.assertEqual(snapshot({"mc_percent": "100", "stg_cur": 0})["status"], "unknown")
        self.assertEqual(snapshot({"gcode_state": "RUNNING", "stg_cur": 4,
                                   "print_error": 3})["status"], "warning")

    def test_stage_representations_and_redaction(self):
        for stage, status in ((0, "printing"), (4, "changing"), (13, "unknown")):
            for field in ({"stage": {"_id": stage}}, {"stg_cur": str(stage)}):
                report = dict(field, gcode_state="RUNNING", mc_remaining_time="18", layer_num="5",
                              total_layer_num=110, mc_percent="17", subtask_name="private")
                parsed = snapshot({"print": report})
                self.assertNotIn("private", str(parsed))
                self.assertEqual((parsed["minutes"], parsed["status"]), (18, status))
        self.assertEqual(snapshot({"gcode_state": "RUNNING", "stg_cur": 4,
                                   "stage": {"_id": 0}})["status"], "unknown")

    def test_invalid_or_missing_data(self):
        self.assertEqual(snapshot({})["status"], "unknown")
        for bad in ({"mc_percent": 101}, {"mc_percent": True}, {"layer_num": 6, "total_layer_num": 5},
                    {"print": None}, {"stg_cur": "?"}):
            with self.assertRaises(ValueError):
                snapshot(bad)


class SegmentTests(unittest.TestCase):
    def rows(self, marks=None, missing=()):
        if marks is None:
            marks = {k: "printing" for k in [2, 65, 122, 178]}
        source = ((i, [-60.]*12 if i not in missing else None) for i in range(190))
        return list(segments(source, marks, session="trial", channel="test"))

    def test_power_average(self):
        self.assertAlmostEqual(mean_bands([[-60.]*12, [-50.]*12])[0], -52.59637, places=4)
        for sample in ([], [[1.]*12], [[-60.]*11], [[float("nan")]*12]):
            with self.assertRaises(ValueError):
                mean_bands(sample)

    def test_no_forward_fill_and_half_open(self):
        rows = self.rows({9: "printing", 10: "changing", 12: "paused"})
        self.assertEqual(rows[0]["observed"], "printing")
        self.assertEqual(rows[1]["observed"], "mixed")
        self.assertEqual(rows[1]["point_times"], [10, 12])
        self.assertEqual(rows[2]["observed"], "unobserved")
        self.assertEqual(rows[2]["end"], 30)

    def test_gaps(self):
        self.assertEqual([r["start"] for r in self.rows(missing=[7, 14])][:2], [20, 30])
        self.assertEqual(list(segments([(i, [-60.]*12) for i in range(10) if i != 8],
                                       {}, session="x", channel="y")), [])
        with self.assertRaises(ValueError):
            fit_print_reference(self.rows(), 129)

    def test_short_peak_is_separate_from_typical_spectrum(self):
        source = [(i, [-25.] + [-60.]*11 if i == 5 else [-60.]*12) for i in range(10)]
        row = list(segments(source, {}, session="new", channel="test"))[0]
        ref = fit_print_reference(self.rows(), 130)
        self.assertEqual(row["elevated_seconds"], 1)
        self.assertGreater(row["peak_excess"], 10)
        self.assertGreater(score(row, ref)["shape"], 0.)
        self.assertEqual(score(row, ref)["typical_shape"], 0.)

    def test_same_level_change_and_timbre(self):
        rows = self.rows()
        ref = fit_print_reference(rows, 130)
        self.assertEqual(ref["starts"], [0, 60, 120])
        self.assertIsNone(score(rows[12], ref))
        self.assertEqual(score(rows[13], ref)["shape"], 0.)
        shifted = list(segments(((i, [-50.]*12) for i in range(10)), {}, session="new", channel="test"))[0]
        self.assertAlmostEqual(score(shifted, ref)["shape"], 0.)
        self.assertAlmostEqual(score(shifted, ref)["bands"], 4.)
        tone = list(segments(((i, [-50.]+[-60.]*11) for i in range(10)), {}, session="new", channel="test"))[0]
        self.assertGreater(score(tone, ref)["shape"], 0.)
        with self.assertRaises(ValueError):
            score(dict(shifted, channel="other"), ref)


if __name__ == "__main__":
    unittest.main()
