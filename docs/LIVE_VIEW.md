# Local USB and replay view

The dashboard uses Python's standard-library HTTP server on `127.0.0.1` with bundled HTML/CSS/JavaScript. It needs no Internet or CDN at runtime. Original code is MIT. pySerial 3.5 is the only serial dependency.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python tools/live.py --input outputs/mic_fan_baseline_01/events.jsonl \
  --source microphone --speed 10 --out outputs/replay_view_01
```

Open `http://127.0.0.1:8765`. A clean venv can run replay without installing serial dependencies. Use a new output directory every time. `--speed` controls timing; wrapped saved logs retain their original host time, and bare JSONL uses nominal 64 ms pacing. v1 and v2 are strictly validated. Unknown fields/raw data in the normal path are rejected. Raw sessions' JSON journals can also be replayed without opening or playing WAV files. Existing labels are replayed and cannot be edited into new ground truth.

For the [P1S pilot](P1S_QUICKSTART.md) use [session.p1s.example.json](../dataset/session.p1s.example.json) with measured placement, print job, phase and firmware provenance. It requires v2 microphone features. The dashboard flags a missing summary or a reported standard deviation over 3.00 dB, including on older firmware. A failed fit leaves the stream running for B1 retry.

### Expected board LEDs

For normal v2 microphone features, the dashboard infers the expected LED command from the same detector state used by [the firmware](../firmware/stm32c5/main.c) and [board driver](../firmware/stm32c5/board.c). No GPIO read, camera, debugger or additional hardware is required. The display cannot confirm that a physical lamp is lit.

| Display | Meaning |
| --- | --- |
| LD1 green | The board reports normal. Check the separate host baseline assessment before accepting the measurement. |
| LD2 red | The board reports an acoustic deviation. This alone cannot establish a printer fault. |
| LD3 blue | The detector is settling or collecting reference windows. |
| LD2 and LD3, labeled alternating | The board sent a failed calibration summary. The display identifies the pattern without attempting to synchronize its phase. |
| No highlighted lamp | Read the adjacent reason. A boot or B1 reset clears the previous prediction. A full calibration count still marked calibrating needs its summary to disambiguate the result. |

Live estimates expire after two seconds without a validated feature, even if health messages continue. The next dashboard poll clears the display. A stopped live capture, error or unreachable server also clears the current values. Trend plots show historical readings. Replays retain the last estimate with a **Replay** label. Synthetic, legacy and identified raw sessions have no LED estimate.

For a print trial, record the Bambu Studio layer, progress and observed motion at the boundaries of each capture. A later reading cannot establish the phase of an earlier recording. Printer status and acoustic telemetry have separate connections.

For the earlier guarded fan setup, fill [session.example.json](../dataset/session.example.json) with actual fixture values and set `raw_capture=false` and the actual schema version.

```sh
.venv/bin/python tools/live.py --port /dev/cu.EXPLICIT_PORT --source microphone \
  --metadata outputs/prep/normal.json --seconds 1800 --out outputs/normal_01
```

No upload, serial command or reset is performed. Only the explicit port is opened. The OS may affect serial control lines when opening; see [RAW_CAPTURE.md](RAW_CAPTURE.md). The current normal image uses 115200 8N1. High-baud raw capture is a separate explicit `--raw --consent-controlled-audio` path, with a matching experimental image and metadata.

The view shows AC dBFS trend, deviation score and entry/recovery thresholds, calibration progress, current state, 12 band bars, clipping, overruns, missing feature sequences and reset flags. A missing boot means actual v2 configuration/reset cause is unknown; initial 6/3 score guide lines are labeled as defaults. v1 has no bands/reset flags, and its dB trace is only an approximation derived from truncated, gain-8 PCM16 RMS; do not compare its absolute dBFS with v2 as if they shared gain.

Enter an anonymous scene slug, press **S** (or Start) and **E** (or End) when focus is outside a text input. Only one scene can be active; ends must match starts and IDs increase. Markers include scene, edge, UTC wall time and monotonic host elapsed time in the same `events.jsonl`. Anomaly predictions never create labels. The summary reports open/unclosed labels separately. `complete` describes reaching the capture endpoint; `capture_healthy` additionally requires zero gaps and overruns. A completed capture with gaps is not accepted as continuous, and the view marks/breaks its plots at gaps. During raw capture the recorder's single journal writer drains the marker queue on the next frame; the original key-request timestamp is preserved. Stop cleanly with Ctrl-C to finalize the session.

`ReplaySource.rows()` and `SerialSource.rows()` feed the same `LiveSession.consume()` interface. A future Ethernet source can implement this interface without changing the view. Raw capture also forwards validated JSON to this model while keeping audio solely in its explicit recorder. The HTTP marker API uses a per-process token, is loopback only, and cannot send bytes to the MCU.

Automated tests cover schema parsing, baseline/sequence handling, marker pairing/writing/replay, raw corruption refusal and WAV consistency. Browser visual QA is distinct from these checks; see [VALIDATION.md](VALIDATION.md) for whether it actually ran.
