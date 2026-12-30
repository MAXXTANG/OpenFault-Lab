"""Meaningful v1/v2, corruption, recording, labeling and replay regressions (MIT)."""
import copy
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import wave

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"host"))
from openfault.events import validate, record, unwrap
from openfault.raw import read_frames, encode, spike_payload, capture, FrameError, serial_reader, serial_frames, check_interruption
from openfault.live import LiveSession, ReplaySource
from openfault.session import MarkerState, validate_metadata, marker_row
from openfault.comparison import compare_capture, linear_reference
from openfault.review import review_session
from openfault.wav import CheckpointWav
EXTRACTOR, DEMO, RAW_TEST = map(Path, sys.argv[1:4])
sys.argv = sys.argv[:1]


def metadata(raw=False):
    return {"session_id": "synthetic_test", "device_id": "simulated_fan", "fan_model": "SYNTHETIC",
            "supply_voltage_v": 9, "microphone_distance_cm": 20, "microphone_direction": "SYNTHETIC",
            "fixture": "SYNTHETIC SOFTWARE ONLY", "firmware_commit": "1"*40, "elf_sha256": "2"*64,
            "schema_version": 2, "raw_capture": raw, "environment": "software test", "operator_notes": "not measured",
            "dataset_license": "UNRELEASED"}


class V2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.json_lines = subprocess.check_output([str(DEMO)], text=True).splitlines()
        cls.events = [json.loads(line) for line in cls.json_lines]
        cls.binary = subprocess.check_output([str(DEMO), "--raw"])
        cls.frames = list(read_frames(io.BytesIO(cls.binary).read))

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_shared_c_v2_json_and_states(self):
        for event in self.events:
            validate(event, "synthetic")
        rows = self.events[1:]
        self.assertEqual({e["state"] for e in rows}, {"calibrating", "normal", "anomaly"})
        self.assertEqual(rows[499]["cal_accepted"], 468)
        self.assertEqual(rows[542]["state"], "anomaly")
        self.assertEqual(rows[606]["state"], "anomaly")
        self.assertEqual(rows[607]["state"], "normal")
        summary = record(self.json_lines, self.root/"v2", "synthetic", "fan", "synthetic")
        self.assertEqual(summary["feature_events"], 650)

    def test_v2_malformed_and_raw_rejected(self):
        valid = self.events[1]
        for mutation in ({"rms_ppb": True}, {"v": True}, {"sample_rate_hz": "15957"},
                         {"bands_dbfs_centi": [-5000]*11}, {"rms_dbfs_centi": -16001},
                         {"cal_seen": 513}, {"pcm": [1, 2, 3]}, {"settling": 1}):
            with self.assertRaises(ValueError):
                validate(dict(valid, **mutation), "synthetic")
        boot = json.loads(self.frames[0][4])
        with self.assertRaisesRegex(ValueError, "Raw mode"):
            validate(boot, "synthetic")
        validate(boot, "synthetic", allow_raw=True)
        with self.assertRaises(ValueError):
            unwrap({"event": valid, "host_elapsed_ms": float("nan")})

    def test_c_frame_crc_and_pattern(self):
        raw = subprocess.check_output([str(RAW_TEST), "emit"])
        frames = list(read_frames(io.BytesIO(raw).read))
        self.assertEqual(frames[0][4], spike_payload(42, 1024, 24))
        changed = bytearray(raw); changed[-1] ^= 1
        with self.assertRaisesRegex(FrameError, "CRC"):
            list(read_frames(io.BytesIO(changed).read))
        with self.assertRaisesRegex(FrameError, "Truncated"):
            list(read_frames(io.BytesIO(raw[:-1]).read))
        with self.assertRaisesRegex(FrameError, "header"):
            list(read_frames(io.BytesIO(b"x"*20).read))

    def test_raw_wav_and_feature_consistency(self):
        summary = capture(iter(self.frames), self.root/"raw", metadata(True), "synthetic")
        self.assertTrue(summary["audio_integrity_valid"])
        self.assertIsNone(summary["baseline_valid"])
        self.assertFalse(summary["valid_for_evaluation"])
        self.assertEqual(summary["audio_frames"], 650)
        with wave.open(str(self.root/"raw/audio.wav")) as stream:
            self.assertEqual((stream.getsampwidth(), stream.getframerate(), stream.getnframes()), (3, 15957, 650*1024))
        result = compare_capture(self.root/"raw", EXTRACTOR, self.root/"comparison")
        self.assertTrue(result["passed"])
        self.assertLess(result["max_error_db"], .01)
        self.assertFalse(result["valid_for_evaluation"])

    def test_pcm16_fallback_reports_quantization_limits(self):
        boot = json.loads(self.frames[0][4]); boot["raw_bits"] = 16
        values = [int.from_bytes(self.frames[1][4][i:i+3], "little", signed=True) for i in range(0, 3072, 3)]
        payload = b"".join(((abs(v)//256)*(-1 if v < 0 else 1)).to_bytes(2, "little", signed=True) for v in values)
        binary = (encode(2, 0, 0, 0, json.dumps(boot).encode())+encode(1, 16, 1024, 0, payload)+
                  encode(2, 0, 0, 1, self.frames[2][4]))
        capture(read_frames(io.BytesIO(binary).read), self.root/"pcm16", metadata(True), "synthetic")
        result = compare_capture(self.root/"pcm16", EXTRACTOR, self.root/"pcm16_compare")
        self.assertTrue(result["passed"])
        self.assertGreater(result["quantization_limited_comparisons"], 0)

    def test_serial_timeout_is_not_clean_eof(self):
        class TimedOut:
            def read(self, count):
                return b""
        with self.assertRaisesRegex(FrameError, "timeout"):
            list(read_frames(serial_reader(TimedOut())))

    def test_serial_startup_prefix_is_retained_and_boot_aligned(self):
        prefix = b'old v1 telemetry\npartial'
        binary = b''.join(encode(*frame[:4], frame[4]) for frame in self.frames[:3])
        device = io.BytesIO(prefix+binary)
        summary = capture(serial_frames(device, self.root/"aligned", 0), self.root/"aligned", metadata(True), "synthetic")
        self.assertEqual((self.root/"aligned/startup_prefix.bin").read_bytes(), prefix)
        self.assertEqual(summary["audio_frames"], 1)
        self.assertEqual(summary["startup_alignment"]["discarded_pre_boot_bytes"], len(prefix))

    def test_raw_missing_frame_invalidates_without_splicing(self):
        frames = self.frames[:3] + self.frames[5:7] # Remove audio/feature sequence 1.
        with self.assertRaisesRegex(FrameError, "missing_audio"):
            capture(iter(frames), self.root/"gap", metadata(True), "synthetic")
        summary = json.loads((self.root/"gap/session.json").read_text())
        self.assertFalse(summary["valid_for_evaluation"])
        self.assertEqual(summary["missing_audio_frames"], 1)
        self.assertEqual(summary["audio_frames"], 1)
        with self.assertRaisesRegex(ValueError, "invalid"):
            compare_capture(self.root/"gap", EXTRACTOR, self.root/"bad")

    def test_raw_dashboard_abort_after_pair_is_not_clean_completion(self):
        frames=check_interruption(iter(self.frames[:3]),lambda:True)
        with self.assertRaisesRegex(InterruptedError,'SIGTERM'):
            capture(frames,self.root/'aborted',metadata(True),'synthetic')
        summary=json.loads((self.root/'aborted/session.json').read_text())
        self.assertFalse(summary['complete'] or summary['valid_for_evaluation'])
        with wave.open(str(self.root/'aborted/audio.wav')) as reader:
            self.assertEqual(reader.getnframes(),1024)

    def test_wav_close_error_preserves_original_error_and_session(self):
        class CloseFails(CheckpointWav):
            def close(self):
                super().close()
                raise OSError('close failed')
        original=FrameError('primary CRC error','crc_errors')
        def failed_frames():
            yield from self.frames[:3]
            raise original
        with mock.patch('openfault.raw.CheckpointWav',CloseFails):
            with self.assertRaises(FrameError) as caught:
                capture(failed_frames(),self.root/'close-error',metadata(True),'synthetic')
        self.assertIs(caught.exception,original)
        summary=json.loads((self.root/'close-error/session.json').read_text())
        self.assertEqual(summary['error'],'primary CRC error')
        self.assertIn('close failed',summary['wav_finalize_error'])
        self.assertFalse(summary['complete'] or summary['audio_integrity_valid'] or summary['valid_for_evaluation'])

    def test_close_failure_after_clean_eof_is_persisted_and_raised(self):
        class CloseFails(CheckpointWav):
            def close(self):
                super().close()
                raise OSError('final close failed')
        with mock.patch('openfault.raw.CheckpointWav',CloseFails):
            with self.assertRaisesRegex(OSError,'final close failed'):
                capture(iter(self.frames[:3]),self.root/'clean-close-error',metadata(True),'synthetic')
        summary=json.loads((self.root/'clean-close-error/session.json').read_text())
        self.assertIn('final close failed',summary['wav_finalize_error'])
        self.assertFalse(summary['complete'] or summary['audio_integrity_valid'] or summary['valid_for_evaluation'])

    def test_audio_integrity_is_separate_from_known_baseline(self):
        unknown=capture(iter(self.frames[:3]),self.root/'baseline-unknown',metadata(True),'synthetic')
        self.assertTrue(unknown['complete'] and unknown['audio_integrity_valid'])
        self.assertIsNone(unknown['baseline_valid'])
        self.assertFalse(unknown['valid_for_evaluation'])
        for valid in (False,True):
            event={'type':'calibration_summary','v':2,'seen':8,'accepted':8,
                   'rejected_clipped':0,'rejected_outlier':0,'clipped_samples':0,
                   'mean_dbfs_centi':-6000 if valid else -14000,'std_db_centi':0,
                   'valid':valid,'reason':'none' if valid else 'no_signal','min_signal_dbfs_centi':-12000}
            frames=self.frames[:3]+[(2,0,0,2,json.dumps(event).encode())]
            summary=capture(iter(frames),self.root/('baseline-'+str(valid)),metadata(True),'synthetic')
            self.assertTrue(summary['complete'] and summary['audio_integrity_valid'])
            self.assertIs(summary['baseline_valid'],valid)
            self.assertIs(summary['valid_for_evaluation'],valid)

    def test_crc_error_keeps_failed_session(self):
        changed = bytearray(self.binary); changed[-1] ^= 1
        with self.assertRaises(FrameError):
            capture(read_frames(io.BytesIO(changed).read), self.root/"bad", metadata(True), "synthetic")
        summary = json.loads((self.root/"bad/session.json").read_text())
        self.assertEqual(summary["crc_errors"], 1)
        self.assertFalse(summary["complete"])

    def test_raw_boot_and_pairing_required(self):
        for frames in (self.frames[1:3], self.frames[:2], self.frames[:3]+self.frames[:1]):
            out = self.root/str(len(list(self.root.iterdir())))
            with self.assertRaises(ValueError):
                capture(iter(frames), out, metadata(True), "synthetic")
            self.assertFalse(json.loads((out/"session.json").read_text())["complete"])

    def test_marker_roundtrip_and_prediction_independence(self):
        session = LiveSession(self.root/"live", metadata(), "synthetic")
        session.consume({"event": self.events[1], "host_elapsed_ms": 0})
        start = session.mark("speed_low", "start")
        end = session.mark("speed_low", "end")
        self.assertEqual(start["event"]["scene"], "speed_low")
        self.assertIn("host_time_utc", start)
        self.assertGreaterEqual(end["host_elapsed_ms"], start["host_elapsed_ms"])
        session.finish()
        replay = LiveSession(self.root/"replay", metadata(), "synthetic", replay=True)
        replay.run(ReplaySource(self.root/"live/events.jsonl", speed=1e6))
        labels = [row["event"] for row in replay.rows if row["event"].get("type") == "marker"]
        self.assertEqual([e["edge"] for e in labels], ["start", "end"])
        self.assertIsNone(replay.error)
        self.assertEqual(replay.feature_count, 1)

    def test_marker_pairing_errors_and_metadata(self):
        validate_metadata(metadata())
        validate_metadata(dict(metadata(), supply_voltage_v=None, microphone_distance_cm=None), transport_spike=True)
        for change in ({"elf_sha256": "unknown"}, {"raw_capture": 1}, {"supply_voltage_v": -1}):
            with self.assertRaises(ValueError):
                validate_metadata(dict(metadata(), **change))
        state = MarkerState()
        with self.assertRaises(ValueError):
            state.apply(marker_row("normal", "end", 1, 0)["event"])
        state.apply(marker_row("normal", "start", 1, 0)["event"])
        with self.assertRaises(ValueError):
            state.apply(marker_row("other", "start", 2, 1)["event"])
        with self.assertRaises(ValueError):
            state.apply(marker_row("other", "end", 2, 1)["event"])

    def test_raw_marker_journal(self):
        queue = [marker_row("normal_a", "start", 1, 0), marker_row("normal_a", "end", 2, 1)]
        def drain():
            value = list(queue); queue.clear(); return value
        summary = capture(iter(self.frames[:3]), self.root/"markers", metadata(True), "synthetic", markers=drain)
        self.assertTrue(summary["labels_complete"])
        rows = [json.loads(line) for line in (self.root/"markers/events.jsonl").read_text().splitlines()]
        self.assertEqual(rows[0]["event"]["type"], "marker")

    def test_raw_session_journal_replays_without_audio(self):
        capture(iter(self.frames[:3]), self.root/"raw", metadata(True), "synthetic")
        session = LiveSession(self.root/"replay", metadata(), "synthetic", replay=True)
        session.run(ReplaySource(self.root/"raw/events.jsonl", speed=1e6))
        self.assertIsNone(session.error)
        self.assertEqual(session.feature_count, 1)
        self.assertFalse(list((self.root/"replay").glob("*.wav")))

    def test_live_features_and_markers_share_one_clock(self):
        session = LiveSession(self.root/"clocks", metadata(), "synthetic")
        session.consume({"host_elapsed_ms": 100000, "event": self.events[1]})
        session.mark("A", "start")
        session.consume({"host_elapsed_ms": 1, "event": self.events[2]})
        session.mark("A", "end")
        session.finish()
        timestamps = [json.loads(line)["host_elapsed_ms"] for line in (self.root/"clocks/events.jsonl").read_text().splitlines()]
        self.assertEqual(timestamps, sorted(timestamps))

    def test_live_overrun_marks_incomplete(self):
        session = LiveSession(self.root/"live", metadata(), "synthetic")
        with self.assertRaisesRegex(ValueError, "overrun"):
            session.consume({"event": dict(self.events[1], overruns=1), "host_elapsed_ms": 0})
        session.error = "Device overrun"; session.finish()
        self.assertFalse(json.loads((self.root/"live/session.json").read_text())["complete"])

    def test_failed_calibration_keeps_host_live_and_retry_visible(self):
        failure = {"type": "calibration_summary", "v": 2, "seen": 8, "accepted": 8,
                   "rejected_clipped": 0, "rejected_outlier": 0, "clipped_samples": 0,
                   "mean_dbfs_centi": -14000, "std_db_centi": 0, "valid": False,
                   "reason": "no_signal", "min_signal_dbfs_centi": -12000}
        validate(failure, "synthetic")
        with self.assertRaises(ValueError):
            validate({k: v for k, v in failure.items() if k != "min_signal_dbfs_centi"}, "synthetic")
        session = LiveSession(self.root/"retry", metadata(), "synthetic")
        session.consume({"host_elapsed_ms": 0, "event": self.events[1]})
        session.consume({"host_elapsed_ms": 1, "event": failure})
        self.assertIsNone(session.error)
        self.assertFalse(session.finished)
        self.assertFalse(session.snapshot()["summary"]["baseline_valid"])
        session.consume({"host_elapsed_ms": 2, "event": {"type": "calibration_reset"}})
        success = dict(failure, mean_dbfs_centi=-6000, valid=True, reason="none")
        session.consume({"host_elapsed_ms": 3, "event": success})
        session.consume({"host_elapsed_ms": 4, "event": self.events[2]})
        session.finish()
        self.assertEqual(session.feature_count, 2)
        self.assertEqual(session.calibration_failures, 1)
        self.assertTrue(session.snapshot()["summary"]["baseline_valid"])

    def test_printer_feature_metadata_and_stability_gate(self):
        template = json.loads((ROOT/"dataset/session.p1s.example.json").read_text())
        with self.assertRaises(ValueError):
            validate_metadata(template)
        doc = metadata()
        del doc["fan_model"], doc["supply_voltage_v"]
        doc.update(device_id="printer_01", printer_model="Bambu Lab P1S", print_job="fixture_A",
                   reference_phase="middle walls")
        self.assertEqual(set(template), set(doc))
        validate_metadata(doc)
        for change in ({"raw_capture": True}, {"schema_version": 1}, {"supply_voltage_v": 9},
                       {"reference_phase": " "}, {"print_job": "REPLACE_ME"}, {"microphone_distance_cm": None}):
            with self.assertRaises(ValueError):
                validate_metadata(dict(doc, **change))
        with self.assertRaises(ValueError):
            validate_metadata(doc, transport_spike=True)
        with self.assertRaises(ValueError):
            LiveSession(self.root/"wrong_source", doc, "synthetic")
        feature = dict(self.events[1], source="microphone")
        boot = dict(self.events[0], mode="microphone")
        failure = {"type": "calibration_summary", "v": 2, "seen": 468, "accepted": 463,
                   "rejected_clipped": 0, "rejected_outlier": 5, "clipped_samples": 0,
                   "mean_dbfs_centi": -6873, "std_db_centi": 718, "valid": False,
                   "reason": "unstable_baseline", "min_signal_dbfs_centi": -12000}
        with self.assertRaises(ValueError):
            validate(dict(failure, valid=True), "microphone")
        success = dict(failure, valid=True, reason="none", std_db_centi=206)
        reset = {"type": "calibration_reset"}
        session = LiveSession(self.root/"printer", doc, "microphone")
        for event in (feature, failure):
            session.consume({"event": event})
        self.assertFalse(session.snapshot()["summary"]["baseline_valid"])
        self.assertEqual(session.snapshot()["calibration"]["reason"], "unstable_baseline")
        session.consume({"event": reset})
        self.assertIsNone(session.snapshot()["calibration"])
        session.consume({"event": dict(failure, valid=True, reason="none")})
        legacy = session.snapshot()["summary"]
        self.assertTrue(legacy["baseline_valid"])
        self.assertFalse(legacy["printer_baseline_usable"])
        session.consume({"event": reset})
        session.consume({"event": success})
        self.assertTrue(session.snapshot()["summary"]["baseline_valid"])
        self.assertTrue(session.snapshot()["summary"]["printer_baseline_usable"])
        session.consume({"event": boot})
        session.finish()
        report = session.snapshot()["summary"]
        self.assertEqual(report["calibration_failures"], 1)
        self.assertIsNone(report["baseline_valid"])
        self.assertFalse(report["printer_baseline_usable"])
        self.assertFalse(report["capture_healthy"])
        for index, end in enumerate((boot, reset)):
            summary = record(map(json.dumps, (feature, failure, reset, success, end)),
                             self.root/f"record_{index}", "test", "printer", "microphone", "replay")
            self.assertIsNone(summary["baseline_valid"])
            self.assertEqual(summary["calibration_failures"], 1)

    def test_printer_review_rejects_labels_under_broad_or_missing_baselines(self):
        session = self.root/"review_print"
        session.mkdir()
        (session/"session.json").write_text(json.dumps({"complete": True, "source": "microphone",
                                                       "printer_model": "Bambu Lab P1S"}))
        cal = {"type": "calibration_summary", "v": 2, "seen": 468, "accepted": 468,
               "rejected_clipped": 0, "rejected_outlier": 0, "clipped_samples": 0,
               "mean_dbfs_centi": -6873, "std_db_centi": 300, "valid": True}
        feature = dict(self.events[501], source="microphone")
        def review(events):
            rows = [{"host_elapsed_ms": i, "event": event} for i, event in enumerate(events)]
            (session/"events.jsonl").write_text("".join(json.dumps(r)+"\n" for r in rows))
            return review_session(session, {"walls": "normal"}, session/"metrics.json")
        scene = [marker_row("walls", "start", 1, 0)["event"], feature, marker_row("walls", "end", 2, 2)["event"]]
        reset = {"type": "calibration_reset"}
        for prefix in ([], [dict(cal, std_db_centi=301)], [cal, reset]):
            with self.assertRaisesRegex(ValueError, "stable baseline"):
                review(prefix+scene)
        with self.assertRaisesRegex(ValueError, "changed during"):
            review([cal, scene[0], reset]+scene[1:])
        self.assertEqual(review([cal]+scene)["normal_alert_episodes"], 0)

    def test_raw_calibration_failure_does_not_end_transport(self):
        failure = {"type": "calibration_summary", "v": 2, "seen": 8, "accepted": 8,
                   "rejected_clipped": 0, "rejected_outlier": 0, "clipped_samples": 0,
                   "mean_dbfs_centi": -14000, "std_db_centi": 0, "valid": False,
                   "reason": "no_signal", "min_signal_dbfs_centi": -12000}
        def control(seq, event):
            return (2, 0, 0, seq, json.dumps(event).encode())
        frames = list(self.frames[:3])+[control(2, failure), control(3, {"type": "calibration_reset"}),
                 control(4, dict(failure, mean_dbfs_centi=-6000, valid=True, reason="none")),
                 self.frames[3], (2, 0, 0, 5, self.frames[4][4])]
        summary = capture(iter(frames), self.root/"raw_retry", metadata(True), "synthetic")
        self.assertEqual(summary["audio_frames"], 2)
        self.assertEqual(summary["calibration_failures"], 1)
        self.assertTrue(summary["complete"] and summary["valid_for_evaluation"])

    def test_completed_endpoint_with_gap_is_not_healthy(self):
        session = LiveSession(self.root/"gap", metadata(), "synthetic")
        session.consume({"host_elapsed_ms": 0, "event": self.events[1]})
        session.consume({"host_elapsed_ms": 1, "event": dict(self.events[2], seq=10)})
        session.finish()
        summary = json.loads((self.root/"gap/session.json").read_text())
        self.assertEqual(summary["missing_sequence_events"], 9)
        self.assertFalse(summary["capture_healthy"])

    def test_operator_event_counts_and_no_prediction_labels(self):
        output = self.root/"review"; output.mkdir()
        (output/"session.json").write_text(json.dumps({"complete": True, "source": "synthetic", "labels_complete": True}))
        rows = []
        def mark(scene, edge, ident, stamp):
            rows.append(marker_row(scene, edge, ident, stamp))
        def feature(seq, stamp, state):
            rows.append({"host_elapsed_ms": stamp, "event": dict(self.events[1], seq=seq, uptime_ms=seq*64,
                         state=state, settling=False, cal_seen=468, cal_accepted=468)})
        mark("A", "start", 1, 0); feature(0, 1, "normal"); feature(1, 65, "anomaly"); mark("A", "end", 2, 100)
        mark("B", "start", 3, 101); feature(2, 129, "anomaly"); feature(3, 193, "normal"); feature(4, 257, "anomaly"); mark("B", "end", 4, 300)
        (output/"events.jsonl").write_text("".join(json.dumps(r)+"\n" for r in rows))
        result = review_session(output, {"A": "normal", "B": "machine_change"}, output/"review.json")
        self.assertEqual(result["normal_alert_episodes"], 1)
        self.assertEqual(result["machine_events"], 1)
        self.assertEqual(result["detected_machine_events"], 1)
        self.assertEqual(result["scenes"][1]["delay_host_ms"], 156)
        with self.assertRaisesRegex(ValueError, "explicit ground"):
            review_session(output, {"A": "normal"}, output/"bad.json")

    def test_led_freshness_and_board_state_are_independent_of_printer_screen(self):
        doc = metadata()
        del doc["fan_model"], doc["supply_voltage_v"]
        doc.update(printer_model="Bambu Lab P1S", print_job="fixture_A", reference_phase="walls")
        session = LiveSession(self.root/"lamps", doc, "microphone")

        def indicator():
            value = session.snapshot()["indicator"]
            return value["status"], value["pattern"]

        def send(event):
            session.consume({"event": event})

        summary = {"type": "calibration_summary", "v": 2, "seen": 468, "accepted": 468,
                   "rejected_clipped": 0, "rejected_outlier": 0, "clipped_samples": 0,
                   "mean_dbfs_centi": -5550, "std_db_centi": 405, "valid": True,
                   "reason": "none", "min_signal_dbfs_centi": -12000}
        with mock.patch("openfault.live.time.monotonic", return_value=session.start) as clock:
            self.assertEqual(indicator(), ("waiting", None))
            send(dict(self.events[1], source="microphone"))
            self.assertEqual(indicator(), ("live", "LD3"))
            send(summary)
            send(dict(self.events[501], source="microphone"))
            self.assertFalse(session.snapshot()["summary"]["printer_baseline_usable"])
            self.assertEqual(indicator(), ("live", "LD1"))
            clock.return_value += 2.01
            send({"type": "health", "sample_rate_hz": 15957, "captured_windows": 502,
                  "processed_windows": 502, "overruns": 0, "process_ms_max": 12})
            self.assertEqual(indicator(), ("stale", None))
            send(dict(self.events[550], source="microphone"))
            self.assertEqual(indicator(), ("live", "LD2"))
            send({"type": "calibration_reset"})
            self.assertEqual(indicator(), ("waiting", None))
            send(dict(self.events[551], source="microphone", state="calibrating"))
            self.assertEqual(indicator(), ("missing_summary", None))
            send(dict(summary, valid=False, reason="unstable_baseline"))
            self.assertEqual(indicator(), ("live", "LD2_LD3"))
            send(dict(self.events[0], mode="microphone"))
            self.assertEqual(indicator(), ("waiting", None))
            send(dict(self.events[501], source="microphone"))
            self.assertEqual(indicator(), ("live", "LD1"))
            session.finish()
            self.assertEqual(indicator(), ("ended", None))

    def test_led_source_and_disconnect_handling(self):
        normal = dict(self.events[501], source="microphone")
        legacy = {key: normal[key] for key in ("seq", "uptime_ms", "state", "source",
                                               "score_milli", "clipped", "dominant_hz")}
        legacy.update(v=1, rms_milli=1)
        for name, event in (("legacy", legacy), ("raw", normal), ("synthetic", self.events[501])):
            session = LiveSession(self.root/name, metadata(raw=name == "raw"), event["source"], replay=True)
            session.consume({"host_elapsed_ms": 0, "event": event})
            session.finish()
            self.assertEqual(session.snapshot()["indicator"]["status"], "unsupported")
        replay = LiveSession(self.root/"saved", metadata(), "microphone", replay=True)
        replay.consume({"host_elapsed_ms": 0, "event": normal})
        replay.finish()
        self.assertEqual(replay.snapshot()["indicator"], {"status": "replay", "pattern": "LD1", "age_ms": None})
        session = LiveSession(self.root/"disconnected", metadata(), "microphone")
        session.consume({"event": normal})
        source = mock.Mock()
        source.rows.side_effect = OSError("USB disconnected")
        session.run(source)
        self.assertEqual(session.snapshot()["indicator"]["status"], "error")
        self.assertIsNone(session.snapshot()["indicator"]["pattern"])

    def test_poll_after_finish_does_not_rewrite_session(self):
        replay = LiveSession(self.root/"closed", metadata(), "microphone", replay=True)
        replay.consume({"host_elapsed_ms": 0, "event": dict(self.events[501], source="microphone")})
        replay.finish()
        saved = json.loads((replay.output/"session.json").read_text())
        with mock.patch.object(Path, "write_text", side_effect=AssertionError("late write")):
            for _ in range(2):
                self.assertEqual(replay.snapshot()["summary"], saved)

    def test_retained_linear_rule_can_compare_v2(self):
        path = self.root/"v2.jsonl"; path.write_text("\n".join(self.json_lines)+"\n")
        result = linear_reference(path)
        self.assertEqual(len(result["rows"]), 650)
        self.assertEqual(result["rows"][542]["reference_state"], "anomaly")
        self.assertEqual(result["rows"][600]["reference_state"], "normal")


if __name__ == "__main__":
    unittest.main()
