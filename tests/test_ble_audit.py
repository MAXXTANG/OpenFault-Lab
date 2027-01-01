"""Paired, synthetic USB and BLE observations (MIT)."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
from audit_ble import align_boot, audit
from openfault.events import validate
from test_shadow_audit import feature


def compare(seqs, rows, **counts):
    usb = [dict(feature(i), cal_target=436, cal_seen=436, cal_accepted=436,
                phase="running", base_milli=0, base_state="normal") for i in seqs]
    summary = dict(type="summary", received=len(rows), segments=1, invalid=0, duplicates=0,
                   missingWithinSegments=0)
    summary.update(counts)
    return audit(map(json.dumps,usb),map(json.dumps,[dict(type="subscribed"), *rows, summary]))


class Audit(unittest.TestCase):
    def test_stream_alignment_wrap_and_ambiguity(self):
        event = dict(seq16=0, gap=0, phase="running", host_time_utc="2026-01-01T00:00:01Z")
        rows = iter([(feature(65536), False)])
        row, stamp = align_boot(rows, event, 65535, 1767225600.94)
        self.assertEqual(row["seq"], 65536)
        with self.assertRaises(ValueError):
            align_boot(iter(()), event, None, None)
        for change, age in ((dict(seq16=1), 4), (dict(seq16=2), .1), (dict(seq16=65535), .1)):
            with self.assertRaises(ValueError):
                align_boot(iter([(feature(65537), False)]), dict(event, **change), 65536, stamp-age)

    def test_boot_and_disconnected_tail(self):
        boot = dict(type="boot", v=2, target="NUCLEO-C5A3ZG", mode="microphone", decision="ae_v3",
                    sample_rate=15957, window=1024, raw_audio_storage=False, raw_capture=False, raw_bits=0,
                    baud=230400, reset_flags=0, transport_spike=False, std_floor_db_centi=50,
                    enter_milli=3000, exit_milli=1500, enter_windows=3, exit_windows=8)
        usb = [boot, dict(feature(0), phase="startup", cal_target=436, cal_seen=0, cal_accepted=0,
                          base_state="calibrating", state="calibrating", base_milli=0)]
        health = dict(type="health", sample_rate_hz=15957, captured_windows=1, processed_windows=1,
                      overruns=0, process_ms_max=30, ble_flags=0, ble_rx=51, ble_tx=25, ble_cnf=1,
                      ble_skip=0, ble_bad=0, ble_reject=0)
        rows = [dict(type="subscribed"),
                dict(type="of_ble_v1", seq16=0, phase="startup", state="calibrating", clipped=False,
                     rms_dbfs=-50, bands_dbfs=[-62]*12, score_milli=0, boot_cal_pct=0,
                     host_time_utc="2026-01-01T00:00:00Z"),
                dict(type="summary", received=1, segments=1, invalid=0, duplicates=0, missingWithinSegments=0)]
        def check(tail):
            return audit(map(json.dumps, usb+tail), map(json.dumps, rows), from_boot=True)
        self.assertEqual(check([health])["confirmation_delta"], 0)
        with self.assertRaisesRegex(ValueError, "revision"):
            audit(map(json.dumps, usb+[health]), map(json.dumps, rows), from_boot=True, revision_c=True)
        v4 = [dict(boot, decision="ae_v4", revision="A"), usb[1], health]
        self.assertTrue(audit(map(json.dumps, v4), map(json.dumps, rows),
                              from_boot=True, v4=True)["contiguous_match"])
        with self.assertRaises(ValueError):
            audit(map(json.dumps, v4), map(json.dumps, rows), from_boot=True, revision_d=True)
        with self.assertRaises(ValueError):
            audit(map(json.dumps, v4), map(json.dumps, rows), v4=True)
        candidate = [dict(boot, revision="C"), usb[1], health]
        result = audit(map(json.dumps, candidate), map(json.dumps, rows), from_boot=True, revision_c=True)
        self.assertTrue(result["contiguous_match"])
        with self.assertRaisesRegex(ValueError, "revision"):
            audit(map(json.dumps, candidate), map(json.dumps, rows), from_boot=True)
        for tail in ([], [dict(health, ble_flags=7)]):
            with self.assertRaises(ValueError):
                check(tail)

    def test_radio_diagnostics(self):
        row = dict(type="health", sample_rate_hz=15957, captured_windows=64,
                   processed_windows=64, overruns=0, process_ms_max=45,
                   ble_flags=7, ble_rx=91, ble_tx=25, ble_cnf=1, ble_skip=63,
                   ble_bad=0, ble_reject=0)
        self.assertEqual(validate(row, "microphone"), "health")
        for change in (dict(ble_flags=64), dict(ble_rx=True), dict(ble_tx=-1), dict(raw=[])):
            with self.assertRaises(ValueError):
                validate(dict(row, **change), "microphone")
        del row["ble_skip"]
        with self.assertRaises(ValueError):
            validate(row, "microphone")

    def test_bounds(self):
        seqs = range(65534,65538)
        rows = [dict(type="of_ble_v1",seq16=i % 65536, phase="running", state="normal",
                     clipped=False, rms_dbfs=-50, bands_dbfs=[-62]*12, score_milli=0,
                     boot_cal_pct=100) for i in seqs]
        self.assertTrue(compare(seqs, rows)["contiguous_match"])
        self.assertFalse(compare(seqs, rows, invalid=1)["contiguous_match"])
        self.assertEqual(compare(seqs, rows[::2])["missing"], 1)
        with self.assertRaises(ValueError):
            compare(seqs, rows[::-1])
        with self.assertRaises(ValueError):
            compare(seqs, [])
        rows[2]["bands_dbfs"][2] = -64
        self.assertEqual(compare(seqs, rows)["mismatches"], 1)


if __name__ == "__main__":
    unittest.main()
