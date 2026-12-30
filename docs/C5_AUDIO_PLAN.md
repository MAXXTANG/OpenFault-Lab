# Single-microphone STM32C5 target

The MVP uses one **NUCLEO-C5A3ZG** and one **ICS-43434**. The target computes spectral features and a local decision. The host is optional for deployment and useful for logging, training and validation. The P1S is a sound source. Printer status and a Mac microphone are development references only. The board must be useful without them.

## Hardware and interfaces

* Keep the [six independent jumpers](ACOUSTIC_MVP.md#wiring), 3.3 V supply and left-channel selection. Use the marked pinout, including distinct ground pins for SEL and GND. Position both modules outside the printer, away from exhaust air and moving parts. Keep the microphone port unobstructed and record its position. The [ICS-43434 data sheet, DS-000069 v1.2, p. 12](https://invensense.tdk.com/wp-content/uploads/2016/02/DS-000069-ICS-43434-v1.2.pdf#page=12) specifies 24-bit I²S with 64 clocks per stereo frame.
* [STM32C5A3ZG data sheet](https://www.st.com/resource/en/datasheet/stm32c5a3zg.pdf) lists a 144 MHz Cortex-M33 with FPU, 1 MB Flash and 256 KB SRAM. I2S3 uses PC10, PC11 and PA4. The current 1,024-sample, approximately 15,957 Hz stream yields a window roughly every 64.17 ms.
* Use CN1 (ST-LINK USB-C) to a host for the existing USART2 feature stream. For future wired telemetry the board also has a 10/100 Ethernet PHY and RJ45 on CN14. Its RMII pin list does not overlap these I2S3 pins. See [UM3616 Rev 2 §§7.11–7.12, Table 9](https://www.st.com/resource/en/user_manual/um3616-stm32c5-nucleo144-board-mb2310-stmicroelectronics.pdf#page=26). There is no built-in Wi-Fi or BLE radio. Ethernet application firmware and any host forwarding have yet to be implemented. Keep local analysis independent of connectivity.
* The [P1S specifications](https://cdn1.bambulab.com/documentation/quick-start-59b0cefdc0fc4/P1S/English%20version-Quick%20Start%20Guide%20for%20P1S.pdf#page=14) list 5 V, 1.5 A USB output. Treat this as a candidate power source only. The rating does not establish that it can enumerate the ST-LINK or relay application data. USB power from the printer has not been tested. For a standalone bench test, review [UM3616 power selection, Table 6 and Figures 9–12](https://www.st.com/resource/en/user_manual/um3616-stm32c5-nucleo144-board-mb2310-stmicroelectronics.pdf#page=16). CN1/STLK is enumeration-dependent. For the separate USB1 power option the manual specifies CN13 with JP1 at 7–8. Verify board markings, cable and actual load on the bench first. Change wiring only when unpowered. Keep the existing host cable arrangement during an active print.

## Automatic startup and model LEDs

### ae_v2 calibration

The `--ae-v2` build adds a bounded adjustment to the same frozen network. The first 24 windows settle, 420 windows supply band medians and sample standard deviations, and 16 guard windows finish the calculations. The first 12 guard windows handle one band each. Each of the final four scores 105 stored feature vectors. This self-check runs only during calibration and leaves the live alarm counters untouched.

1. Shift each model mean by the difference between the local and training medians. Use the local sample standard deviation as the scale only within the interval from the training scale to 1.5 times that scale. This limits the loss of narrow-band sensitivity observed in unrestricted scaling.
2. If **all four** highest bands exceed twice their respective training scales in local scatter, enable common-mode compensation for those four inputs. At inference, take the median of the four deviations from their own calibrated medians. Clip that signed shift to ±12 dB and subtract 80% of it from these inputs, rounded to centi-dB. This caps the correction at ±9.6 dB. Apply it only to model inputs. Preserve the original feature records and unadjusted diagnostic score.
3. Reject a reference if more than 21 of its 420 vectors have adjusted MSE ≥ 3.0. Keep the existing signal, clipping and outlier checks. The maximum retained level spread is 3 dB, or 5 dB when the retained mean is below −65 dBFS. This low-level allowance supports ambient operation. The separate host screen for labeled printer data stays at 3 dB. No sound level alone proves the printer is idle.
4. After rejection, alternate LD2 and LD3 for 32 windows, then start a fresh attempt. Allow two automatic retries per boot or B1 request. A third failure stays visible. Never restart automatically once a reference is accepted. A real shift from idle to printing can therefore light LD2 for an extended time. The device does not read printer state.

These values are pilot decisions informed by the earlier measurements. See [the physical test and limits](VALIDATION.md#ae_v2-board-trial). With a trusted export containing training medians, build a separate image without modifying the earlier build directory.

```sh
.venv/bin/python tools/build_stm32.py --ram --microphone --build build/m4-ae-v2-ram \
  --audio-model "$BAND_DIR/weights.h" --shadow-report --shadow-fast --band-fit --model-led --ae-v2
```

### ae_v1 and shared behavior

The `--model-led` pilot starts on boot. B1 discards the current reference and starts again. There is no button or host prerequisite for the first fit. A microphone alone cannot establish whether the machine is running normally. Start in the intended operating phase and keep the microphone fixed. If the printer is idle at startup, the learned reference describes the idle sound.

| Stage | Input and decision | Indication |
| --- | --- | --- |
| Startup | The driver discards 7,978 samples. Ignore the next 24 windows for fitting. | Blue LD3 |
| Fit | Store 420 vectors of 12 band levels. Over the next 16 windows compute each median and shift the corresponding model mean relative to its training median. | Blue LD3 |
| Quality | Check the same 436 level windows with the robust baseline filter. Require a usable band reference throughout. Reject clipping or missing signal during the band fit. | Alternate LD2 and LD3 on failure |
| Monitor | With the adjusted means frozen, compute mean squared reconstruction error (MSE) for each new window. Three consecutive scores ≥ 3.0 enter alert. Eight consecutive scores ≤ 1.5 restore normal. | LD1 green or LD2 red |

At 15,957 Hz the first fit takes approximately 30.02 seconds from microphone start. The first decision uses the next 1,024 samples. B1 skips the driver warmup. An invalid monitoring window counts toward the alert and breaks a recovery streak. A rejected baseline remains visible until a new calibration. There is no automatic adaptation during monitoring. The weights are fixed and the reference lives in RAM. The thresholds are pilot choices from exploratory replay, pending independent jobs and labeled variations.

Build with the training export from [the band reference step](#optional-b1-band-calibration). The following commands only build files and check a saved journal. Omit `--ram` in a separate build directory for a Flash-linked image.

```sh
.venv/bin/python tools/build_stm32.py --ram --microphone --build build/m3-auto-ram \
  --audio-model "$BAND_DIR/weights.h" --shadow-report --shadow-fast --band-fit --model-led
.venv/bin/python tools/audit_shadow.py --input "$SESSION/events.jsonl" \
  --session "$SESSION/session.json" --model "$BAND_DIR/model.json" \
  --band-reference "$BAND_DIR/metrics.json" --min-seconds 600 --check-link
```

Check for the boot declaration corresponding to the selected policy (`ae_v1` or `ae_v2`) and the `band_fit.decision` replay results. Replay checks firmware decisions against the transmitted features. It cannot inspect the physical lamps. See the [ae_v1](VALIDATION.md#automatic-startup-candidate) and [ae_v2](VALIDATION.md#ae_v2-board-trial) results.

Inspect `band_fit.reference_checks` separately. For each accepted auto-fit with a complete prefix the host replays only the 420 centering vectors through the adjusted model and the same 3-in/8-out rule. `review` means the fitted detector would have alerted on its own reference. Compare `local_std_db` and `training_scale_db` to locate bands with different spread. This diagnostic excludes settling and guard windows. It neither alters the device nor counts as independent evaluation. A journal can faithfully report an unsuitable baseline.

## Small-model experiment

A 12 → 6 → 12 dense autoencoder reconstructs each normalized band vector. The encoder uses ReLU, the decoder is linear. There are 144 weight multiplications, 18 biases and 24 normalization values. The 186 float32 constants occupy 744 bytes. The inference code uses no heap. A larger reconstruction error signals a poorer match to the reference. The shadow builds below keep the level detector in control of the LEDs. Only the explicit `--model-led` build above uses adjusted MSE for alert decisions.

The trainer consumes a single contiguous, unclipped, reviewed ICS feature journal. It ignores board predictions as labels. The training prefix determines the mean and standard deviation of each band (1 dB floor), with a chronological guard interval before the later comparison. The host C implementation rounds inputs to the same centi-dB resolution before normalization. The originating energy bands and gain must remain consistent. Never mix far-field Mac observations and board features in a single fit. A model exported from a single print is a feasibility artifact only.

```sh
.venv/bin/python tools/train_tiny_audio.py --input "$JOURNAL" --train-windows 500 \
  --guard-windows 16 --out "$NEW_MODEL_DIR"
.venv/bin/python tools/check_tiny_audio.py --input "$JOURNAL" --model-dir "$NEW_MODEL_DIR"
.venv/bin/python tools/build_stm32.py --microphone --build build/ics-tiny-base
.venv/bin/python tools/build_stm32.py --microphone --build build/ics-tiny-shadow \
  --audio-model "$NEW_MODEL_DIR/weights.h"
```

Use a new local path under ignored `outputs/` for each fit. The weights header is compiled as C source. Use only a trusted, locally generated header. The default build disables this option, including when reusing a build directory. The shadow build exposes `of_shadow_mse`, `of_shadow_valid` and `of_shadow_skipped` for later bench inspection. A negative score denotes invalid input. USB model diagnostics are off by default. These commands only build files.

## Proposed ten-minute bench check

The [first RAM trial](VALIDATION.md#first-on-board-model-trial) demonstrated sampled on-board inference but failed continuous capture. The following procedure still applies. Keep the same trusted model for comparisons. Identify the board and the VCP again after any USB change. A port name alone cannot identify a device.

Build a separate diagnostic image with the same trusted weights. Only this option adds the [shadow control record](TELEMETRY.md#optional-shadow-control-record). The dashboard shows its sampled score and timing apart from the ordinary detector. Neither the weights nor the scores change the LED commands.

```sh
.venv/bin/python tools/build_stm32.py --microphone --build build/ics-tiny-report \
  --audio-model "$NEW_MODEL_DIR/weights.h" --shadow-report
```

For an authorized hardware trial, use one fixed microphone position and a stable data cable to the Mac. Record the exact installed ELF and matching model file. Start [normal feature capture](P1S_QUICKSTART.md#optional-feature-journal-on-the-mac) for 620 seconds to allow for attachment and end boundaries. Let the board run uninterrupted, observe LEDs separately and save the complete journal even if a check fails. Run the following offline on one uninterrupted session.

```sh
.venv/bin/python tools/audit_shadow.py --input "$SESSION/events.jsonl" \
  --session "$SESSION/session.json" --model "$NEW_MODEL_DIR/model.json" --min-seconds 600 --check-link
.venv/bin/python tools/check_tiny_audio.py --input "$SESSION/events.jsonl" --model-dir "$NEW_MODEL_DIR"
```

For `events.jsonl`, the CLI also checks an adjacent `session.json` when present. Passing it explicitly ensures a missing summary fails the check. A board trial needs `session_checked: true`, a finished serial capture and matching counts. Preserve each interrupted directory separately. The first interval with a new late count bounds the measurement to a group of 64 windows. A prior cumulative peak still requests timing review even if that count is unchanged. The C/Python replay checks every eligible host vector. Only periodic reports provide actual device scores.

To isolate transmission cost, compare the current sort at 115200 first and the same sources at 230400 later. The second build adds `--shadow-fast` to `--shadow-report`. Both build commands are offline. Add `--ram` for an SRAM link. For the fast image only, use `--baud 230400` with the same receiver. Check the boot declaration when available. Keep the normal firmware and receiver at 115200. A speed change cannot repair a USB disconnect.

Exit 0 means that the journal passed the continuity, timing and sampled-score checks. Exit 1 requests review. Exit 2 indicates invalid input. Require continuous v2 features and periodic health and model reports. Inspect all reboots, gaps, overruns, clipping, unscored windows, timing peaks, late counts and score mismatches. Separate pre-attachment counts from new delays. A single slow calibration window can trigger review without losing an audio window. If this happens, use the health counters and adjacent feature timestamps to locate it. Repeat under the same conditions with diagnostic output disabled before attributing the cost to inference.

A clean diagnostic run establishes readiness for longer recordings. Evaluate the B1 fit separately using its observed summary and the printer baseline screen. For an initial pilot, use three separate print jobs with fixed placement for training, threshold selection and an untouched test. Keep whole jobs together and tag motion changes independently. With only one held-out job, report duration, unsupported intervals and alerts per verified normal hour. More jobs and confirmed events are needed for fault sensitivity.

### Separating USB delivery from processing time

`--check-link` adds a separate `link.check` verdict for a diagnostic journal. It requires a complete serial session and validated host timestamps. The default minimum is 600 seconds on both the device and the host. The pilot flags any backward host clock, a host gap of at least one second, a difference of at least one second between elapsed clocks or a cadence difference above the larger of one second and 1% of device duration. These are engineering limits for this test. Buffered delivery below those limits can go undetected. Preserve independent traces after each disconnect.

An inherited peak still triggers `timing_review` in the overall audit. Check `additional_late` separately. The period between the first and last sampled reports excludes the attachment boundaries. A delivery pass establishes neither real-time processing margin nor recognition performance. Do not infer behavior during unrecorded intervals from uptime alone.

### Optional B1 band calibration

This candidate compares the frozen model with a second copy that adjusts its 12 input means. Build in a fresh local directory. The following commands train on the selected prefix and produce files only.

```sh
.venv/bin/python tools/train_tiny_audio.py --input "$JOURNAL" --train-windows 500 \
  --guard-windows 16 --band-reference --out "$BAND_DIR"
.venv/bin/python tools/build_stm32.py --ram --microphone --build build/ics-band-ram \
  --audio-model "$BAND_DIR/weights.h" --shadow-report --shadow-fast --band-fit
```

The band experiment is idle at boot. On a separately authorized trial, record the 230400-baud feature stream before releasing B1. Only request calibration during independently observed, stable normal printing. Confirm the machine is in that state throughout the fit. A quiet, stopped machine or a pre-existing anomaly can contaminate both references. B1 clears the previous fit. The existing RMS calibration takes about 32 seconds. If accepted, 468 subsequent normal windows supply per-band medians. A 16-window guard distributes the median calculations across windows. Expect the adjusted score after about 63 seconds plus up to one reporting interval. A failure, clipped window, insufficient signal or non-normal detector state during the second fit blocks adjustment until another B1 attempt. Once ready, the means stay frozen through changes in sound. Boot and B1 discard them.

For each band, the adjusted mean equals the original model mean plus the observed median minus the training median. The model weights, scales and alarm logic are unchanged. The second score never commands the LEDs or printer. To compare both scores with independent host replay, include the B1 event, its calibration summary and the complete fit prefix:

```sh
.venv/bin/python tools/audit_shadow.py --input "$SESSION/events.jsonl" \
  --session "$SESSION/session.json" --model "$BAND_DIR/model.json" \
  --band-reference "$BAND_DIR/metrics.json" --min-seconds 600 --check-link
```

Inspect `band_fit.compared`, rejections and phase or score mismatches. A mid-session attachment without the fit history cannot verify adjusted scores. Compare the frozen and adjusted models on other jobs before choosing an alarm policy.

## Before enabling model-driven decisions

1. Resolve USB reliability. Confirm the normal stream and measure time spent in FFT, inference, formatting and blocking UART separately. Include calibration and health-message peaks. Check stack margin and record missed windows, overruns and reboots during extended operation.
2. Capture independent, comparable runs with the same sensor, position and gain. Keep complete print jobs separate for training, threshold selection and final evaluation. Track stage and label provenance using the [context workflow](PRINT_CONTEXT.md).
3. Compare the fixed dB detector, band-distance reference and small model on the same held-out jobs. Report time in unknown state, event rate during verified normal operation and detection latency on independently labeled events. Avoid a fault recall claim without relevant examples.
4. Keep the experimental path observational until a separate on-device validation decision. Never use it as a printer safety interlock.
