"""Native C -> synthetic radio -> Swift, with no Bluetooth manager or USB (MIT)."""
import base64
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tools"))
import ble_mac
FIXTURE = sys.argv.pop() if __name__ == "__main__" else None


def packets(rows):
    data = "".join(" ".join(map(str,row))+"\n" for row in rows)
    result = subprocess.check_output([FIXTURE, "--stream"], input=data.encode())
    assert len(result) == 19*len(rows)
    return [result[i:i+19] for i in range(0,len(result),19)]


def decode(binary, payloads):
    data = b"".join((base64.b64encode(p) if p is not None else b"-")+b"\n" for p in payloads)
    return list(map(json.loads,subprocess.check_output([binary, "decode"], input=data).splitlines()))


class Scan(unittest.TestCase):
    def test_inactive_manager_vs_empty_scan(self):
        # An unanswered system prompt may leave only start, end and summary.
        with tempfile.TemporaryDirectory() as d:
            def launch(command, **kwargs):
                rows = [{"type":"start"}, *events, {"type":"end", "reason":"end"},
                        {"type":"summary", "received":0}]
                Path(command[-1]).write_text("".join(json.dumps(r)+"\n" for r in rows))
                return process

            with patch.object(ble_mac, "EXE", Path(__file__)), patch.object(ble_mac, "SOURCES", []), \
                    patch.object(subprocess, "Popen", side_effect=launch) as popen, \
                    contextlib.redirect_stdout(io.StringIO()):
                process = popen.return_value
                process.returncode = process.poll.return_value = 0
                events = []
                with self.assertRaisesRegex(SystemExit, "never started"):
                    ble_mac.capture("scan", 1, Path(d)/"pending")
                events.append({"type":"scanning"})
                ble_mac.capture("scan", 1, Path(d)/"empty")
                with self.assertRaisesRegex(SystemExit, "No valid"):
                    ble_mac.capture("target", 1, Path(d)/"empty-receiver")


@unittest.skipUnless(FIXTURE and sys.platform == "darwin", "Requires macOS and native fixture")
class Wireless(unittest.TestCase):
    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as d:
            binary = Path(d)/"decoder"
            subprocess.run(["swiftc", "-warnings-as-errors", ROOT/"host/mac/Packet.swift",
                            ROOT/"host/mac/main.swift", "-o",binary],check=True)
            bands = [-200*i for i in (0,1,2,3,7,9,13,21,35,50,61,63)]
            cases = [(65535,5,1,1234,436,0,0,0), (65536,5,2,3999,436,0,257,1),
                     (65539,8,0,0,436,0,1,0), (65540,1,1,0,436,0,1,0),
                     (65541,7,2,3000,436,0,1,0), (12,0,0,0,218,0,0,0),
                     (13,0,0,0,436,1,0,0)]
            raw = packets([[*c,-4900,*bands] for c in cases])
            corrupt = bytearray(raw[0])
            corrupt[8] ^= 1
            rows = decode(binary, [*raw[:5],raw[4],corrupt,b"bad",bytes(19),None,*raw[5:]])
            self.assertEqual(rows[0]["bands_dbfs"],[v//100 for v in bands])
            self.assertEqual(rows[0]["rms_dbfs"],-49)
            self.assertEqual(rows[0]["score_milli"],1234)
            self.assertEqual(rows[1]["gap"],0)
            self.assertTrue(rows[1]["clipped"])
            self.assertEqual(rows[1]["skipped_mod256"],1)
            self.assertEqual(rows[2]["gap"],2)
            self.assertEqual([r["led"] for r in rows[:5]],["LD1","LD2","LD3","LD1","LD2"])
            self.assertEqual(rows[-3]["boot_cal_pct"],50)
            self.assertEqual(rows[-2]["led"],"LD2/LD3")
            self.assertEqual([rows[-1][k] for k in ("segments","received","missingWithinSegments",
                                                   "duplicates","invalid")],[2,7,2,1,3])
            self.assertTrue(decode(binary, [raw[4],raw[1]])[1]["discontinuity"])


if __name__ == "__main__":
    unittest.main()
