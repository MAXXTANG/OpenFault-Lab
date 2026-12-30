# Feature telemetry and session logging

Normal STM32 firmware deployed December 2 emits UTF-8 JSONL **v2**; the preserved December 1 image and legacy synthetic/XIAO streams use **v1**. Both are strictly accepted by host tools. Normal builds have no raw output. Experimental raw framing is a separate explicit mode described in [RAW_CAPTURE.md](RAW_CAPTURE.md). Unknown fields such as PCM arrays are rejected before storage in normal mode.

**115200-baud constraint: do not add feature fields.** The observed steady-path budget is 38 ms, with approximately 33 ms of UART serialization (615 compact feature lines, 370–381 bytes, 115200 8N1). The 66 ms lifetime maximum first appears at calibration finalization, which performs the robust fit and transmits one additional summary; it is not the steady per-window duration. Health's maximum is cumulative and remains at the historical peak. See [VALIDATION.md](VALIDATION.md) for the measurement limits. Any telemetry expansion needs a separate bandwidth decision and acceptance; no feature schema was expanded for the current host work.

## v2 feature contract

All fields are required, with no extras. `v` is exactly integer 2 (booleans are rejected). `source`, `seq`, `uptime_ms`, `state`, `dominant_hz`, `score_milli` and `clipped` retain their v1 types. `score_milli` now describes the bidirectional **dB-domain** detector. `clipped` counts signed 24-bit extremes, not PCM16 saturation. Dominant frequency must not exceed integer Nyquist.

| Field | Meaning / strict range |
| --- | --- |
| `rms_dbfs_centi` | DC-removed 24-bit RMS, `20 log10(RMS/8388608)` ×100 rounded; -16000..0, silence floor -160 dBFS |
| `rms_ppb` | Unamplified normalized RMS ×1e9 truncated; 0..1e9, supports a linear-reference comparison |
| `bands_dbfs_centi` | Exactly 12 integer integrated log-band powers in dB×100, -16000..0; see band definition in ACOUSTIC_MVP |
| `sample_rate_hz` | 15000..17000; current clock-derived integer 15957, not instrument measured |
| `overruns` | Cumulative uint32 I2S/queue overrun count; any nonzero count makes recording invalid |
| `cal_seen` / `cal_target` | Collected/target windows, 0..512 / 4..512; current target 468 |
| `cal_accepted` / `cal_rejected` | Final retained count / total rejected clipped+outlier count; before robust fit accepted remains 0 |
| `settling` | Boolean settling-period indicator; the final settling window has remaining count 0 but state remains calibrating |

Calibrating state includes both settling and collection; no decision is emitted until the baseline is ready. V2 boot fields declare exact source/configuration: `v`, target, mode, sample rate, window, `raw_audio_storage=false`, raw capture flag, bits, baud, reset bitmask, spike flag, std-floor/entry/recovery thresholds and consecutive-window counts. Normal recorders reject a boot with raw capture enabled. A missing boot leaves configuration/reset cause unknown.

`type=calibration_summary`, `v=2` reports `seen`, `accepted`, `rejected_clipped`, `rejected_outlier`, `clipped_samples`, `mean_dbfs_centi`, `std_db_centi` and Boolean `valid`. Counts must reconcile. The extended summary adds the paired fields `reason` and `min_signal_dbfs_centi`. Supported reasons are `none`, `no_signal`, `excess_rejection` and the December 16 candidate's `unstable_baseline`. Update the host parser before using the new reason. Feature and boot field sets are unchanged. The host still accepts original v2 summaries. Failure preserves feature transport for B1 retry. Boot or B1 clears the last verdict until a new summary arrives.

In [printer sessions](P1S_QUICKSTART.md), `baseline_valid` records the firmware verdict. The host requires a valid summary with `std_db_centi <= 300` for `printer_baseline_usable` and a healthy capture. Earlier firmware can accept a broader fit. Label review checks the baseline at each included scene and rejects a reset or a new calibration within the scene. These are host-side fields and checks only.

Saved rows wrap MCU events with finite nonnegative `host_elapsed_ms` and optionally ISO `host_time_utc`; tools also accept bare firmware JSONL. Operator `type=marker` records are host journal events, accepted only by session replay, never as incoming MCU ground truth. Start/end scene pairing and monotonic marker IDs are checked. Markers and predictions stay distinct.

The old linear detector remains in `openfault.c` with native regressions; `rms_ppb` permits host reapplication of its formula. Emulating old gain-8 PCM16 saturation from RMS alone is impossible; any host gain-8 estimate must state that limitation. Old `rms_milli` is truncated and cannot recover the original precision or raw audio.

`tools/offline.py linear --input SESSION/events.jsonl --out NEW_COMPARISON.json` reapplies the retained 32-window/0.005/6/3 linear rule to stored RMS and reports both scores/states. V2 uses unamplified 24-bit RMS while v1 uses quantized gain-8 RMS; this is explicitly a rule comparison with different preprocessing, not an exact reconstruction of old gain/saturation.

## Offline replay now

```sh
./build/host/synthetic_demo > build/synthetic-events.jsonl
python3 tools/record_events.py \
  --input build/synthetic-events.jsonl --source synthetic \
  --session-id replay_01 --device-id simulated_fan \
  --out outputs/replay_01
```

Use `--input -` for stdin. The destination must be new. The recorder writes validated events to `events.jsonl`, wrapped with a host-arrival elapsed time. `session.json` records provenance, completion status, counts, missing sequence events, wraps, boots and calibration resets. Invalid lines are not stored; a failed capture preserves the valid prefix and marks the session incomplete. It does not infer ground-truth labels or report accuracy from firmware predictions alone.

## Explicit serial capture later

After hardware is flashed and its USB port is verified:

```sh
python3 tools/record_events.py \
  --port 'YOUR_CONFIRMED_USB_PORT' --seconds 60 --source microphone \
  --session-id fan_normal_01 --device-id bench_fan_01 \
  --out outputs/fan_normal_01
```

The serial adapter supports macOS/Linux at 115200 8N1 and restores terminal settings on exit. It opens only the explicit port and sends no writes, upload commands or explicit DTR controls. Opening a port may still affect hardware through the OS driver; actual USB-device behavior has not been tested. The adapter was tested against a software pseudo-terminal only. It never discovers devices automatically or records raw audio.

The time limit ends the capture. If it ends inside a JSON line, that session is marked incomplete rather than silently dropping the fragment. Ctrl-C also preserves a partial session with an interrupted status. The next capture must use a new session folder.

## v1 feature fields

| Field | Meaning |
| --- | --- |
| `v` | Exactly integer 1 |
| `source` | `synthetic` or `microphone`; must match the explicit logger argument |
| `seq` | Unsigned 32-bit event sequence |
| `uptime_ms` | Unsigned 32-bit device uptime, not wall-clock time |
| `state` | `calibrating`, `normal`, or `anomaly` |
| `rms_milli` | Normalized AC RMS × 1000, truncated to integer; not dB SPL |
| `dominant_hz` | Integer dominant frequency, 0–8000 Hz |
| `score_milli` | RMS baseline deviation score × 1000, truncated to integer |
| `clipped` | Samples equal to PCM16 min/max, 0–1024 |

The logger validates bounds, integer types, version, expected source and exact feature field names. Rounded v1 telemetry is not a lossless replacement for full-precision offline features.

## Control events and continuity

`type=boot` identifies the target and mode. XIAO also supplies sample rate/window size and `raw_audio_storage=false`; STM32 supplies `sensors_connected=false` in its synthetic mode. `type=calibration_reset` marks a new baseline without resetting sequence numbers. `type=error` supplies a short device error code and makes the capture incomplete.

Within a boot epoch, the logger accepts modulo-2^32 sequence/uptime wrap, counts forward sequence gaps, and rejects duplicate/backward sequences or an unexplained clock reversal. A validated boot begins a new epoch. Gaps remain visible in the summary even if the capture otherwise reaches its endpoint; a complete capture is not a guarantee of lossless sampling. Firmware DMA overruns can occur without sequence gaps and still require on-device instrumentation.

Host arrival timing includes USB buffering and computer scheduling. It cannot measure sample rate, inference latency or DMA continuity. The logger does not merge epochs into a waveform evaluation session.
