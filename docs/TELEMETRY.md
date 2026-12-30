# Feature telemetry and session logging

Normal STM32 firmware deployed December 2 emits UTF-8 JSONL **v2**; the preserved December 1 image and legacy synthetic/XIAO streams use **v1**. Both are strictly accepted by host tools. Normal builds have no raw output. Experimental raw framing is a separate explicit mode described in [RAW_CAPTURE.md](RAW_CAPTURE.md). Unknown fields such as PCM arrays are rejected before storage in normal mode.

**115200-baud constraint: do not add feature fields.** The observed steady-path budget is 38 ms, with approximately 33 ms of UART serialization (615 compact feature lines, 370–381 bytes, 115200 8N1). The 66 ms lifetime maximum first appears at calibration finalization, which performs the robust fit and transmits one additional summary; it is not the steady per-window duration. Health's maximum is cumulative and remains at the historical peak. See [VALIDATION.md](VALIDATION.md) for the measurement limits. Any telemetry expansion needs a separate bandwidth decision and acceptance; no feature schema was expanded for the current host work.

## v2 feature contract

All fields are required, with no extras. `v` is exactly integer 2 (booleans are rejected). `source`, `seq`, `uptime_ms`, `state`, `dominant_hz`, `score_milli` and `clipped` retain their v1 types. The default build uses a bidirectional dB-domain score. The optional `ae_v1` build uses adjusted MSE. `clipped` counts signed 24-bit extremes, not PCM16 saturation. Dominant frequency must not exceed integer Nyquist.

| Field | Meaning / strict range |
| --- | --- |
| `rms_dbfs_centi` | DC-removed 24-bit RMS, `20 log10(RMS/8388608)` ×100 rounded; -16000..0, silence floor -160 dBFS |
| `rms_ppb` | Unamplified normalized RMS ×1e9 truncated; 0..1e9, supports a linear-reference comparison |
| `bands_dbfs_centi` | Exactly 12 integer integrated log-band powers in dB×100, -16000..0; see band definition in ACOUSTIC_MVP |
| `sample_rate_hz` | 15000..17000; current clock-derived integer 15957, not instrument measured |
| `overruns` | Cumulative uint32 I2S/queue overrun count; any nonzero count makes recording invalid |
| `cal_seen` / `cal_target` | Collected/target windows, 0..512 / 4..512. Standard v2 uses 468. Both automatic policies use 436. |
| `cal_accepted` / `cal_rejected` | Final retained count / total rejected clipped+outlier count; before robust fit accepted remains 0 |
| `settling` | Boolean settling-period indicator; the final settling window has remaining count 0 but state remains calibrating |

Calibrating state includes both settling and collection; no decision is emitted until the baseline is ready. V2 boot fields declare exact source/configuration: `v`, target, mode, sample rate, window, `raw_audio_storage=false`, raw capture flag, bits, baud, reset bitmask, spike flag, std-floor/entry/recovery thresholds and consecutive-window counts. Normal recorders reject a boot with raw capture enabled. A missing boot leaves configuration/reset cause unknown.

`type=calibration_summary`, `v=2` reports `seen`, `accepted`, `rejected_clipped`, `rejected_outlier`, `clipped_samples`, `mean_dbfs_centi`, `std_db_centi` and Boolean `valid`. Counts must reconcile. The extended summary adds the paired fields `reason` and `min_signal_dbfs_centi`. Supported reasons are `none`, `no_signal`, `excess_rejection` `unstable_baseline` and `invalid_band_reference`. Update the host parser before using the new build. The host still accepts original v2 summaries. Failure preserves feature transport for B1 retry. Boot or B1 clears the last verdict until a new summary arrives.

In [printer sessions](P1S_QUICKSTART.md), `baseline_valid` records the firmware verdict. The host requires a valid summary with `std_db_centi <= 300` for `printer_baseline_usable` and a healthy capture. Earlier firmware can accept a broader fit. Label review checks the baseline at each included scene and rejects a reset or a new calibration within the scene. These are host-side fields and checks only.

Saved rows wrap MCU events with finite nonnegative `host_elapsed_ms` and optionally ISO `host_time_utc`; tools also accept bare firmware JSONL. Operator `type=marker` records are host journal events, accepted only by session replay, never as incoming MCU ground truth. Start/end scene pairing and monotonic marker IDs are checked. Markers and predictions stay distinct.

The old linear detector remains in `openfault.c` with native regressions; `rms_ppb` permits host reapplication of its formula. Emulating old gain-8 PCM16 saturation from RMS alone is impossible; any host gain-8 estimate must state that limitation. Old `rms_milli` is truncated and cannot recover the original precision or raw audio.

`tools/offline.py linear --input SESSION/events.jsonl --out NEW_COMPARISON.json` reapplies the retained 32-window/0.005/6/3 linear rule to stored RMS and reports both scores/states. V2 uses unamplified 24-bit RMS while v1 uses quantized gain-8 RMS; this is explicitly a rule comparison with different preprocessing, not an exact reconstruction of old gain/saturation.

## Model-driven decisions

The [ae_v3 phase policy](AE_V3.md) declares `decision=ae_v3` at 230400 baud. It preserves the ae_v2 boot fit and summaries. Each microphone feature adds exactly three fields. `phase` is one of `startup`, `idle`, `transition`, `uncertain`, `learning`, `checking`, `running`, `cooldown` or `signal_loss`. The B revision reports `cooldown` as `state=calibrating` with a zero primary score while checking for idle. Count this as unconfirmed time. Older hosts with strict phase validation need the updated parser. The diagnostic `base_state` and `base_milli` trace the original boot detector. Boot entry and exit parameters and the periodic shadow fit refer to that detector. The primary `state` drives the lamps. The primary `score_milli` is the current phase score, zero while waiting or when idle has no fitted boot reference. Signal loss uses the 3000 sentinel. A terminal boot-fit failure still overrides the blue calibration command with alternating red and blue.

The ordinary shadow audit returns `phase_replay_required` for this policy. It independently reconstructs the boot reference only. Use the separate native phase replay with `--verify` to check the active decisions. Neither check establishes optical lamp behavior.

The [ae_v2 build](C5_AUDIO_PLAN.md#ae_v2-calibration) adds a second boot decision value, `ae_v2`, and keeps the same per-window schema, speed and thresholds as ae_v1. Its calibration summary includes `fit_high` (0–420 centering vectors at or above the entry score, −1 if unavailable) and `hf_comp` (Boolean high-band compensation flag). More than 21 elevated vectors block acceptance. An otherwise usable reference that fails this check reports `model_reference_mismatch`. The host recomputes both fields from the 420 original band vectors and the training export. `calibration_reset` with `reason=auto_retry` identifies an automatic restart. A B1 restart has no reason field. Sequence numbers continue in both cases.

The original [automatic startup build](C5_AUDIO_PLAN.md#automatic-startup-and-model-leds) declares `"decision":"ae_v1"` at boot. Both automatic policies require a feature-only 15,957 Hz microphone session at 230400 baud. No extra fields appear in feature records. Capture from boot to verify the policy. The first 460 windows remain in calibration. A successful summary follows window 459, with the first decision at 460. After B1 the relative indices start over while sequence numbers continue.

For both policies, `score_milli` is the adjusted MSE multiplied by 1000 and truncated. Entry and recovery compare the original float. A clipped or unscorable monitoring window uses 3000 as an alert sentinel and −1 in the sampled model report. Calibration failure holds the feature state at `calibrating` and the summary indicates why. The level-filter counts describe the quality check only. The 420 band vectors precede the 16 guard windows. Adjusted scores are rounded in `fit_milli` and may differ from `score_milli` by one unit. The unadjusted `mse_milli` stays diagnostic.

## Optional shadow control record

The diagnostic build defaults to 115200 baud. The opt-in `--shadow-fast` variant uses 230400 for all feature and control lines, including boot. It requires `--shadow-report` and the microphone model. The host must match the selected rate. The variant reuses [HAL_UART_SetBaudRate in the pinned HAL2 driver](https://github.com/STMicroelectronics/stm32c5xx-drivers/blob/9cc83edc954b163ab86bf7e2f16a5356c2d38680/hal/stm32c5xx_hal_uart.c#L1459). Wire format and reporting cadence stay the same. The [first physical test at 230400](VALIDATION.md#automatic-startup-on-the-physical-c5) received validated features but lost USB connectivity twice.

Only the explicit `--microphone --audio-model … --shadow-report` bench build emits this record. Use the updated host before capture. The ordinary v2 feature and health records are unchanged. The model runs for every input window. At each window with sequence 32 modulo 64, the device reports on the preceding window, after releasing the current PCM slot and before scoring the current window. This offsets diagnostic output from the regular health message by 32 windows.

| Field | Meaning |
| --- | --- |
| `type`, `feature_seq` | `shadow` and the immediately preceding feature sequence, 31 modulo 64 |
| `mse_milli` | Last reconstruction MSE rounded to thousandths, or −1 when skipped |
| `valid`, `skipped`, `late` | Cumulative successful, unscored and over-budget windows since boot. Valid plus skipped equals feature sequence plus one modulo 2³² |
| `dsp_us`, `infer_us`, `format_us`, `tx_us` | Peak elapsed microseconds for analysis plus detector, model, normal feature formatting and blocking feature transmission respectively |
| `loop_us` | Peak elapsed microseconds from analysis start through any diagnostic, calibration and health transmissions. Excludes waiting for a microphone buffer and B1 handling before analysis |

The pinned STM32CubeC5 2.1.0 HAL and generated system handler provide the 1 ms tick. The report build reads the existing SysTick down-counter between matching HAL tick reads to interpolate microseconds. Intervals use unsigned differences and include interrupts. Timing peaks cover all completed windows through `feature_seq`. Each peak can come from a different window. A late window exceeds 1,024 samples divided by the reported sample rate. No extra timer or debug configuration is required.

**Bandwidth decision for a bench experiment.** The report occupies at most 229 bytes including LF with ten-digit numeric fields. At 115200 baud, 8N1, this adds up to 19.88 ms on a reporting iteration and under 0.49% of the link on average at 15,957 Hz. These are serialization estimates. A calibration message can still coincide with this work. Inspect the full-loop peak, changes in late counts, and actual I²S overruns separately before accepting the build. Keep the option off for ordinary captures.

The [journal audit](C5_AUDIO_PLAN.md#proposed-ten-minute-bench-check) pairs each report to the correct feature and recomputes its score using the specified model. It allows half a milli-unit for quantization plus 1e-5 absolute and relative rounding error. It ignores an unpaired leading control message and permits the file to end after a feature before its control record. The last partial group has no later peak report. A successful replay checks the recorded evidence only.

### Optional adjusted score

Only `--band-fit` on the explicit 230400 diagnostic build adds two fields together to the sampled shadow record. `fit_state` is one of `idle`, `collecting`, `guard`, `ready` and `rejected`. `fit_milli` is the adjusted reconstruction error in thousandths, or −1 when unavailable. The last guard window transitions to ready without scoring itself. Both scores refer to the same `feature_seq`. The inference peak on this variant includes the optional calibration and second inference work. No ordinary feature fields are added. See the [operator procedure and audit](C5_AUDIO_PLAN.md#optional-b1-band-calibration).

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
