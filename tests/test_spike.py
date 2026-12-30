"""Acceptance checks reject a slow/dropped synthetic stream despite perfect CRC (MIT)."""
import copy
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"host"))
from openfault.spike import assess_spike


class SpikeAcceptanceTests(unittest.TestCase):
    def fixture(self, interval=65):
        rows = [{"host_elapsed_ms": round(i*interval, 3), "event": {"seq": i, "uptime_ms": round(i*interval)}} for i in range(9308)]
        summary = {"transport": "serial", "source": "synthetic", "transport_spike": True, "elf_sha256": "a"*64,
                   "baud": 921600, "raw_bits": 24, "complete": True, "valid_for_evaluation": True,
                   "error": None, "audio_frames": len(rows), "feature_events": len(rows), "boot_events": 1, "calibration_resets": 0,
                   **{k: 0 for k in ("crc_errors", "framing_errors", "missing_audio_frames", "missing_json_frames",
                                     "pattern_errors", "feature_sequence_gaps", "overruns")}}
        return summary, rows

    def test_expected_cadence_and_volume(self):
        summary, rows = self.fixture()
        self.assertTrue(assess_spike(summary, rows, "a"*64)["passed"])

    def test_slow_stream_fails_despite_zero_crc(self):
        summary, rows = self.fixture(70)
        result = assess_spike(summary, rows, "a"*64)
        self.assertFalse(result["passed"])
        self.assertFalse(result["cadence_passed"])

    def test_insufficient_volume_and_one_late_window(self):
        summary, rows = self.fixture()
        self.assertFalse(assess_spike(dict(summary, audio_frames=9000), rows[:9000], "a"*64)["passed"])
        # A permanent delay must fail even if the mean interval barely changes.
        for row in rows[100:]:
            row["event"]["uptime_ms"] += 5
        self.assertFalse(assess_spike(summary, rows, "a"*64)["passed"])

    def test_compensated_timestamp_jitter(self):
        summary, rows = self.fixture()
        rows[499]["event"]["uptime_ms"] += 8  # 73 + 57 = 130 ms.
        self.assertTrue(assess_spike(summary, rows, "a"*64)["passed"])

    def test_unrecovered_or_persistent_timestamp_excursion(self):
        summary, rows = self.fixture()
        rows[-1]["event"]["uptime_ms"] += 8
        self.assertFalse(assess_spike(summary, rows, "a"*64)["passed"])
        rows[-1]["event"]["uptime_ms"] -= 8
        for row in rows[499:501]:
            row["event"]["uptime_ms"] += 8
        self.assertFalse(assess_spike(summary, rows, "a"*64)["passed"])

    def test_interrupted_capture_cannot_pass_on_cadence_alone(self):
        summary, rows = self.fixture()
        result = assess_spike(dict(summary, complete=False, valid_for_evaluation=False), rows, "a"*64)
        self.assertTrue(result["cadence_passed"])
        self.assertFalse(result["passed"])

    def test_replay_and_wrong_image_do_not_pass(self):
        summary, rows = self.fixture()
        self.assertFalse(assess_spike(dict(summary, transport="binary_replay"), rows, "a"*64)["passed"])
        self.assertFalse(assess_spike(summary, rows, "b"*64)["passed"])


if __name__ == "__main__":
    unittest.main()
