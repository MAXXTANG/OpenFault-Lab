"""Loopback, journal and display checks without a Bluetooth manager (MIT)."""
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tools"))
from ble_dashboard import Wireless, make_server, replay


def packet(n, **overrides):
    item = dict(type="of_ble_v1", seq16=n % 65536, segment=1, monotonic_ns=n*64_000_000,
                state="normal", phase="running", led="LD1", rms_dbfs=-45, clipped=False,
                bands_dbfs=[-64]*12, score_milli=67, cal_failed=False, boot_cal_pct=100)
    return dict(item, **overrides)


class Dashboard(unittest.TestCase):
    def test_bounded_reconnect_and_stale(self):
        with tempfile.TemporaryDirectory() as d:
            s = Wireless(Path(d), clock=lambda: 1)
            for n in range(65530, 68000):
                s.consume(packet(n))
            self.assertLessEqual(len(s.history), 1300)
            self.assertLess(len(s.snapshot()["points"]), 1000)
            self.assertEqual(s.count["received"], 2470)
            s.clock = lambda: 5
            self.assertEqual(s.snapshot()["status"], "stale")
            self.assertIsNone(s.snapshot()["packet"])
            self.assertIsNone(s.mark("noise", "point")["seq16"])
            for i, kind in enumerate(("disconnected", "scanning", "subscribed")):
                s.consume(dict(type=kind, monotonic_ns=(68000+i)*64_000_000))
                self.assertIsNone(s.snapshot()["packet"])
            s.consume(packet(68100, segment=2))
            self.assertTrue(s.history[-1][2])
            self.assertEqual(s.count["missing"], 0)
            s.consume(packet(68103, gap=2, segment=2))
            self.assertEqual(s.count["missing"], 2)
            self.assertTrue(s.history[-1][2])
            s.consume(packet(68104, phase="running", state="anomaly", led="LD2"))
            self.assertEqual(s.count["alerts"], 1)
            self.assertEqual(s.snapshot()["packet"]["led"], "LD2")

    def test_replay(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"events.jsonl"
            rows = [dict(type="subscribed", monotonic_ns=0), packet(1),
                    dict(type="summary", received=1, duplicates=0, invalid=0, missingWithinSegments=0)]
            p.write_text("".join(json.dumps(row)+"\n" for row in rows))
            s = Wireless()
            replay(s, p, 0)
            self.assertEqual(s.snapshot()["status"], "complete")
            with self.assertRaises(ValueError):
                s.mark("finished", "point")
            with self.assertRaises(ValueError):
                s.consume(dict(rows[-1], received=0))
            s.reset()
            s.consume(rows[0])
            s.finish()
            self.assertEqual(s.snapshot()["status"], "error")
            with self.assertRaises(ValueError):
                s.consume(packet(2, bands_dbfs=[-1]))

    def test_http_and_markers(self):
        with tempfile.TemporaryDirectory() as d:
            s = Wireless(Path(d))
            s.consume(packet(5, private="not in view"))
            http = make_server(s, 0, assets=ROOT/"host/openfault/wireless_web")
            thread = threading.Thread(target=http.serve_forever)
            thread.start()
            base = f"http://127.0.0.1:{http.server_port}"
            try:
                with urlopen(base+"/", timeout=2) as response:
                    page = response.read().decode()
                self.assertIn("ae_v3", page)
                self.assertNotIn("ae_v3 B", page)
                self.assertNotIn("ae_v3 C", page)
                with urlopen(base+"/api/state", timeout=2) as response:
                    state = json.load(response)
                self.assertNotIn("private", state["packet"])
                req = Request(base+"/api/marker", data=b'{"scene":"printing","edge":"point"}')
                with self.assertRaises(HTTPError):
                    urlopen(req, timeout=2)
                req.add_header("X-Marker-Token", state["marker_token"])
                with urlopen(req, timeout=2) as response:
                    self.assertEqual(json.load(response)["seq16"], 5)
                self.assertEqual(json.loads((Path(d)/"markers.jsonl").read_text())["scene"], "printing")
                with self.assertRaises(HTTPError):
                    urlopen(Request(base+"/api/state", headers={"Host":"other.invalid"}), timeout=2)
            finally:
                http.shutdown()
                http.server_close()
                thread.join()


if __name__ == "__main__":
    unittest.main()
