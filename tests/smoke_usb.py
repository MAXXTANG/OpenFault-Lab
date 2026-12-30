#!/usr/bin/env python3
"""Explicit read-only USB/HTTP integration check; not an acoustic experiment (MIT)."""
import argparse
import json
from pathlib import Path
import sys
import threading
import time
import urllib.request
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"host"))
from openfault.live import LiveSession, SerialSource
from openfault.server import make_server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    session = LiveSession(args.out, {"session_id": "usb_http_connectivity_check", "raw_capture": False,
                                   "schema_version": 1, "purpose": "connectivity_only_not_an_acoustic_trial",
                                   "metadata_status": "fixture_not_recorded"}, "microphone")
    server = make_server(session, 0)
    serving = threading.Thread(target=server.serve_forever)
    worker = threading.Thread(target=session.run, args=(SerialSource(args.port, 8),))
    serving.start(); worker.start()
    base = f"http://127.0.0.1:{server.server_port}"
    result = {"purpose": "Read-only installed-v1 USB and HTTP API integration; software markers are not physical scene labels"}
    def get(path):
        with urllib.request.urlopen(base+path, timeout=2) as response:
            return response.read()
    try:
        deadline = time.monotonic()+5
        while session.feature_count < 5 and time.monotonic() < deadline and not session.error:
            time.sleep(.05)
        if session.feature_count < 5:
            raise ValueError("No usable USB feature stream: " + str(session.error))
        state = json.loads(get("/api/state"))
        result["assets_http_200"] = {path: len(get(path)) for path in ("/", "/app.js", "/style.css")}
        for edge in ("start", "end"):
            request = urllib.request.Request(base+"/api/marker", method="POST",
                data=json.dumps({"scene": "software_api_check", "edge": edge}).encode(),
                headers={"Content-Type": "application/json", "X-Marker-Token": state["marker_token"]})
            with urllib.request.urlopen(request, timeout=2) as response:
                row = json.load(response)
                if row["event"]["edge"] != edge:
                    raise ValueError("Marker response mismatch")
        worker.join(timeout=10)
        result.update(feature_events=session.feature_count, missing_sequence_events=session.continuity.missing,
                      overruns=session.overruns, error=session.error, marker_pair_written=True,
                      complete=session.finished and session.error is None)
        result["passed"] = result["complete"] and session.continuity.missing == 0 and session.overruns == 0
        if not result["passed"]:
            raise ValueError("USB session incomplete or continuity/overrun check failed")
    finally:
        server.shutdown(); server.server_close(); serving.join(timeout=2)
        (args.out/"http-smoke.json").write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
