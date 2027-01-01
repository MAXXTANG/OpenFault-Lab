# Validation status

## Late split review · January 1, 2027

[Findings, parameter sensitivity and limits](AE_V4_LATE_SPLIT.md).
Base c88141d, Python 3.12.8 and CMake 4.1.2, host only.
Ran the following with the existing Debug and ASan/UBSan configurations.

```sh
python3 tools/late_split_review.py --input outputs/m10_p1s_01 --manifest outputs/m5_run_01/final/suite.json --out outputs/m16/review
python3 tools/v4_regression.py --late-split --out outputs/m16/jan
cmp dataset/p1s-20270101/expected-v4.json outputs/m16/jan/summary.json
for t in host san; do
  cmake --build build/v4-$t -j3
  ctest --test-dir build/v4-$t -j3 --output-on-failure
done
```

Both suites passed 38/38. January summaries matched exactly, including
the interrupted job and synthetic controls. All 28 private legacy cases
passed. Two older segments retained 41 and 104 red windows respectively.
The offline flag is absent from the STM32 build. No board access.

## ae_v4 A · STM32 SRAM integration, January 1, 2027

[Build commands, image checks, replay and acceptance plan](AE_V4_STM32.md).
Base 56dedd2. Three ARM builds linked with GNU 14.3.1. USB-only and
USB + BLE A, plus D with BLE, passed static SRAM checks. Debug and
ASan/UBSan passed 37/37 each after fixing a host schema check.
Both January summaries matched byte for byte. No device access.

## ae_v4 A · offline only, January 1, 2027

[Policy, matched traces, controls and limitations](AE_V4_OFFLINE.md).
Base commit `a26538b`. Python 3.12.8 and CMake 4.1.2. Ran
`python3 tools/v4_regression.py --out outputs/m14/final` and
`python3 tools/p1s_regression.py --out outputs/m14/checks/cd`. The
paired January checks passed and C/D summaries matched their fixture.
Debug and ASan/UBSan CTest passed 37/37 each (build/v4-host and
build/v4-san, sanitizer flags `-fsanitize=address,undefined -fno-omit-frame-pointer`).
The native temporal unit test covers loss, clipping, timeouts, flat
attenuation, persistent spectral growth and contradictory evidence.

Using dataset/p1s-20270101 weights and profiles, `tools/phase_regression.py
--v4` with the local m5_run_01/final/suite.json passed 28 legacy cases.
`tools/phase_replay.py --v4` on the two December 31 fallback segments
gave 41 and 708 alert windows. The latter remained unresolved. This run
used no device, network telemetry or new recordings. No new weights.

## Revision D · offline regression and SRAM build, January 1, 2027

[Results, decisions, commands and remaining limitations](P1S_REVISION_D.md).
Ran `python3 tools/p1s_regression.py --out outputs/m13-retry/p1s`.
C verification from boot passed on both initial segments. Fresh-start
D on the resumed stream shortened the alert by 780 windows but retained
the alert. This is development data. No board access or new recording.

Native Debug and ASan/UBSan builds each passed 36/36 with CMake 4.1.2
and `ctest --test-dir build/d-host --output-on-failure` or `build/d-san`
(C flags `-fsanitize=address,undefined -fno-omit-frame-pointer`).
`tools/phase_regression.py --revision-d` with the archived headers and
local `outputs/m5_run_01/final/suite.json` passed 28 legacy cases.
The two separate December 31 fallback replays with `tools/phase_replay.py
--revision-d` gave 34 and 708 alert windows versus C's 34 and 942.
An earlier experiment permitting 3.5 dB on attempt one changed 34 to 37.
Restricting relaxation to retries restored the original coverage and count.

Arm GNU 14.3.Rel1 produced an SRAM image with the D boot tag, 35,464
bytes in the code region and 64,328 bytes in the data region. The linker
emitted newlib syscall stub warnings. No hardware acceptance is implied.
Local ELF SHA-256
`12baffa16a1f273e75df34a520ce8915ac5ff7ad0b9fabb9304ed8694dcb5ff6`.

## Revision C · completed P1S job with interrupted transport, January 1, 2027

**Operational coverage observed. End-of-job suppression and uninterrupted
acquisition failed.** Same placement as the interrupted print. One approved
35,040-byte SRAM load, same bench ELF. Both initial full Flash backups
matched the reference. Boot reported C at 15,957 Hz. Initial calibration
passed and idle began at uptime 30.087 s. At 11:03:04 UTC+8, during
preparation, the serial read failed and the debug connection was lost.
The attempted cleanup failed at halt. No second load. The original USB
segment has 3,911 windows. BLE reported 3,889 packets, six beyond USB,
no gaps or mismatches in the overlap. A short diagnostic read was kept
separately. Increasing sequence and uptime were consistent with the same
run. The following measurements use a separate segment from sequence
4,499, not a stitched capture.

- Studio first showed layer 1 at 11:09:21.399. The board entered running
  at 11:09:48, then reported 47,198 normal running windows. At 12:00:16.820
  BLE reported LD2. At 12:00:22 Studio showed 99%, layer 70/70, bed
  target zero and filament change. The first explicit 100% completion was
  observed at 12:01:00.585. These are observations, not exact printer
  transition times. No verified timelapse or physical part inspection.
- One alert lasted about 99.6 s (1,552 windows). Within five minutes
  on each side of first observed completion, 682 alert windows preceded
  it and 870 followed it. Idle returned about 55.8 s after completion,
  missing the 30 s target. Median level in five-second intervals fell
  from −51.5 dBFS at 11:59:45 to −65.2 dBFS at 12:00:20 while the
  median score rose from 0.78 to 4.15. A finishing transition is a
  plausible explanation. No specific fault was established.
- No return to alert in the rest of the observation period. Estimated
  USB times use the median host-clock offset from board uptime. Boundary
  counts may vary by one window. Running covered 47,880 / 48,296 windows
  between first observed layer 1 and first observed completion.
- Python 3.12.8 at checkout `24e0be4`. Private session commands included
  `python analyze.py final/offline*.jsonl`, `python separate.py final`
  (independent replay using tools/phase_replay.py without boot verification)
  and `cmp final/offline_3.0.jsonl final/offline_3.5.jsonl`. From 4,499
  through 63,106, all 58,608 USB windows were consecutive with no clips
  or overruns. The second BLE subscription delivered 58,329 packets,
  28 missing within the subscription, zero mismatches with paired USB.
  A strict full-session audit cannot pass across the disconnect.
- Independent 3.0 and 3.5 dB replays on this segment produced identical
  predictions including 1,527 alert windows. Both started running at
  10,261 versus 10,208 on device. Replays started from fresh state.
  Changing the learning limit alone did not address the finishing alert.
- After the observation interval, the original Flash vector and advancing
  tick were confirmed. Two initial 1 MiB backups and the final readback
  matched the reference. No Flash programming occurred.

## Revision C · interrupted P1S job, January 1, 2027

**Incomplete print, failed monitoring coverage.** The operator reported a
fallen part. Keep this session separate from normal prints and training.
All times below are UTC+8. The last observed printing status at 10:50:11
was 85%, layer 225/278. At 10:50:48 the job fields showed N/A, both
temperature targets were zero and the camera had stopped. No observation
establishes the fall onset. Never treat this as a completed print.

One SRAM run of the bench ELF from `9ddbad9` (35,040 bytes read back).
An initial live Flash read returned inconsistent zero-filled regions.
A segmented live check matched all 1 MiB. Two full halted reads matched
the reference before loading. USB boot confirmed ae_v3 C at 15,957 Hz.
No raw audio. Studio and camera observations were intermittent and
independent of inference. Heat-up, nozzle cleaning, bed rise and leveling
preceded the first observed printing at 10:32:17 (layer 5). Layer 1
was not witnessed. The operator also reported fan and AMS sounds.

Boot calibration passed on the first attempt. Normal idle began at
95.606 s. During printing there were 14 operating fits and zero running
windows. Diagnostic replay found 12 unstable fits (3.046–3.550 dB)
and two ambiguous holdouts after 156 windows each. Zero board alarms
cannot establish either fault sensitivity or a low false alarm rate.

Python 3.12.8, checkout `24e0be4`. Ran both commands in
[the validation plan](P1S_REVISION_C.md) with the fixed weights and
profiles. USB replay verified 34,634 contiguous windows, no clips or
overruns, peak processing 40 ms. One BLE subscription received 34,296
records, 104 missing within sequences 30–34,429, zero mismatches, module
confirmation delta +1. Wireless continuity failed. After over five
minutes of cooling, the receiver exited cleanly, disconnected health
was observed and the interrupted-job stop handler restored original
execution. Full Flash readback matched both backups. Vector and tick
were verified. No Flash writes.

Exploratory host replay varied only the two operating-candidate standard
deviation limits in model_led.c and phase.c. Boot and holdout were fixed.
3.25 dB still gave zero coverage. 3.5, 3.75 and 4.0 dB first entered
running at sequence 16,352 (10:36:30.854). The 3.5 dB variant alerted
10:50:40.092–10:53:16.863 (2,444 windows), then entered idle. Median
level fell from about −52 to −66 dBFS across the 5 s bins beginning
10:50:30 and 10:50:40. Shutdown is a confounder. This is a development
comparison, not a detected fall. Check 3.5 dB on a separate job before
considering a firmware change.

## Full-print preparation, January 1, 2027

The wireless dashboard now shows the model family only. The BLE payload
does not identify revision B or C. Check the USB boot tag before scoring.
Python 3.12.8 and CMake 4.1.2 native tests include a loopback HTTP check
that the dashboard does not assume either revision.

A private offline rehearsal used recorded feature inputs, a simulated
clock and a substitute BLE receiver. A normal stop kept USB through
disconnected health. A simulated radio fault failed wireless acceptance
while USB continued through the 310-second hold. An unrelated or stale
completion and 100% while printing did not start the hold. These checks
do not establish live reconnection or printer performance.

## Revision C single SRAM bench trial

**January 1, 2027, 01:56–02:07 UTC+8.** Used the [revision C candidate](#revision-c-offline-candidate)
from `9ddbad9`. The first ST-LINK backup read failed with USB I/O error
before reset or SRAM loading. The initial reconnect returned a short
response. A subsequent attach found 3.293 V and a halted core. The
original program was resumed and verified. At 500 kHz SWD a complete
read matched the reference. Both subsequent 1 MiB backups and the
post-test read matched byte for byte. One 35,040-byte SRAM load was
read back before execution. Afterward the original Flash vector and
advancing tick were verified. No Flash programming occurred.

- Boot reported ae_v3 revision C at 15,957 Hz. Initial calibration
  rejected 22 high-score windows out of 420 (limit 21). The first
  automatic short retry passed with seven. Normal idle began at
  sequence 1037, uptime 67.115 s. USB yielded 6,960 complete windows
  in 446.570 s plus four incomplete bytes at shutdown. No overruns
  or clipped samples. Peak reported processing was 41 ms.
- 4,597 idle, 952 startup, 787 transition and 624 uncertain windows.
  No running decisions or acoustic alerts. The physical printer state
  and LEDs were not independently observed. This does not validate
  delayed retry, print completion, fault sensitivity or long-run BLE.
- OpenFaultBLE delivered 6,820 consecutive notifications (58–6877)
  spanning 437.580 s in one subscription. No mismatches or duplicate,
  invalid or missing notifications within this span. The final radio
  report counted 6,821 module confirmations, one more than notifications.
  Its location and cause are unknown. No rejections or malformed frames.
- The launcher's legacy post-run audit rejected the C boot tag after
  restoration. The corrected offline command
  `tools/audit_ble.py --from-boot --revision-c --usb "$USB" --ble "$BLE"`
  passed on the same evidence. Independent
  `tools/phase_replay.py --verify --revision-c --journal "$USB" --weights "$WEIGHTS" --profiles "$PROFILES" --out "$OUT"`
  agreed on all 6,960 windows. Python 3.12.8 and CMake 4.1.2 native
  `ctest --test-dir "$BUILD" -j2 --output-on-failure` passed 35/35,
  including C boot tag matching and rejection of mismatched revisions.

## Revision C offline candidate

**December 31, 2026.** The two private USB segments below are development
data. Both revisions used matching journal, weight and profile hashes.
Each segment started with empty references. No printer state or timestamps
were supplied to the C detector. These results are offline replays,
not new board measurements or a held-out estimate of fault accuracy.

| Metric | B | C |
| --- | ---: | ---: |
| First segment, running windows out of 170,687 | 0 | 163,292 |
| Second segment, alert windows after the observed completion out of 4,675 | 4,675 | 323 |
| Second segment, idle windows in the same five minutes | 0 | 4,352 |

C entered running at 12:14:47 in the first segment and retained the
34-window alert of unknown origin at 13:13:42. On the second segment
all predictions before the first completed observation matched B.
The alert still started at 16:41:46.009. C returned to idle at
16:42:46.459, 20.758 seconds after the first completed observation.
The full alert lasted about 60.45 seconds. A real failure followed by
a quiet stop could produce a similar recovery.

Use the [existing ae_v3 workflow](AE_V3.md#experimental-revision-c) with
`--revision-c`. Run `tools/phase_replay.py` separately on each segment and
`tools/phase_regression.py` on the unchanged 28-case suite. All 13
attachments and 15 overlapping restart probes passed the existing checks,
including 98,628 and 54,408 running windows respectively. No alerts
occurred in that older suite. Do not pool overlapping exposures.

Python 3.12.8 and CMake 4.1.2. Native `cmake --build` and
`ctest --test-dir "$BUILD" --output-on-failure -j2` passed 35/35
in both the standard and `-fsanitize=address,undefined` builds.
The new C fixture also checks an interrupted quiet streak, frozen fit,
resumption, retry limits and no late retry on signal loss.

The `tools/build_stm32.py` SRAM build with `--revision-c --proteus-iv`
and Arm GCC 14.3.1 linked 35,040 bytes in the 64 KiB code region and
64,288 bytes in the 192 KiB RAM region. ELF SHA-256
`a78a076898519fe6bcd5a4c86772b6ee0c14a761644b5033c434ff40e4c6ca1a`.
Radio timeout behavior is unchanged. Hardware timing, sustained BLE and
recovery from real pauses remain unverified.

## P1S long-run attempt and fallback

**December 31, 2026, UTC+8.** The same placement was used for the mid-print attempt below. Bambu Studio showed 28%, layer 6/110 at the first paired observation. A single approved launch used the previous SRAM ELF (SHA-256 prefix `3ece09b5767e4a44`), dual backups and post-run verification. The test did not write Flash. No raw audio, printer commands or on-device training were involved.

**Radio acceptance failed.** From 12:05:08 to 12:06:14, USB logged 1,024 consecutive feature windows and no overruns. The signed receiver delivered 799 matching notifications spanning sequences 50–960. All 112 gaps within that range agreed with changes in the firmware skip counter. The last health sample reported flags 31, 19,975 UART TX bytes, 798 positive module confirmations and no rejected or malformed messages. This is consistent with a pending request timing out. The cause of the absent confirmation is unknown. The supervisor ended the test on the radio fault. A module confirmation has no sequence number, so reopening the send gate after an arbitrary delay would risk misattribution. The two 1 MiB backups and final readback were identical. The original vector and advancing tick were verified.

`tools/audit_ble.py` reported zero mismatches and a failed continuity check. With the same model and profiles, `tools/phase_replay.py --verify` agreed on all 1,024 windows. The detector never reached operating monitoring in this run (460 startup, 7 transition, 557 uncertain). The previous short test remains a separate trial.

**USB-only fallback.** The first feature from the original Flash application arrived 39.087 seconds after the last SRAM feature. Each feature contained 12 bands from 1,024 samples at 15,957 Hz. All ae_v3 B results below are host computations from the USB feature stream. No model state or exposure was carried across a gap.

- 12:06:53–15:09:26. 170,687 consecutive windows. From the first available feature, unmodified host replay stayed in startup. All three attempts exceeded the 3 dB spread limit (3.42, 3.50, 3.19 dB). In a separate exploratory run, a single simulated reset at 300 seconds from capture start yielded 163,292 running windows. One 34-window alert at 13:13:42–44 had no confirmed source. In 36 complete non-overlapping five-minute cold starts, 35 left startup and 26 reached running. These probes reuse the same material and do not add independent exposure.
- At 15:09:26, macOS reported a disconnected serial device. The next capture started at 15:18:21 on the same probe. The last and next sequence numbers were 171133 and 179475. The 535.320-second interval omitted 8,341 windows. Advancing uptime was consistent with continued operation. No samples were imputed.

- 15:18:21–16:47:38. 83,483 consecutive windows. The unmodified host model completed initial calibration, entered running at 15:20:06, then raised its first alert at 16:41:46 during the last layer. It remained in running and alert through the final feature. The two fallback captures had no reported overruns or clipped samples. The USB-only Flash decisions are separate from both host replays.

**End of print.** Of 47 sampled Bambu Studio observations, the last finishing observation was 16:42:07 and the first completed observation was 16:42:25 (100%, 110/110). These bound an observed UI change, not a precise physical stop. The capture continued for 313.123 s after that observation. In the five minutes before and after the first completed observation, median RMS went from −54.25 to −68.58 dBFS. The second host replay reported 619/4,675 and 4,675/4,675 alert windows, respectively. The original Flash firmware also reported 4,675/4,675 alerts after completion. An instrumented native replay agreed on every second-segment state, phase and score. Among 59 whole 78-window blocks after completion within five minutes, 58 votes were transition and one unknown. No three consecutive idle votes occurred. The return-to-idle criterion was not met. This is a candidate end-of-print false alarm, not an identified mechanical fault. No labeled fault sensitivity or general false alarm rate can be inferred.

**Reproduction.** Host tools at `a4ab2ab`, Python 3.12.8 and CMake 4.1.2. Run `tools/phase_replay.py --journal "$SEGMENT" --weights "$WEIGHTS" --profiles "$PROFILES" --out "$OUT"` once per fallback segment without `--verify`. Both independent unmodified replays agreed with the live host phases, states and scores on all 254,170 windows. The extra five-minute simulated reset is a separate experiment on the first fallback segment only. Native `cmake -S . -B "$BUILD" -DPython3_EXECUTABLE="$PWD/.venv/bin/python"`, `cmake --build "$BUILD" -j2` and `ctest --test-dir "$BUILD" --output-on-failure` passed 34/34. These cover the existing timeout latch, not radio recovery. Private observations, device logs, feature journals and local analysis remain outside version control.

## Standalone Mac dashboard

**December 31, 2026, 11:51–11:58 UTC+8.** The existing signed OpenFaultBLE app independently discovered the selected Proteus-IV twice. A subscription with the original USB-only Flash firmware produced a stale event and zero frames. That negative result was retained. The cause of the earlier missing scan callbacks remains unknown. The successful trial used the same signed app without rebuilding, a second receiver or any system permission changes by the operator running the test.

**One mid-print RAM trial.** Bambu Studio showed printing at 26%, layer 6 of 110. The operator placed the ICS-43434 outside the rear enclosure about 5 cm away, outside direct airflow. This was a short observation of an ongoing job. No raw sound, printer commands, B1 operation or model updates were used. The [dashboard](BLE.md#mac-wireless-dashboard) received a separate observer marker for printing, linked to segment 1, sequence 118.

| Check | Observation |
| --- | --- |
| Independent Mac receiver | Requested 90 s. The app logged 94.510 s from start to end. 1,449 valid notifications from sequence 29 to 1477 spanned 92.910 s at 15.585 per second. One subscription, zero duplicates, invalid frames, internal gaps or unexpected disconnects. |
| USB comparison | 1,553 complete windows from boot, one partial line excluded at stop. Every received packet matched the corresponding USB window within wire tolerances. Peak differences were 0.50 dB RMS and 1.00 dB per band. |
| Boundary accounting | A disconnected USB health report showed 1,450 module confirmations, 36,250 UART TX bytes, zero malformed frames and zero rejections. One confirmation had no matching notification, as in the earlier shared-receiver run. The location and cause of this discrepancy are unconfirmed. |
| Automatic reference | 436 of 436 accepted at 30.027 s uptime, mean −52.25 dBFS, standard deviation 2.95 dB. No clipping or overruns. Peak reported inference 3.905 ms and loop 39.344 ms. |
| Operating reference | Of 19 complete 78-window blocks, 7 voted running, 1 transition and 11 unknown. The first three successive running votes led to learning at sequence 1169, uptime 75.585 s. The trial ended before the new fit and holdout could finish. |
| Actual coverage | BLE reported 431 startup, 319 transition, 390 uncertain and 309 learning windows. All reported LD3. Zero operating decisions were observed. No optical LED check, classifier accuracy, false alarm rate, recovery or sustained radio reliability is established. |

The launcher used the [same checked SRAM image and backup procedure](#first-paired-ble-trial), with `tools/ble_dashboard.py --device "$BLE_ID" --seconds 90 --port 8787 --out "$SESSION" --exit-on-end`. Both 1 MiB backups and the post-test read were byte-identical to the original. Flash execution, vector and advancing tick were verified before releasing the board. The Flash firmware still has no BLE output.

**Offline verification.** The short paired audit and [streaming audit](BLE.md#p1s-long-print-check) agreed on the received span. The model audit returned only `phase_replay_required`. The separate `tools/phase_replay.py --verify` check agreed on all 1,553 USB windows. The live page displayed changing bands, calibration and learning, and stored the printing marker. Local replay restored that marker and supported pause and resume. The local session is `m9_pair_01`. Device IDs and logs remain private.

With Python 3.12.8, Swift 6.4.4 and CMake 4.1.2, `cmake --build` and `ctest --test-dir ... --output-on-failure` passed 34/34 in the native and ASan/UBSan builds. A separate accelerated test piped synthetic `test_ble --stream` packets into the signed app's `decode` path, assigned generated arrival times at 1,024 samples per 15,957 Hz window and fed the dashboard state and streaming audit. 448,791 packets (eight hours of data) crossed six 16-bit wraps with zero internal gaps or mismatches. The history remained bounded at 1,300 points. This exercise bypassed the physical radio, real-time scheduling, display and USB port.

## First paired BLE trial

**December 31, 2026, 11:05–11:07 UTC+8.** A separate shared-board diagnostic reported 100 successful UART queries out of 100 before handoff. OpenFault then executed the corrected [ae_v3 B plus Proteus-IV build](BLE.md) once from SRAM on a NUCLEO-C5A3ZG with an ICS-43434. The Mac received real acoustic features over BLE while recording a separate 230400 baud USB reference. No raw sound was captured. Printer state, microphone placement and lamp color had no independent labels.

| Evidence | Result |
| --- | --- |
| USB from boot | 1,089 complete windows, sequences 0–1088 over 69.818 s. One boot, no gaps, clipping or overruns. The final incomplete serial line was excluded. |
| Mac notifications | One subscription, 990 packets of 19 bytes from sequence 28 through 1017 over 63.463 s. Zero internal gaps, duplicate sequences, invalid CRCs or mismatches. Peak absolute deviations were 0.50 dB for RMS and 1.00 dB for bands after the encoding floor. |
| Module accounting | Both post-disconnect health reports showed 991 confirmations, 24,775 UART TX bytes and zero rejections or malformed frames. The Mac observed one fewer packet than the module accepted. The difference lies outside the contiguous received span. The cause is unresolved. |
| Automatic calibration | By 30.027 s of board uptime the fit had accepted 418 of 436 windows and excluded 18 outliers. No button or retry was needed. |
| Decision coverage | 460 startup and 629 transition windows. All 13 complete five-second blocks matched the transition profiles. All 990 packets indicated LD3. The board never armed idle or running monitoring. This run cannot measure false alarms or detection accuracy. |
| Timing and replay | 17 paired model reports. Peak reported inference 3.897 ms, full loop 39.380 ms, window budget 64.172 ms, zero reported late or skipped model evaluations. Native phase replay agreed on all 1,089 windows within the verifier tolerances. |

**Receiver scope.** Two OpenFaultBLE launches logged start, end and summary without a scanning callback. The cause was unconfirmed. An existing signed Mac receiver for the shared module matched the service, name and previously recorded device prefix, subscribed to TX and logged notifications with monotonic arrival times. The OpenFault Swift decoder processed those bytes offline. The journal uses the observed subscription and arrival times. The receiver stopped intentionally. Standalone OpenFaultBLE discovery and subscription, reconnection, longer runs and a labeled P1S print remain open.

**Reproduction and recovery.** Local session `m8_ble_01` used firmware revision `f372895`, ELF SHA-256 `3ece09b5767e4a4496370a686795e2b88690995926f6bc8518fc733f66b608a0`, Python 3.12.8, pyOCD 0.45.0 and Swift 6.4.4. The single-use bench launcher checked the board and running Flash image, verified two 1 MiB backups against the original and read back all 34,904 SRAM image bytes before execution. After the trial a third full Flash read matched byte for byte. The original Flash vector and advancing tick were verified before releasing the board. No Flash, option-byte, protection or module configuration writes were made. Backups, device identifiers and journals stay local.

Offline checks with the same weights and profiles used the following commands. The shadow audit flagged only `phase_replay_required`, resolved by the separate verified replay. The paired audit covers the first through last received sequence. Compare module confirmations separately at both session boundaries.

```sh
.venv/bin/python tools/audit_ble.py --usb "$SESSION/usb.jsonl" --ble "$SESSION/ble.jsonl"
.venv/bin/python tools/audit_shadow.py --input "$SESSION/usb.jsonl" --model "$BAND_DIR/model.json" \
  --band-reference "$BAND_DIR/metrics.json" --min-seconds 60
.venv/bin/python tools/phase_replay.py --journal "$SESSION/usb.jsonl" --verify \
  --weights "$BAND_DIR/weights.h" --profiles "$NEW_EXPORT/profiles.h" --out "$NEW_REPLAY"
```

The Mac wrapper now fails if the manager never starts scanning. An offline test distinguishes that case from an empty scan and an empty receive session. With CMake 4.1.2, `cmake --build` and `ctest --test-dir ... --output-on-failure` passed 33/33 in both native and ASan/UBSan trees.

## USART3 enable correction

**December 31, 2026, UTC+8.** A second diagnostic on the shared board reported the expected 115200 baud configuration but UE clear, neither TEACK nor REACK asserted, no sampled TX/RX transitions and no receive interrupt. The earlier TC observation did not establish that any byte left the MCU. The shared-board operator reported the original Flash restored and verified. This separate UART check did not run the OpenFault BLE firmware.

The first OpenFault adapter at `72a49be` had the same startup omission. In [STM32CubeC5 2.1.0](https://github.com/STMicroelectronics/stm32c5xx-drivers/blob/9cc83edc954b163ab86bf7e2f16a5356c2d38680/hal/stm32c5xx_hal_uart.c#L574-L597), configuration preserves the prior enable state. After peripheral reset the LL driver must explicitly enable USART3. The revised build checks UE and both ready flags before enabling interrupts. A five-millisecond startup timeout disables the port and reports a radio fault. The main loop also checks readiness before publishing.

- Host simulation compiled the actual UART adapter against test-only HAL/LL stubs. Disabled UE, missing TX acknowledgement, missing RX acknowledgement, and delayed readiness with a complete synthetic transaction all failed against the previous adapter and passed against the revision. The tests include tick wrap and loss of enable during operation.
- `cmake --build` and `ctest --test-dir ... --output-on-failure` passed 33/33 in each of the native and ASan/UBSan trees. Repeating the strict 28-case acoustic suite reproduced the B summary byte for byte.
- With Arm GNU 14.3.Rel1 and the same model and profiles, two [RAM builds](BLE.md#build-without-accessing-hardware) matched. Binary SHA-256 `b60d59b07450a1b2efe32fa6b8866c2cd94342e8b33b0d757aa70820b0a13d9d`. Text 34,800 bytes, data 104 bytes, BSS 64,184 bytes. ELF inspection confirmed SRAM load ranges and handlers in vector slots 1 (reset), 66 (SPI3) and 69 (USART3). The build without BLE still matched the original B image.
- **Pending on hardware.** Verify the corrected UART with valid module responses before the paired OpenFault USB and BLE trial. Use the corrected build instead of the earlier image below. No OpenFault hardware session was started during this correction.

## Proteus-IV and Mac receiver

**December 31, 2026, UTC+8.** [Build and receive procedure](BLE.md). The OpenFault work was offline. No Bluetooth manager, physical UART session, target reset or load was used by these tests. The first shared-board UART check observed TC and zero response bytes in 500 ms. See the [subsequent enable correction](#usart3-enable-correction) before selecting an image.

- With Apple Clang 21.0.0, CMake 4.1.2, Python 3.12.8 and Swift 6.4.4, `cmake --build` and `ctest --test-dir ... --output-on-failure` passed 29/29 in both the native and ASan/UBSan trees. Sanitizers cover the native C targets. The tests exercise the radio gate, framing, corruption, late confirmation, sequence wrap, gaps, duplicates, segment boundaries, calibration errors and paired USB comparison. Swift decoding used synthetic notifications through the offline entry point.
- `python tools/ble_mac.py build` compiled and ad-hoc signed the receiver and passed strict signature verification. In a local mirror of the C phase replay, the BLE serializer encoded 69,916 feature windows from the last P1S attachment. The signed receiver's `decode` mode consumed them via stdin. Sequence modulo 65536, phase, requested state and score agreed for every window. Maximum absolute errors were 0.50 dB for RMS and 1.00 dB for bands after applying the encoding floor. There were no saturated scores. This bypassed the UART, radio and Bluetooth callbacks. No wireless delivery rate was measured.
- Repeating the strict 28-case B suite reproduced the previous JSON summary byte for byte. With Arm GNU 14.3.Rel1, STM32CubeC5 2.1.0 and the same model and profiles, two [RAM builds](BLE.md#build-without-accessing-hardware) including `--proteus-iv` produced the same binary, SHA-256 `8bb973bfc60b193dffd9f87dcad360b8adf4cb28222bdcb3c818b92984686935`. Text was 34,704 bytes, data 104 bytes and BSS 64,184 bytes. Without the switch the binary matched the previous B revision exactly.
- Open checks include physical flow control, hardware timing and overruns, macOS permission and subscription, a paired USB/BLE run, link interruption and recovery. Verify actual LED behavior separately.

## ae_v3 B revision

**December 30, 2026, UTC+8. Offline development only.** Compared the [revised B policy](AE_V3.md) with `dfb8f16` on the P1S job below. The network weights, eleven B profiles, ranges and gaps stayed fixed. The job informed both profile selection and policy changes. These are paired regression results on development data. The revision has no independent-job or hardware validation. No raw audio, target connection, reset, programming or printer action was needed.

| Replay measure | Previous B | Revised B |
| --- | ---: | ---: |
| Running windows across 13 separate attachments | 80,568 / 116,484 (69.17%) | 98,628 / 116,484 (84.67%) |
| Attachments reaching running | 2 / 13 | 3 / 13 |
| Finishing alert episodes and red windows | 1 episode, 638 windows | 0 episodes, 0 windows |
| Five-minute probes reaching running | 14 / 15 | 15 / 15 |
| Running windows in these overlapping probes | 44,486 / 70,110 (63.45%) | 54,408 / 70,110 (77.60%) |
| Median time to running among successful probes | 71.94 s | 34.46 s |

The final 69,916-window attachment had identical commands and scores for its first 69,278 windows. In the 963-window finishing interval, revised B spent 325 windows running normally, 568 in blue confirmation from 23:23:43.908 and 70 in green idle from 23:24:20.358. Both replays had identical boot diagnostics throughout. The previous 40.94 s of red became 36.45 s unconfirmed and 4.49 s idle. Only those last 4.49 s support the observed return to idle. The decision preceded the Studio completion observation by about two seconds. A quiet pause or an unexpected stop can resemble finishing.

Most of the operating coverage gain came from one earlier attachment gaining 17,685 running windows. Ten attachments still never armed. Count these in the denominator and keep restart probes separate. Eight probes improved, five tied and two were slower (22:00 by 5.01 s and 22:25 by 84.52 s). The slowest revised probe took 204.58 s at 22:45. Durations use 1,024 samples at 15,957 Hz per window starting at the first feature, excluding microphone warmup. The unknown sound, refill notification interval and door event all remained in active normal monitoring. There is no evidence of spool detection.

### Controls and reproduction

- The [pinned regression command](AE_V3.md#fast-regression-before-a-board-trial) ran 28 cases in 5.60 s. A second manifest added `expect_cooldown` to the same finishing interval and `min_armed_cases=15` to the restart group. The previous B failed both new conditions. The revision passed in 5.45 s with identical case results to the pinned run. The door interval retained `expect_normal`. All 191 evidence hashes matched before and after.
- For a synthetic stress check, use a copy of the final attachment's first 11,240 feature vectors. From zero-based offset 1,700, perturb 40 of every 159 windows, 60 trials per variant. Both versions alerted during 60/60 trials each for band 4 down 20 dB, band 11 down 12 dB, and all bands down 12 dB with or without the same RMS change. The revision briefly entered blue on each matched RMS drop. Both alerted in only 6/60 trials for all bands up 12 dB with or without the same RMS change. Reducing the band 4 perturbation to ten windows produced zero alerts in both versions. All trials returned to running normal by the end of their 159 windows. These tests measure responses to modified features. They cannot establish fault sensitivity.
- Apple Clang 21.0.0, CMake 4.1.2 and Python 3.12.8. `cmake --build` and `ctest --test-dir ... --output-on-failure` passed 26/26 in each of the native and ASan/UBSan trees. `node --check host/openfault/web/app.js` passed with Node 24.24.0.
- Two fresh [RAM builds](AE_V3.md#reproducible-local-build) with Arm GNU 14.3.Rel1 and STM32CubeC5 2.1.0 produced byte-identical images, SHA-256 `7205942ae76bafba9a28cbbad923fb21ef9ff5ff3d5dd6f4285a8671821c9833`. The link used 32,528 bytes of text, 104 bytes of data and 63,000 bytes of BSS. Timing, stack margin and LED behavior on C5 remain unmeasured.

## P1S monitoring through completion and ae_v3 regression

**December 30, 2026, UTC+8.** Bambu Studio showed the same print at 21% on layer 3 at 21:14:55, finishing at 99% on layer 110 at 23:24:03, and complete at 100%, 110/110 at 23:24:22. The final nozzle and bed targets were zero. These times denote observations. Of 54 observations, 50 were within 250 ms of a received C5 feature, 41 matched the Mac reference and 53 matched at least one stream. UI lag is unknown. Neither source stored raw audio. No printer commands, target writes, debug resets or protection changes were made during this continuation.

### Measured streams

- The earlier capture ended at 20:52:39. After a gap of about 22.5 minutes, the new 230400 baud attachment ran from 21:15:10 to 21:28:47. The original ae_v2 boot reference stayed in alert for all 12,739 windows. Independent reconstruction agreed with every score. There were 12,449 checkable state decisions and 290 with ambiguous initial streaks. This interrupted, mid-boot attachment cannot pass a complete boot audit.
- After a USB loss the probe reported about 0.003 V and the operator reported LD7 off. Following a manual reconnection, three voltage samples were about 3.287 V. From 21:31:50, the new uptime, 115200 baud telemetry and calibration target of 468 matched the old Flash policy. No readback was performed. These 12 attachments contributed 103,745 windows including 325 calibrating and eight in alert. The last attachment from 22:09:38 through 23:24:24 ended cleanly.
- Across the 13 separate captures, 116,484 received windows had zero clipped samples, internal sequence gaps or reported overruns. Twelve attachments ended with a disconnect. Time missing between attachments totaled about 280 seconds, separate from the initial gap. No missing section was inferred from the other microphone.
- The independent DUYOU USB reference ran at 48 kHz with 4,096 samples per window from 21:29:53 to 23:24:25. It yielded 80,534 windows in one segment, one clipped sample and zero reported timing breaks. Use the different microphones for event timing only. The Mac features do not enter the C5 model.

### Native replay and limits

We used the [ae_v3 replay workflow](AE_V3.md) at `50c22ce`, paired accounting at `77bb209` and the regression runner at `99587ec` with Python 3.12.8. Each attachment started with empty references. A used eight profiles. B added three 468-window running examples ending at the layer 8, 10 and 12 observations. C was an offline experiment on the original profiles that allowed three of five learning votes and deferred rejection for consecutive unknown classes. The network and final check stayed fixed. B and C were frozen before the next attachment. All comparisons are development results on one job, including data used to choose profiles.

| Comparison | A | B | C |
| --- | ---: | ---: | ---: |
| Running windows across all attachments / 116,484 | 80,568 | 80,568 | 98,877 |
| Running windows in the later attachment / 69,916 | 69,379 | 69,379 | 69,379 |
| Five-minute starts reaching running / 15 | 12 | 14 | 13 |
| Running time across those starts | 45.98% | 63.45% | 51.66% |

The separate restart experiment began at 22:00 on wall-clock five-minute boundaries, using 4,674 contiguous windows per case. The 22:05 case crossed a USB gap and was skipped. These overlapping analyses cannot be added to the parent exposure. Extra profiles helped some simulated starts. All three policies showed identical aggregate exposure on the later long attachment.

| Local observation | Evidence |
| --- | --- |
| 22:28:24, source unknown | Flash and the fresh ae_v2 replay each reported eight alert windows. A, B and C stayed normal. |
| 22:45–22:46, operator-reported app notification and spool refill | All 1,869 C5 windows in these two minutes were normal on the board and all replays. No exact pause or refill timestamp was confirmed. |
| Around 23:09:43.9, operator-reported door closure | Both microphones showed a peak. All 93 windows of the six-second C5 interval were normal on the board and all replays. |
| Finishing | At 23:23:43.909 all three ae_v3 variants entered alert for the last 638 windows (40.94 s observed). Flash stayed normal. The alert had not cleared at capture stop. Treat this as a possible nuisance alert at a phase change. |

In a post hoc screen, 10-second RMS interquartile ranges had a median of 0.74 dB from 22:43:40 to 22:47:30, versus 3.17 dB and 3.16 dB in the adjacent two-minute spans. Four other intervals also showed low variability and a concentrated dominant frequency. This observation cannot establish filament state. Prioritize independent-job validation of cold starts, finishing and return to idle before relying on the LED policy.

### Reproduction

Private scripts in the local capture directory ran `snapshot.py final --final`, `delivery.py`, `score_check.py` and `verify_result.py final`. The [regression command](AE_V3.md#fast-regression-before-a-board-trial) with B reran 13 attachments and 15 restart probes in 5.66 seconds. Input hashes, B coverage floors and the active normal door interval passed. The other events are descriptive, including the unresolved finishing alert. Both native and ASan/UBSan builds passed 26/26 via `cmake --build` and `ctest --test-dir`. The tests include changed inputs, missing intervals, lost coverage and inactive or alert states on a known background event.

Two [RAM builds](AE_V3.md#reproducible-local-build) using B, Arm GNU 14.3.Rel1 and HAL2 2.1.0 produced identical binaries (SHA-256 `49391dd7e782f51f2d183d90869c6a46d747d722845d5b1456e9dfd2b6e6f6ca`). The link used 31,408 bytes of text, 104 bytes of data and 62,952 bytes of BSS. Stack usage and C5 timing are unverified. No ae_v3 image was loaded.

## ae_v3 development

**December 30, 2026 · Host and build checks only for ae_v3.** The [phase candidate](AE_V3.md) uses the existing 12-band weights. The local export used two idle, four transition and two operating intervals, including the earlier print and the first layer of the current job. Its later observations are within-job development evidence. No independent detection accuracy or verified mechanical faults are available.

The [build commands](AE_V3.md#reproducible-local-build) with Arm GNU 14.3.Rel1 and HAL2 2.1.0 produced two matching SRAM binaries (SHA-256 `862d4f26754ab8c2ea9cca4caa7af344e70a8ba68ed302935259642495292292`). The SRAM and Flash links each used 31,320 bytes of text, 104 bytes of initialized data and 62,952 bytes of BSS. These sizes exclude dynamic stack use. Existing nosys linker warnings remain. An explicit ae_v2 rebuild matched the prior image byte for byte. Neither new image was loaded. The board continued transmitting its previous ae_v2 results.

Both local suites passed 26/26 with `cmake --build` and `ctest --test-dir` in the native and ASan/UBSan build directories. `node --check host/openfault/web/app.js` passed. Tests cover reference isolation, first fit and rejection, phase ambiguity, late activity, signal loss, short and long changes, frozen references on restart, schema mismatch, sequence gaps and the replay verifier. Native replay of the startup, warmup, cleaning, first layer, earlier print and earlier post-print portions used separate fresh starts. The short leveling segment had too few windows to calibrate.

During a new mid-job attachment the first 9,456 contiguous features spanned 606.744 s of host time. Recorded ae_v2 output stayed in alert. Independent scoring with the saved original reference agreed on all scores. After the missing interval, 290 state decisions had ambiguous initial streaks. The remaining 9,166 were consistent. An ae_v3 fresh-start simulation spent 1,550 windows outside running and then produced 7,906 normal decisions. This timing characterizes the captured ae_v2 implementation. The ae_v3 latency and UART budget still need a physical test.

In a private host check on the first 4,671 features, each perturbation used an unchanged prefix and an independent copy of a 144-window block. Twenty blocks had no prior alert and were in running state. Lowering band four by 20 dB for ten windows gave zero triggers. Forty windows at the same change gave 20 triggers. Lowering band eleven by 12 dB for 40 windows gave 15 triggers and raising all bands by 12 dB gave six. Retaining later unmodified inputs showed recovery up to 271 windows after a stimulus. These artificial band changes kept reported level fixed. They do not establish rejection of actual speech or fault recall.

## Offline reference transfer before ae_v3

December 30, 2026. At `b42769b` we ran `.venv/bin/python -B outputs/m5_phase_check_01/compare.py` and the adjacent `design.py` with Python 3.12.8, the saved ae_v2 native C harness and the Python reference. These local scripts and features are private. No device was accessed. For each pair, fit from the first 460 windows of the source and score the target after excluding its first 460 windows. Start each comparison in normal state. The five intervals were pre-job (1179–1894), late warmup (3969–4786), cleaning (5679–6284), first layer (9658–12565) and the earlier aligned print (136–5724 from a different boot). The pre-job fit differs from the live boot fit. All 25 C and Python counts of alert windows and entries agreed.

The earlier print reference yielded one sustained alert covering 2,446 of 2,448 first-layer windows. The first-layer fit yielded zero alert windows on its own suffix, the earlier print, late warmup and cleaning. These outcomes cannot identify the printing phase. In a separate activity check, the median of 420 pre-job RMS values was −70.59 dBFS. Starting at 1639, three successive 78-window block medians above offsets of 6, 9 or 12 dB first signaled activity at 20:42:55, 20:43:00 or 20:43:05, respectively. All preceded the first observed layer at 20:48:55. The earlier job informed training, the periods differ and placement was unconfirmed. Treat the shared intervals as exploratory comparisons only.

## ae_v2 board trial

**December 30, 2026 · Automatic calibration passed on the first attempt. The idle reference stayed in alert during observed first-layer printing.** This [single-microphone build](C5_AUDIO_PLAN.md#ae_v2-calibration) uses the same frozen autoencoder and alert thresholds as ae_v1. It limits scale changes, corrects correlated movement in the highest bands under a scatter test and screens the reference before accepting it.

### Build and startup

We built firmware `57ebd39` with Arm GNU 14.3.Rel1 and HAL2 2.1.0 using the [ae_v2 build command](C5_AUDIO_PLAN.md#ae_v2-calibration). Two independent SRAM binaries matched. The SRAM image used 28,696 bytes of code, 104 bytes of initialized data and 45,784 bytes of BSS. The ELF SHA-256 was `23eb041a18b08ddbb00a49f9f6dd0e6f2d01eebf52d8c00f7c1d39aff1b80500`. The previous policy still built byte for byte without the new flag. The Flash-linked build was compiled only.

The authorized SRAM trial used the original ST-LINK and one startup reset. We verified SRAM by readback. The full 1 MiB Flash backup matched the prior image and the second read before resume. There was no Flash write, option-byte or protection change. Power loss ends the trial. We collected derived features at 230400 baud without recording audio or controlling the printer.

The boot event declared `ae_v2` at 15,957 Hz. At sequence 459, uptime was 30.027 s. The board accepted 429 of 436 level windows, excluded seven outliers and reported a mean of −72.91 dBFS with 3.09 dB scatter. This qualified under the low-level allowance and exceeded the separate 3 dB screen for labeled printer data. High-band compensation was active. None of the 420 fit vectors reached the alert threshold on self-check. The first decision at 460 arrived at 30.087 s, without a B1 event or retry.

### Same-input replay

Local native harnesses ran each saved feature stream separately from its first available window. The first 460 windows covered settling, fitting and guard time. Counts below measure windows spent in alert. One incident can span many windows. These are development checks on data used to choose the policy.

| Input | ae_v1 alert windows / decisions | ae_v2 alert windows / decisions |
| --- | ---: | ---: |
| Earlier physical ae_v1 startup, including reported handling | 488 / 556 | 66 / 556 |
| Pre-trial ambient recording | Fit rejected, zero decisions | 57 / 3,280 |
| Earlier printing segment | 0 / 5,129 | 0 / 5,129 |
| Earlier post-print segment | 0 / 9,201 | 0 / 9,201 |

The first 402 decisions of the earlier startup changed from 334 alert windows to zero. In a separate synthetic sensitivity check, 24 matched groups of 96 windows each received a 32-window perturbation. Band four at −20 dB produced 24 alerts in 24 groups, band eleven at −12 dB produced 23, and all bands at +12 dB produced four. These are changes to saved band values. Sensitivity to real faults remains unknown.

### Observed printer phases

The operator reported moving the board behind the printer after the fit, a brief environmental sound and the machine starting. Exact movement and sound times are unknown. Three brief alerts around 20:41:07–11 local time cannot be assigned uniquely to a source. A pre-job interval after reconnection (1179–1894) had 716 consecutive green decisions. The board entered alert at 20:42:50.129 while the bed was heating. Bambu Studio still showed 50/55 °C at 20:42:53 and showed 55/55 °C at 20:43:29. The crossing time and sound source are unknown. Subsequent UI observations showed nozzle cleaning, bed leveling and layer one. Treat these as operating-phase observations. No mechanical fault was confirmed.

The original session retained an inherited environment description suggesting a print was already in progress. The operator's notes, phase field and Studio observations place this trial before the new job. An annotation preserves the correction alongside the unchanged journal. The earlier microphone distance estimate was unconfirmed for this setup.

For an exploratory comparison we restarted the same native C algorithm offline at the beginning of each interval. Each row below compares identical suffixes after excluding 460 windows used for that local fit. The physical board retained its original reference throughout. Intervals come from separate uninterrupted portions of one job. Studio observations are point samples and do not establish exact transition times.

| Interval | Feature sequence including fit | Board alert windows / suffix | Replay with phase reference |
| --- | ---: | ---: | ---: |
| Late warmup | 3969–4786 | 358 / 358 | 0 / 358 |
| Nozzle cleaning | 5679–6284 | 146 / 146 | 0 / 146 |
| First layer, 20:48:55–20:50:30 | 9658–11137 | 1,020 / 1,020 | 0 / 1,020 |

The first-layer interval contained 1,480 consecutive alert windows. Only 345 transmitted scores reached 3.0. The longest streak at or below 1.5 was at most two windows, short of the eight required to clear an existing alert. Median RMS was −57.75 dBFS. The local fit retained 418/436 windows at 1.13 dB scatter. This supports testing separate phase references on independent jobs with fixed placement. It does not validate autonomous phase detection or prove that a change is harmless. Keep environmental interruptions, transient startup sounds and sustained operating changes distinct.

Keeping this offline fit frozen through the next first-layer observation at 20:52:01 added 1,428 decisions (11138–12565). All 1,428 remained in alert on the board and normal in the phase-specific replay. The **combined 2,448 decisions** span about 157 seconds after calibration, all within one continuous attachment. No printer status went into the model.

### Capture integrity and reproducibility

| Separate USB attachment | Sequence | Features | Host span | End |
| --- | ---: | ---: | ---: | --- |
| Startup | 0–1011 | 1,012 | 64.878 s | Device disappeared |
| Pre-job and warmup | 1179–5219 | 4,041 | 259.249 s | Device disappeared |
| Nozzle cleaning | 5604–6875 | 1,272 | 81.562 s | Device disappeared |
| Bed leveling | 9145–9269 | 125 | 7.957 s | Device disappeared |
| Into first layer | 9415–13154 | 3,740 | 239.937 s | Scheduled stop |

Four USB read failures left 2,965 feature positions unobserved between journals. Voltage checks before read-only reattachments were 3.286–3.293 V. The readings do not describe the supply at the instant of each failure. Counters advanced across gaps. No reattachment reset or rewrote the board. The cause of USB loss remains open. **No individual attachment reached ten minutes.**

The five journals preserved 10,190 features. Using the boot reference, host replay agreed with all 9,730 decision scores within 0.001 MSE and all 153 paired diagnostic reports within wire precision. For each new attachment we considered every possible initial alarm state and streak. Of 9,730 decisions, 9,716 had an unambiguous state and all agreed. The other 14 lacked enough history. Lamp colors reflect firmware commands. We saw no clipped samples or overruns. Sampled loop peaks reached 37.223 ms with zero reported late windows. All 18 Studio observations paired to a feature within 250 ms of host time. This trial stopped during the first layer.

Both native and ASan/UBSan suites passed 24/24 using `cmake --build` and `ctest --test-dir` on their respective build directories. `node --check host/openfault/web/app.js` passed. A local mocked dashboard test verified ambient acceptance, rejection of a legacy unstable baseline and stale telemetry handling. The host audit checks automatic retry timing and limits, reference fields, compensation and decision agreement.

Local development artifacts are private. From the trial directory, `python -B verify.py` compares the two native harnesses, `python -B assess.py` independently scores the journals using the original boot reference, and `python -B validate_segments.py` checks each reattachment without supplying the missing calibration prefix. Reattachments alone cannot establish the adjusted model. No missing feature was synthesized. The detailed journals, model export, Flash backup and timeline remain outside version control.

## Automatic startup on the physical C5

**December 30, 2026 · Startup confirmed. Idle alert behavior and ten-minute delivery need work.** We ran the [ae_v1 SRAM candidate](#automatic-startup-candidate) from `53d36c5` once with the original C5A3ZG and ICS-43434 on the existing hub. The exact authorized ELF hash matched. ST-LINK reported 3.288–3.289 V before the run. After one startup reset we saved all 1,048,576 Flash bytes and matched the prior image byte for byte. The two SRAM segments passed readback. A second Flash read still matched before resume. No Flash programming, option-byte change, protection change or raw recording occurred. A power cycle ends this deployment.

The feature-only boot record at 230400 baud declared `ae_v1` and 15,957 Hz. Sequence 0 arrived. Device uptime was 30.025 s at the last calibration window and 30.087 s at the first decision. The MCU accepted 427/436 level windows, excluded nine outliers and reported −74.25 dBFS mean with 2.91 dB standard deviation. There was no B1 event. The first alert arrived at 20:24:47.671 local time (sequence 490, −75.31 dBFS, score 10.176). The operator reported a quiet room, idle P1S and red LD2 during this run. The operator later reported handling the board, microphone or cable near the first disconnection. Exact movement and position after that point are unknown.

| Separate section | Sequence | Host span | Features | Alert windows / decisions | Observed entries / recoveries |
| --- | --- | ---: | ---: | ---: | ---: |
| Boot and first fit | 0–1015 | 65.134 s | 1,016 | 488 / 556 (87.77%) | 5 / 4 |
| Read-only reattachment | 1339–4180 | 182.310 s | 2,842 | 2,204 / 2,842 (77.55%) | 17 / 18 |

Both captures ended with a USB read error. The first 460 windows are calibration. Between sections, 323 windows are missing. The host time advanced 20.792 s and the target counter advanced 20.791 s, consistent with continuous target execution during that gap. No interpolation, state carryover or uninterrupted duration claim was made. The second section began in alert. These fractions are firmware state occupancy, with neither continuous ground truth nor a known false-positive rate.

All 3,398 recorded decision scores matched independent host computation within truncation and rounding tolerance. The second check reused the first section's frozen reference as a hypothesis, verified unchanged calibration counters and propagated all possible initial hysteresis states. All 3,375 uniquely predictable states matched. The first 23 after the break remained ambiguous. All 60 unadjusted and 53 available adjusted sampled scores agreed. The last timing report covers sequence 4127. Its cumulative peak was 33,369 µs against 64,172 µs per window, with zero reported late windows. Neither segment reported clipping or overruns. This does not cover unseen or unreported windows.

The host now reports [reference checks](C5_AUDIO_PLAN.md#automatic-startup-and-model-leds) separately from transport and numerical consistency. In this trial 160/420 centering vectors reached the entry threshold in offline self-replay, producing three simulated entries. Bands 9–12 varied by 5.77–6.39 dB during centering versus 1.06–1.28 dB training scales. The level check alone accepted a reference on which the adjusted model frequently alerted. An exploratory host-only scale floor based on the local interquartile range reduced alert occupancy, but also missed 26/26 synthetic 12 dB drops in band 11 on eligible second-section intervals. No candidate threshold or scaling change was installed.

At 20:25:21 and again starting at 20:28:44 the macOS kernel reported ST-LINK hardware connection loss and re-enumeration. During the latter event the observed hub and second USB device remained present. A third read-only attachment received zero valid rows in 12 seconds. Two later probe checks reported about 0.003–0.006 V. The reason for the losses and subsequent target power state remain unresolved. The run stopped without a second reset or SRAM load. Confirm stable target power and connection before repeating. Compare idle and a separately labeled, steady print under fixed placement.

Reproduction uses the [journal audit command](C5_AUDIO_PLAN.md#automatic-startup-and-model-leds) on the boot capture. Its exit status is 1 due to the incomplete and short capture. The read-only second section lacks boot and calibration, so the standalone audit cannot reconstruct the adjusted model. Local-only artifacts in `outputs/m3_ram_01/` include the original journals, the physical trial receipt, power checks and the independent `review.py` and `scale_study.py` analyses. After adding the host diagnostic, both native and ASan/UBSan suites passed 23/23 with `cmake --build` and `ctest --test-dir` in their existing build directories. The new check reproduces the first audit exactly except for the additional reference diagnostics.

## Automatic startup candidate

On December 30, 2026 the [ae_v1 build](C5_AUDIO_PLAN.md#automatic-startup-and-model-leds) cross-compiled with Arm GNU 14.3.Rel1 and the pinned STM32CubeC5 HAL2 2.1.0. Two independent SRAM builds produced identical binary bytes. The Flash-linked and SRAM-linked versions each used 27,816 bytes of linked code and 45,864 bytes of linked RAM. The previous B1-only candidate rebuilt byte for byte when the new option was omitted. Both the Python helper and direct CMake configuration rejected model decisions without band fitting. The linker emitted the existing nosys warnings. These are build results only.

The SRAM ELF SHA-256 is `e12e6a6738f35c6f72ca815a1937e2a86e115ab042f59497a0ba5aecb7be97e6`. The Flash-linked binary SHA-256 is `917b2502c47d781bd4f1ff965a6b3fb29800e0a03ad3fd81c3a8c8b5e9c518de`. No firmware deployment is implied by these identifiers.

The native and AddressSanitizer/UndefinedBehaviorSanitizer suites each passed 23/23 after rebuilding with `cmake --build` and running `ctest --test-dir` in the respective build directories. The model test covers startup without a button, delayed recovery, rejection of an unstable baseline or missing input, clipping, frozen means and retries. A test initially assumed exact floating-point zero. The observed residual was 1.8e−12, so the test now checks a tight tolerance and a stimulus clearly above the entry threshold. `node --check host/openfault/web/app.js` passed.

Local command `.venv/bin/python -B outputs/m3_ram_01/replay.py` used a native C harness compiled from the same model, band fit, quality filter, decision and feature formatter. Each separate capture supplied 24 settling, 420 fit and 16 guard vectors starting at the first available feature. These are simulated startups using historical measurements. The earlier print recording starts at sequence 136. The post-print recording begins mid-session.

| Input | Accepted level windows | Retained scatter | Decisions | Alert onsets |
| --- | ---: | ---: | ---: | ---: |
| Printing | 435/436 | 2.02 dB | 5,129 | 0 |
| After print completion | 421/436 | 1.70 dB | 9,201 | 0 |

Python replay agreed with all 14,330 C decisions and their scores within wire truncation and floating-point tolerance. In a separate synthetic check on copies of each stream, band four was attenuated by 20 dB for indices 520–551 with reported RMS held fixed. Both produced an alert at index 522 and recovered at 559. The input was deliberately modified in feature space. These data informed the thresholds. They provide no independent accuracy estimate, physical LED observation or diagnosed fault examples.

## Shared-hub delivery after print completion

On December 30, 2026 the owner confirmed the print had ended and selected the existing USB hub. We matched the original ST-LINK identity, checked that the VCP was free and made one read-only 115200-baud attachment for 620 seconds. The DUYOU microphone remained on the same hub without reference capture. There was no debug attachment, target write, reset, B1 request, printer control or raw recording. The diagnostic counters, elapsed time and sampled model outputs are consistent with the earlier `bb50453` SRAM trial. The running image was not read back during this test.

**Serial delivery passed for this interval. The full timing verdict remains review.** The first partially received line was excluded (231 bytes). The 9,661 consecutive feature records covered sequences 132801–142461 with 619.889 s of device time and 619.893497 s between host arrivals. The largest host gap was 79.027 ms. There were 150 health reports, zero missing features, zero observed boots, zero overruns and zero clipped samples. Polling roughly once a second showed no changes to the hub or the two device identities. This single post-print run does not resolve the previous disconnects under other conditions.

All 151 sampled scores matched host calculations within the diagnostic tolerance, with maximum absolute difference 0.000506. The first report already showed one cumulative late window and a 66,055 µs peak. No additional late or skipped windows appeared between reports. The final report covered sequence 142431. The last 30 features lack a subsequent cumulative report. Separate host C and Python replay covered all 9,661 vectors within the existing tolerance.

Median RMS fell from −51.13 dBFS during the first trial's post-calibration print interval to −66.83 dBFS after completion. The existing two-sided level rule returned `anomaly` on 9,644 windows and `normal` on 17. A large decrease in sound can trigger the rule. These windows carry no confirmed fault labels. Separate operating phases before counting alarms during print jobs. No new calibration summary was observed in this attachment.

The private receiver used `record_events.serial_lines` with boundary alignment and `LiveSession`. To reproduce the offline checks with the original journal and model, set `SESSION` to its capture directory and `MODEL` to the original export directory. The first command exits 1 because of the historical timing peak. Both earlier interrupted journals still returned review for delivery.

```sh
.venv/bin/python tools/audit_shadow.py --input "$SESSION/events.jsonl" \
  --session "$SESSION/session.json" --model "$MODEL/model.json" --check-link --min-seconds 600
.venv/bin/python tools/check_tiny_audio.py --input "$SESSION/events.jsonl" --model-dir "$MODEL"
```

## Operator-armed band-fit candidate

On December 30, 2026 the optional [band-fit image](C5_AUDIO_PLAN.md#optional-b1-band-calibration) cross-compiled for SRAM with the same Arm GNU and pinned STM32CubeC5 versions as the initial trial. It uses 27,496 bytes of linked code and 47,016 bytes of linked RAM. Compared with fast diagnostics this adds 1,136 bytes of code and 12,000 bytes of RAM. The per-band data buffer contains only derived centi-dB values. Stack usage reported for `of_fit_step` is 56 bytes in isolation. Live stack margin and processing times are unknown. No candidate image was loaded.

The training command in the linked procedure reproduced the original model JSON byte for byte. The extra reference uses only the same first 500 training vectors. After building with `--band-fit`, reconfiguring without that flag reproduced the earlier fast diagnostic binary byte for byte. The 115200 bounded-sort diagnostic binary also matched its previous build. The build helper rejected a legacy header without training medians and a request for band calibration without fast mode. Direct CMake configuration also rejected band fitting with fast mode off. Repeated candidate binaries matched.

The native and ASan/UBSan commands under [optional C5 diagnostic report](#optional-c5-diagnostic-report) passed 22/22 each. The C test covers even-length medians, outliers, guard boundaries, invalid samples, retries, frozen parameters and wire formatting. Python tests cover replay, missing or corrupt fit evidence, inherited peaks, interrupted sessions and synthetic host-clock failures. A Node smoke check displayed a C-generated adjusted score and cleared the panel on reset, including a simulated delayed report. The compiler emitted the expected nosys warnings.

The local command `.venv/bin/python -B outputs/m1_hub_01/replay_fit.py` replayed the first journal's 5,225 post-calibration windows in host C with a simulated accepted operator request. It reserved 468 windows for the prefix and 16 for the guard. The remaining 4,741 adjusted scores matched the independent Python calculation with maximum absolute difference below 0.0000043. The reference exceedance counts below were reproduced exactly. The C encoder generated 81 simulated diagnostic records, of which 74 had adjusted scores. These results do not test a physical B1 release, fault accuracy or the high-speed USB path.

## Same-job score drift after the RAM trial

On December 30, 2026, a private offline replay at `586a765` compared three normalization choices. The existing trainer reproduced the model from the first 500 early ICS windows. Its training 95th percentile of reconstruction error (0.632163) is a descriptive reference only. After a 16-window guard, 44/944 early windows exceeded this value. In the first later diagnostic journal, 4,284/5,225 post-calibration windows exceeded it. Both recordings came from one print, with different firmware contexts and no verified fault labels.

For an exploratory comparison, use the first 468 windows after the calibration summary (sequences 500–967) to estimate the change in each band median relative to the training prefix. Skip 16 windows. Evaluate sequences 984–5724 using either unchanged normalization, one median shift shared across all bands, or a fixed per-band shift added to the model means. Keep weights, scales and reference fixed. Respect the USB break and apply those same offsets separately to the second journal without refitting.

| Journal | Windows | Unchanged | Shared shift | Per-band shift |
| --- | ---: | ---: | ---: | ---: |
| First, evaluation suffix | 4,741 | 3,858 (81.38%) | 4,062 (85.68%) | 1,170 (24.68%) |
| Second, separate | 384 | 319 (83.07%) | 329 (85.68%) | 110 (28.65%) |

The local command `.venv/bin/python -B outputs/p1s_drift_01/check.py` used `train_tiny_audio.frames`, `fit`, `stats` and `score`, then `check_tiny_audio.check` with host `cc`. All six host C/Python comparisons agreed within the normal replay tolerance (maximum absolute difference below 0.000004). The private journals, runner and derived outputs remain local. No device was opened and no model was deployed. The table counts individual windows, not alerts or false positives. Calibrating on an existing anomaly could suppress it. Evaluate offsets only on confirmed reference periods and test on separate jobs before changing the LED policy.

## First on-board model trial

On December 30, 2026 the microphone diagnostic image at `bb50453` ran once from SRAM on the NUCLEO-C5A3ZG with an ICS-43434. The initial near-zero voltage check stopped before a reset. After the owner restored power the device identity and 1 MiB Flash backup matched the earlier board record. One reset and SRAM load were verified. Flash readback matched the backup before resume. There were no Flash or option-byte writes. The first receiver stopped on a JSON parse error after resume. Subsequent observations read the running stream. The startup packets and the earliest calibration features were unavailable.

Both feature journals ended early with host error 6 (device not configured). They remain separate. The first interruption coincided with loss of the USB reference microphone. The available evidence does not identify the cause. The diagnostic image ran at 115200 baud. The build used the toolchain and SDK described under [optional C5 diagnostic report](#optional-c5-diagnostic-report), with `--ram --microphone --audio-model "$NEW_MODEL_DIR/weights.h" --shadow-report`. The ELF SHA-256 was `efa4c7dca85e7f90f8521919e2b21379d52da9876782e28c092f2bd54fd24838`.

| Separate journal | Device sequence | Windows | Uptime span | Matched scores | Largest absolute MSE difference | New late counts between reports |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Initial aligned stream | 136–5724 | 5,589 | 358.585 s | 87/87 | 0.0004832 | 1 |
| Later attachment | 6149–6532 | 384 | 24.577 s | 6/6 | 0.0004478 | 0 |

The boot calibration summary after window 499 reported 466 of 468 accepted, two outliers, mean −51.21 dBFS and standard deviation 1.92 dB. The regular rule reported 364 calibrating and 5,225 normal windows in the first journal, then 384 normal in the second. No physical LED observation was required to compute these counts. Neither journal contained a sequence gap, boot, clipping or reported overrun. There is no coverage claim across the break.

Reported lifetime maxima were 12,848 µs for analysis, 19 µs for inference, 226 µs for feature formatting, 33,179 µs for feature transmission and 66,055 µs for the full loop against a 64,172.46 µs period. These maxima need not coincide. The new late count spans sequences 480–543, which include the calibration summary. The later attachment already reported that count at its first sample. Timing attribution remains unresolved.

The [offline checks](C5_AUDIO_PLAN.md#proposed-ten-minute-bench-check) returned review for both journals. The updated CLI flags incomplete capture, short duration and timing. Host C/Python replay agreed on all 5,589 and 384 vectors with maximum absolute differences below 0.000002. Only the 93 sampled scores above were directly compared to STM32 output. The model was trained earlier in the same print. The result supports implementation feasibility only. No detection threshold, fault accuracy or ten-minute reliability claim follows. No raw audio was saved.

## Diagnostic transport candidate

The build above with the bounded sort from `eab6603` and the new `--shadow-fast` switch linked at 26,360 bytes of code and 35,016 bytes of RAM. It has **not** been loaded. The observed calibration feature and summary re-encode to 381 and 228 compact bytes including newlines. Their estimated combined 8N1 wire time is 52.86 ms at 115200 and 26.43 ms at 230400. Those estimates exclude all other work. The driver and physical link still need measurement.

Two fresh fast builds produced identical binary images. Reconfiguring one directory without the switch reproduced the previous 115200 bounded-sort SRAM binary byte for byte. The Python helper and direct CMake validation both rejected fast mode without diagnostic reports. The native and ASan/UBSan commands below passed 21/21 each. A virtual-terminal regression checks rate restoration and simultaneous read and cleanup failure. The first test compared all terminal flags and encountered a macOS PTY flag change. The test now checks both speeds and canonical and echo modes. A separate accelerated PTY replay using the C report fixture and 9,600 synthetic windows yielded 150 matches. Altering the summary to indicate a disconnect or a different count produced review in each case. This checks host logic only.

## Candidate for reducing the calibration peak

The final calibration window computes the median and median absolute deviation using two sorts. The new candidate changes both scratch-array passes from insertion sort to in-place heapsort. It keeps accepted values in acquisition order for the statistical fit. The linked diagnostic SRAM image built with `--ram --microphone --audio-model "$NEW_MODEL_DIR/weights.h" --shadow-report` in a fresh directory used 26,208 bytes of code and 35,016 bytes of linked RAM, an increase of 96 bytes of code over the preceding diagnostic build. This candidate was cross-compiled only.

With the tool versions and host build commands below, the native and ASan/UBSan suites each passed 21/21. The additional test compares the full detector against an independent qsort reference for all 512 positive candidate counts and six value patterns, including repeated, ordered, noisy and outlier inputs. A private host-only cross-check also matched the previous result on seven disjoint 468-window feature excerpts. Those excerpts came from one job and include complete portions of interrupted journals. This is a numerical regression check only. Actual timing on the MCU and coincidences between calibration and control transmissions still need a separate trial.

## Optional C5 diagnostic report

With Arm GNU 14.3.Rel1, GCC 14.3.1, and STM32CubeC5 2.1.0 at `abeee83eb7181ce278c65681196ede45c930a7ec`, the [bench build](C5_AUDIO_PLAN.md#proposed-ten-minute-bench-check) linked at 26,112 bytes of ROM and 35,016 bytes of RAM with a local 12 → 6 → 12 model. Repeating that build with `--ram` in a separate directory linked within its 64 KiB code region and 192 KiB data region. These are linker sizes. The ordinary microphone and model-only binaries matched their previous builds byte for byte. The helper rejected reports without a model and model use with raw mode. The linker emitted the usual nosys warnings.

With Python 3.12.8 and CTest 4.1.2, both host builds passed 20/20. The sanitizer build instruments the native C targets.

```sh
for d in build/github-check-native build/github-check-san
do
    .venv/bin/cmake --build "$d"
    .venv/bin/ctest --test-dir "$d" --output-on-failure
done
node --check host/openfault/web/app.js
```

The C fixture covers counter wrap in interval subtraction, peak accumulation, score quantization, skipped scores, invalid scores and short buffers. The Python integration test reads the C wire output, checks matching features, injects missing and corrupt records, and checks reboot and timing review paths. An additional synthetic 9,600-window run compared 150 sampled scores. A 161-window synthetic replay displayed the sampled window separately from the LED state in the local dashboard. The audit returned review for an older short private journal without diagnostic reports. Neither the fixture timings nor the synthetic scores represent hardware measurements. No firmware load, device reset or model-based detection trial was performed.

## C5 feature reconstruction feasibility

Following the [single-microphone build and replay procedure](C5_AUDIO_PLAN.md), Arm GNU 14.3.Rel1 and the pinned STM32CubeC5 2.1.0 sources produced the following normal-mode images. Linker usage is for this build, including reserved sections. It is not a runtime stack high-water measurement.

| Image | Flash bytes | Linked RAM bytes |
| --- | ---: | ---: |
| Regular microphone | 24,152 | 34,984 |
| Optional local shadow model | 25,368 | 34,992 |
| Difference | +1,216 | +8 |

The default binary still matched the pre-pilot SHA-256. The shadow ELF retained the scoring function and 744-byte coefficient table. Compiler stack usage for the scoring function was 136 bytes, separate from static storage. Both links emitted the expected nosys warnings for missing system calls. The build helper rejected raw mode combined with the model. Native and ASan/UBSan CTest runs passed 18/18 with the commands below. The standalone host C/Python replay passed with 1e-5 absolute and relative tolerance on a single private feature journal. An initial exact-equality unit assertion differed by about 1.2e-6 on the host. The revised test allows normal float rounding. No target writes, device timing or model-based alarm behavior were tested.

## Offline printer and segment tools

After adding the offline printer snapshot and ten-second segment tools, rebuilt both host directories and ran the same CTest commands below. Native and sanitizer suites each passed 16/16. The new Python test exercises synthetic full snapshots, range checks, partial time coverage, separated printing anchors, uniform and narrow-band level shifts and transient isolation. Real microphone features with sparse UI points also produced a local manifest via the command in [Print context](PRINT_CONTEXT.md). No network transport, independent condition labels or board deployment were tested here.

## Host acoustic context comparison

With Python 3.12.8 and CTest 4.1.2, rebuilt both host directories using `.venv/bin/cmake --build build/github-check-native` and the corresponding `build/github-check-san` directory, then reran the CTest commands below. Both passed 15/15. The Python phase test contains seven cases for past-only timing, gaps, invalid levels, sparse calibration, abstention, a shared-scale alternative and end-to-end CSV replay. The sanitizer build instruments the native C code. The Python tests run with the host interpreter. A private same-session smoke test generated profiles and comparisons from recorded feature summaries. These checks establish behavior of the host tools only. There is no measured fault-detection rate or deployment of this change.

## Expected LED display for normal v2 microphone telemetry

Offline host checks ran with Python 3.12.8, CTest 4.1.2 and Node.js 24.24.0. Both suites passed 14/14, including 30 cases in the host v2 test. The new tests cover freshness, discontinuation, calibration reset and rejection, source restrictions and replay. A JavaScript smoke test with simulated server responses checked that a dropped connection clears the lamps and current metrics. A loopback browser replay of a local microphone journal showed the red replay indication alongside the missing-baseline warning. After the server stopped, the browser cleared the estimate. A late dashboard poll initially rewrote a completed summary during temporary directory removal. After the fix, eight HTTP reads left the finalized file timestamp unchanged and the temporary session closed cleanly. These checks cover the host display and file handling. Physical LED readback and a fresh connected-board trial remain unverified.

```sh
.venv/bin/ctest --test-dir build/github-check-native --output-on-failure
.venv/bin/ctest --test-dir build/github-check-san --output-on-failure
node --check host/openfault/web/app.js
```

## Pre-pilot reproducibility check

Fresh builds using the commands in the December 16 section with output directories `build/github-check-native`, `build/github-check-san` and `build/github-check-normal` passed the native and ASan/UBSan suites (14/14 each) and JavaScript syntax check. The normal microphone binary matched the earlier candidate SHA-256 `0b28f8e6447a2f3ffc443b6269ac73275baac45167e5461cbe1bcbd02bc75105`. No board operation was part of this check.

This source snapshot omits probe serial numbers, local recordings, firmware readbacks and raw bench journals. Identifiers in earlier log entries refer to local development commits. The lab retains those originals separately. The historical programming commands below are records of past work, with the probe identifier replaced by a placeholder.

## December 16, 2026 — Calibration stability candidate and P1S pilot

**Software only.** The last confirmed board installation is the December 2 normal v2 image. No device, printer, serial connection, audio capture, reset, memory write or protection change was involved in this work. [External P1S protocol](P1S_QUICKSTART.md) is ready for a first trial. The pilot needs only the NUCLEO-C5A3ZG and ICS-43434. The earlier fan and raw experiments remain separate.

### Observed problem and candidate decision

All ten completed real microphone calibrations in the two December 2 acceptance directories and the Stage B deployment journals had `valid=true`. The 1 s on / 2 s off tone retained 463 of 468 windows. Its reported 7.18 dB sample standard deviation implied an entry distance of 43.08 dB at the default factor of six. A high retention fraction alone did not exclude a mixture of levels.

The candidate checks the retained sample standard deviation after the existing retention and no-signal guards. **Above 3.00 dB** it reports `unstable_baseline`, suppresses scoring and waits for B1. Equality passes. The original scatter, exclusion counts, thresholds and per-window schema are preserved. With the current score settings this limits accepted entry distances to 18 dB. The provisional cutoff separates the broadest mixed fits from the available ambient fits in this development sample. It was chosen after inspecting the data. Sensitivity and rejection rates on independent prints are unknown.

### Feature replay

Each replay used 32 settling and 468 collection windows in sequence. The host passed the saved centi-dBFS and clipping values through the actual shared C detector. Each of the ten retained counts matched the original. All ten deviations rounded to the recorded centi-dB value. Input precision and MCU floating-point behavior can affect borderline cases. Six ambient or quiet attempts and one intermittent tapping attempt passed. Both tones and sustained tapping failed. Two journals had no complete summary and contributed no attempt. The earlier interrupted synthetic transport run is outside this sample.

| December 2 source | Retained / 468 | Recorded std, dB | Replay std, dB | Candidate |
| --- | ---: | ---: | ---: | --- |
| Stage B initial boot | 436 | 2.58 | 2.5816 | Accept |
| Physical, awaiting power | 451 | 2.40 | 2.4010 | Accept |
| Physical, black RESET | 464 | 2.25 | 2.2535 | Accept |
| Physical, software reset | 462 | 1.60 | 1.5960 | Accept |
| B1 quiet | 466 | 2.06 | 2.0593 | Accept |
| B1 sustained tapping | 464 | 4.66 | 4.6562 | Reject |
| B1 tapping bursts | 435 | 2.33 | 2.3259 | Accept |
| Tone 1 s on / 2 s off | 463 | 7.18 | 7.1769 | Reject |
| Tone 2 s on / 3 s off | 462 | 3.12 | 3.1242 | Reject |
| Power-up C, second attempt | 430 | 2.40 | 2.3968 | Accept |

### Checks and provenance

Base `441a5460221b897d9756d34ca45ce5393d5dee25` plus working changes. AppleClang 21.0.0.21000401, CMake 4.1.2, Ninja 1.13.0, Python 3.12.8. Run from repository root with the local venv active. Equivalent commands are shown below. CMake was given the absolute paths to the venv Ninja and Python executables.

```sh
cmake -S . -B build/p1s-host -G Ninja
cmake -S . -B build/p1s-san -G Ninja "-DCMAKE_C_FLAGS=-fsanitize=address,undefined -fno-omit-frame-pointer"
cmake --build build/p1s-host
cmake --build build/p1s-san
ctest --test-dir build/p1s-host --output-on-failure
ctest --test-dir build/p1s-san --output-on-failure
python tools/build_stm32.py --build build/p1s-normal --microphone
node --check host/openfault/web/app.js
# zsh recursive glob, local evidence only
python tools/audit_calibration.py --driver build/p1s-host/replay_calibration \
  outputs/*_acceptance_20261202_01/**/events.jsonl outputs/v2_stage_b_20261202_01/**/events.jsonl
```

- Native and ASan/UBSan CTest each passed **14/14**. Tests cover the exact boundary, invalid configuration, no-signal precedence, sustained suppression, retry, typed summaries, printer metadata, scene exclusion and discontinuous replay. The two replay drivers gave identical reports. Local derivatives are in `outputs/p1s_20261216/` as `input-sha256.json` and `calibrations.json`.
- Node 24.24.0 syntax check and a simulated DOM check exercised missing summary, legacy rejection, MCU rejection, replay, reset and accepted states. No browser layout or physical USB test was performed. The host checks a rounded summary and keeps the firmware verdict separate. An earlier broad fit cannot qualify a labeled printer scene after a later successful retry.
- Arm GNU 14.3.1 and the pinned STM32CubeC5 2.1.0 SDK built `build/p1s-normal/openfault.elf` with microphone ON and RAM execution, raw and spike OFF. ELF SHA-256 `2997fcb61312e3aa181deadcbcce6d044319cd2bc691754cff2538cb4954aae8`. BIN SHA-256 `0b28f8e6447a2f3ffc443b6269ac73275baac45167e5461cbe1bcbd02bc75105`. Text/data/BSS 24,056 / 96 / 34,888 bytes. File-backed load range `0x08000000..0x08005E57` (24,152 bytes, pages 0–2, 424 bytes spare). The bare-metal link reported nosys syscall stub warnings. No HAL, pin, clock or transport changes were made. This build has no deployment approval.

**Still open** — Independent P1S same-phase repeatability, actual LED rejection and B1 retry, finalization timing and data continuity on the candidate, and labeled detection performance. Passing a fit does not rule out transient contamination, a consistently wrong phase or slow drift. No fault diagnosis follows from this replay.

## December 2, 2026 — C power-up reset flags: minimum acceptance passed on attempt 2

**C passed the handoff minimum on the second attempt:** one complete normal microphone-v2 boot with power-on/POR plus PIN flags, followed by more than 30 seconds of continuous features. Two manual power-cycle attempts were performed. **Attempt 1 remains incomplete**, with both boot events and its lack of features preserved separately; this is not two clean replications. The maintainer explicitly requested C after the earlier B-phase stop. Branch/HEAD remain `feat/board-mvp` / `441a5460221b897d9756d34ca45ce5393d5dee25`; the earlier uncommitted validation update was retained.

| Attempt | Complete boots / raw reset flags | Features | Host / device feature span, s | Result |
| --- | --- | ---: | --- | --- |
| 1 | Two: `201326592 = 0x0C000000`, then `67108864 = 0x04000000` | 0 | Not available | **INCOMPLETE.** A second boot arrived before any features; the strict single-boot trial stopped. |
| 2 | One: `201326592 = 0x0C000000` | 547, seq 0–546 | **35.038104 / 35.037** | **PASS for C minimum.** Zero sequence gaps, overruns or clipped samples; eight health records; observer exit 0. |

### Flag interpretation and operator chronology

The official [ST RM0522 Rev 1, section 9.3.4, printed page 253](https://www.st.com/resource/en/reference_manual/rm0522-stm32c5-series-armbased-32bit-mcus-stmicroelectronics.pdf#page=253) shows both POR and PIN flags set after power-on. The [RCC_RSR definitions, printed page 321](https://www.st.com/resource/en/reference_manual/rm0522-stm32c5-series-armbased-32bit-mcus-stmicroelectronics.pdf#page=321) name bit 27 `BORRSTF` but define it as the POR reset flag; bit 26 is `PINRSTF`, and bit 28 is `SFTRSTF`. Thus **0x0C000000 records POR + PIN**, while **0x04000000 records PIN only**. The local pinned `stm32c5a3xx.h` definitions agree. This verifies startup flag reception and interpretation, not a deliberately induced brownout or a voltage threshold.

For attempt 1, the VCP disconnected and reconnected before both boot records. The first boot arrived at **14:06:19.155998 UTC** and the PIN-only boot at **14:06:39.201271 UTC**, approximately **20.045167 s** apart. The first boot had already appeared before the explicit release instruction. The maintainer subsequently confirmed pressing RESET before USB insertion and holding it continuously until instructed to release. That discrepancy is preserved without assigning a cause; no NRST electrical measurement was made. No feature data from another attempt was spliced into this failed trial.

For attempt 2, the maintainer reported USB reinserted with RESET still held. Before the release instruction, the receive state showed the second VCP connection, no boot, no recorder error, and the port open for more than the startup-drain interval. After the instruction, a complete boot arrived at **14:10:14.854096 UTC**, followed by the sequence and spans above. Chat observations establish the reported actions; exact mechanical release timing was not independently measured. Verbatim reports, instruction-order notes and the clarification are retained in `operator-reports.jsonl`, each attempt's `interaction-order.json`, and `attempt-01-maintainer-clarification.json`.

### Executed commands, versions and closed evidence

```sh
.venv/bin/python -B /private/tmp/openfault_onsite_C_power_reset.py --attempt 1
.venv/bin/python -B /private/tmp/openfault_onsite_C_power_reset.py --attempt 2
```

Each watcher reused the receive-only `outputs/physical_acceptance_20261202_01/observe.py` against a new attempt directory. Its source SHA-256 remained `8130fe555f41c075056752edd8f09780c85f7a9b30d125c3b8ee21b1c43f70ab`. Exact child command arrays are in each `command.json`; the executed watcher and observer source copies are preserved in each directory. The VCP was selected by ST-LINK serial `STLINK_SERIAL_REDACTED` and opened read-only at **115200 8N1**, with no serial writes or DTR/RTS ioctls. All USB/RESET actions were performed by the maintainer; no programmer/debugger connection, reset command, Flash/SRAM/option-byte operation, firmware/parameter change, audio playback or raw-audio recording occurred. No commit or push.

Versions: **Python 3.12.8, pyserial 3.5, macOS 27.2.1 arm64**, saved in `environment.json`. Each observer exited **0** and closed its VCP after an atomic stop request. The first exit reflects the watcher's deliberate stop on the second boot, not a successful continuous capture. Native CTest and cross-compilation were not rerun for these observation/documentation-only steps.

Evidence: **`outputs/onsite_acceptance_20261202_01/C-power-reset/`**. `results.json` consolidates both outcomes. `attempt-01/` and `attempt-02/` retain separate original wire bytes, events, transport/control history, final state, command/log/source snapshots and audits. `reference-notes.json` records the official-source interpretation. `evidence-sha256.json` hashes the closed C evidence; the older A/B evidence and first-attempt closed hashes were independently rechecked unchanged.

### Current baseline and remaining gates

Attempt 2 also captured automatic startup calibration: **468 seen, 430 accepted, 38 outliers, zero clipped windows/samples, valid=true, reason=none**, reported mean **-73.22 dBFS**, std **2.40 dB**. This **supersedes the earlier pure-tone baseline**. It describes the startup ambient setup, with fan OFF per the last maintainer report; it is not fan-ON calibration or a fan/background comparison.

**Verified:** a complete POR+PIN boot followed by the required continuous feature exposure on attempt 2. **Design decisions:** two independent trials, strict stop on an extra boot, no merging, automatic closure after at least 35 seconds of feature span. **Estimates/limits:** declared 15957 Hz and host timestamps do not independently measure sample-clock accuracy or NRST timing; the first-trial discrepancy remains unresolved. **Pending:** A requires a guard and fixed fixture before fan ON/OFF measurements; B still lacks an actual invalid-calibration state and retry. No further physical action is running or pending automatic execution.

## December 2, 2026 — on-site pure-tone calibration attempts; stopped at two-attempt limit

**The requested invalid-calibration/retry gate was not reached.** Both authorized pure-tone patterns produced valid calibration summaries. Playback and the receive-only recorder are now stopped; no third disturbance attempt, firmware/threshold change, commit or push occurred. Starting checkout: `feat/board-mvp`, HEAD `441a5460221b897d9756d34ca45ce5393d5dee25`, clean before preparation. Scope and order came from the maintainer-invoked `outputs/handoff_20261202/codex_onsite_acceptance.md`.

| Work item | Result in this run |
| --- | --- |
| A — fan ON/OFF measurement validity | **NOT EXECUTED.** The maintainer reported no guard and the fan OFF. The handoff requires a guarded fan, so no fan-ON instruction or ABAB measurement was issued. |
| B — invalid calibration and retry | **REQUIRED FAILURE/RETRY NOT VERIFIED.** Two B1-release trials completed, but both returned `valid=true`, reason `none`. The maintainer reported blue during the second calibration and LD1 on afterward. No invalid state, red/blue alternation or retry from an actual failed state was observed. |
| C — power-up BOR/POR | **NOT EXECUTED in this earlier B phase.** This historical status is superseded by the C follow-up above. |

### Maintainer-confirmed setup and source boundaries

The maintainer reported **ROG A1425L 125, 14 cm**, rated **12 V**, supplied at **9 V**, **no guard**, fan **OFF**; voltage values are maintainer reports, not independent electrical measurements or verification of the fan's operating range. Microphone-to-fan distance was **15 cm**, outside direct airflow. The fixture was described as placed alongside; mechanical fastening and precise microphone angle were not confirmed. Air conditioner and dehumidifier were OFF, windows closed, with no speech during measurement. A six-second Mac playback check was reported audible at moderate volume, with speaker-to-microphone distance approximately **30 cm**. Exact reports are in `operator-reports.jsonl`; `session-metadata.json` separates confirmed fields and limits. Fan state is based on the maintainer's report, not inferred from firmware predictions.

The two maintainer-provided WAVs were found in `~/Downloads/` and matched the handoff copies byte for byte. Offline checks confirmed **90 s, mono PCM16, 48000 Hz**, approximately **-12.001 dBFS peak**, the requested ON/OFF cadence checked in one-second bins across all 90 seconds, approximately 1 kHz by zero crossings, and no full-scale samples. Their SHA-256 values are **`8082e86fa49d184590f9697a051841e021ec3864e538f576b822812a6d06db80`** (1/2) and **`5a9c29b088cc3e58ae19f67f41bdf50669a9735f37bea07c331227f39ddee3c7`** (2/3). These are prerecorded test stimuli, not captured microphone audio.

### Executed commands, versions and results

Receive-only capture reused the previous strict observer, with atomic control-file replacement and startup boundaries retained separately:

```sh
.venv/bin/python -B outputs/physical_acceptance_20261202_01/observe.py outputs/onsite_acceptance_20261202_01/stream-01
```

It opened the VCP selected by ST-LINK serial `STLINK_SERIAL_REDACTED`, `/dev/cu.usbmodem21202`, at **115200 8N1** with `O_RDONLY`. No serial byte writes, DTR/RTS ioctls, programmer/debugger connection, reset command, halt, programming or option-byte access occurred. Versions recorded in `preflight.json`: **Python 3.12.8, pyserial 3.5, macOS 27.2.1 arm64**. The previous documented deployed image was not reread or independently identified in this run; the received events validate as normal microphone-v2 telemetry.

The bounded six-second level check used `/usr/bin/afplay -v 0.25 -t 6` with the verified first WAV and returned **0**. Each full trial used `/usr/bin/afplay -v 0.25` with its respective WAV, without changing system volume. The orchestration commands were `.venv/bin/python -B /private/tmp/openfault_onsite_tone_attempt_01.py` and `.venv/bin/python -B /private/tmp/openfault_onsite_tone_attempt_02.py`; exact executed watcher sources are preserved as `B-tone-1s-2s-attempt-01/watcher.py` and `B-tone-2s-3s-attempt-02/watcher.py` in the evidence directory. The Mac player stopped deliberately when each summary arrived, with player return code **-15 (SIGTERM)**; this is an intentional player stop, not a capture failure. Exact player command arrays and timestamps are in each `started.json` / `result.json` and `audio-level-check-01.json`.

| Attempt / commanded cadence | Seen / accepted | Rejected outliers | Clipped windows / samples | Mean, dBFS | Std, dB | Valid / reason | B1 reset to summary, host s |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| 1: 1 s ON / 2 s OFF | 468 / 463 | 5 (1.07%) | 0 / 0 | -68.73 | 7.18 | true / none | 32.109709 |
| 2: 2 s ON / 3 s OFF | 468 / 462 | 6 (1.28%) | 0 / 0 | -74.05 | 3.12 | true / none | 32.111329 |

Each trial contains exactly **32 settling + 468 collection windows**, **500 features**, with **zero sequence gaps, overruns or clipped samples** in the audited reset-to-summary interval. Host player gain was unchanged for the second, explicitly requested trial; the maintainer was instructed to retain the reported 30 cm position, which was not independently measured. Actual second-trial LED observations were **blue after B1 release**, then **LD1 on after completion**; their precise transition times were not provided. First-trial LED observations were not reported. These observations do not establish the untriggered failure indication or a retry from failure.

The target was `valid=false`, `reason=excess_rejection`, with **accepted <351/468**. Actual accepted counts **463 and 462** are well above that boundary; rejected fractions were only **1.07% and 1.28%**. No threshold or disturbance was changed to manufacture a failure. A valid summary does not certify that a tone-contaminated baseline is representative of normal operation. **At the end of this earlier B phase, the learned baseline was from the second pulse trial. The later C startup calibration above supersedes it; a future fan test still requires its own normal fan-ON calibration.**

### Closed evidence and acceptance limits

Evidence directory: **`outputs/onsite_acceptance_20261202_01/`**. It contains `preflight.json`, `session-metadata.json`, verbatim `operator-reports.jsonl`, `tone-file-check.json`, `audio-level-check-01.json`, both attempt directories, and the consolidated `step-results.json`. `stream-01/` preserves the validated feature/control journal, original serial JSON bytes, transport/control history and final state. The closed stream has **21,699 features**, **zero sequence gaps**, **zero overruns**, and **no recorder errors**, including unlabelled setup and level-check exposure; it is not an ABAB fan dataset. The recorder exited **0** and closed the VCP after an atomic stop request. `evidence-sha256.json` hashes the evidence after closure. No microphone or loopback raw audio was recorded.

**Verified facts:** two valid summaries with the counts above, continued feature reception, and the maintainer's stated second-trial LED sequence. **Design decisions:** keep the fan OFF without a guard, use the two prescribed rhythms at unchanged host gain, and stop after the second attempt. **Estimates:** approximately 1 kHz from offline zero crossings; host elapsed times and declared sample rate do not independently measure an audio clock. **Unverified:** actual calibration-failure indication and retry, fan/background band separation, power-up BOR/POR, physical stimulus SPL and causal diagnosis of the small rejection fractions. No CTest rerun or cross-build was needed for this observation/documentation-only run. Further physical work awaits the maintainer's next decision.

## December 2, 2026 — Claude must-fix follow-up: M3 documentation

This follow-up updates only `docs/SMOOTHING_ANALYSIS.md` and this validation record on `feat/board-mvp`, baseline HEAD `677697a80c72c7d2b3d9010c604c73d02528507d`. Existing uncommitted changes are preserved. M1, M2, M4 and M5 below were already implemented and checked by Claude; this pass records their scope and inspects their existing test evidence. No device access, firmware change, cross-build, commit or push occurred.

### Previously completed corrections and corresponding checks

| Review item | Correction already present | Corresponding check |
| --- | --- | --- |
| M1 — WAV finalization errors | `host/openfault/wav.py` attempts all close/finalization steps and retains the first exception. `host/openfault/raw.py` records `wav_finalize_error`, invalidates completion/integrity/evaluation and still attempts `session.json`; an existing capture error remains primary. A session-file write failure is attached to the primary error rather than hidden. | CTest `wav_recovery`: `WavRecoveryTests.test_close_preserves_first_error_and_still_closes_file`. CTest `host_v2`: `V2Tests.test_wav_close_error_preserves_original_error_and_session` and `V2Tests.test_close_failure_after_clean_eof_is_persisted_and_raised`. |
| M2 — short WAV writes | The writer uses a buffered file, flushes each audio frame and checks the physical extent against `44 + expected_payload_bytes`. A short/misaligned write stops the writer and prevents further frame appends. | CTest `wav_recovery`: `WavRecoveryTests.test_short_write_aborts_before_another_frame_can_be_appended` and `WavRecoveryTests.test_lengths_visible_before_close`. |
| M4 — unknown calibration validity | `audio_integrity_valid` is separate from `baseline_valid`; `valid_for_evaluation` requires `baseline_valid is True`. An unknown or failed baseline does not become evaluation-valid even when audio transport completes. | CTest `host_v2`: `V2Tests.test_audio_integrity_is_separate_from_known_baseline`, covering unknown, failed and valid baselines. |
| M5 — historical v1 recovery wording | README explains that LD1 recovery means the score fell below the old rule, with the recovery-period level approximately **+16 dB** above calibration and the upward threshold approximately **+23 dB**; this does not establish an acoustic return to baseline. | Manual inspection of the README status paragraph and the existing v1 audit interpretation. No dedicated automated documentation test; CTest success is not evidence for this wording. |

Recorded host verification from the already completed correction run:

```sh
.venv/bin/ctest --test-dir build/host-v2 --output-on-failure -V
.venv/bin/ctest --test-dir build/sanitize-v2 --output-on-failure -V
```

Both recorded commands returned **0**, with **native CTest 12/12 PASS** and **ASan/UBSan CTest 12/12 PASS**. Exact command arrays and return codes: `outputs/claude_mustfix_20261202_01/test-commands.json`. Full evidence: `outputs/claude_mustfix_20261202_01/host-v2-ctest.log` and `outputs/claude_mustfix_20261202_01/sanitize-v2-ctest.log`. The sanitizer build cache includes `-fsanitize=address,undefined -fno-omit-frame-pointer`.

The 12 CTest suites are `core`, `acoustic`, `calibration_failure_retry`, `clipped_anomaly_entry`, `no_signal_guard`, `raw_frames`, `synthetic_json`, `offline_pipeline`, `host_v2`, `spike_acceptance`, `wav_recovery` and `offline_smoothing`. The logs record **25 Python cases in host_v2**, **9 in wav_recovery** and **6 in offline_smoothing**. This pass read the logs and test definitions; it did **not rerun CTest**. These are host checks, not cross-compilation or hardware acceptance.

### M3 — long-record cross-check and sensitivity limit

Source: `outputs/claude_mustfix_20261202_01/smoothing-crosscheck.json`; recorded analysis invocation and return code **0**: `analysis-command.json` in the same directory. This documentation pass reran that offline analyzer against the recorded files into a temporary output and verified that the complete result matched the supplied JSON. Input hashes also matched, including closed `stream-03/events.jsonl` SHA-256 **`8a811792e5963054f39020018c1f2169d2b89de42817d795f48d7efc2902e683`**. The existing CTest `offline_smoothing` regression `SmoothingTests.test_crosscheck_keeps_calibration_center_and_counts_outside_time` checks the frozen-center/time-occupancy semantics on synthetic input; the recorded-data numbers below come from the JSON cross-check.

Compare the `stability_30min` phase's causal one-second-smoothed values with each calibration's frozen, separately refitted `mean +/- 6 * max(sample std, 0.5 dB)` band. No band is recentered on the stability record. After warmup, **28,037 eligible output windows / 1799.203359 s** form the denominator, distinct from **1800.068251 s** of host span. The numerator sums `1024/sample_rate_hz` for each output window strictly outside the full-precision band. All predicted states remain included, with zero sequence-gap boundaries.

| Recorded calibration | MCU reported mean, dBFS | Smoothed fit mean, dBFS | Hypothetical entry offset, dB | Frozen band, dBFS | Outside time, s | Outside time, % |
| --- | ---: | ---: | ---: | --- | ---: | ---: |
| Stage B initial boot | -70.67 | -70.0810 | ±12.18 | -82.2646 to -57.8974 | 0.642 | 0.0357 |
| Controlled HotPlug/SWrst boot | -70.40 | -70.4662 | ±3.88 | -74.3433 to -66.5890 | 1423.538 | 79.1 |
| Quiet B1 | -74.04 | -74.0056 | ±4.00 | -78.0076 to -70.0037 | 271.193 | 15.1 |
| Continuous desk tapping during calibration | -70.29 | -70.0661 | ±4.27 | -74.3385 to -65.7938 | 1424.115 | 79.2 |
| Two-second quiet / one-second tapping pattern | -73.79 | -72.3605 | ±11.44 | -83.8053 to -60.9158 | 1.155 | 0.0642 |

The **30 full host-minute smoothed means** range from **-78.3070 to -73.2658 dBFS** (**5.0412 dB** span, approximately **-78.31 to -73.27 dBFS**); the final partial minute is excluded. The day's five **MCU-reported calibration means** range from **-74.04 to -70.29 dBFS** (**3.75 dB** span), distinct from the refitted smoothed means shown above. The thirty-minute mean, **-75.9484 dBFS raw / -75.9487 dBFS smoothed**, is lower than all reported and refitted calibration means.

**Long-duration drift and differences between calibrations limit sensitivity here, rather than single-window noise. A 30-second calibration plus one-second smoothing does not support approximately 4 dB sensitivity.** The approximately 4 dB bands have **79.1%, 15.1% and 79.2%** outside-time occupancy despite their smaller short-calibration standard deviations. **Fan/fixture state was unconfirmed during the thirty minutes**, so the cause of the lower mean and level variation is unresolved. Pointwise occupancy does not replay entry/recovery persistence and must not be called a false-positive rate or detection accuracy.

See [SMOOTHING_ANALYSIS.md](SMOOTHING_ANALYSIS.md) for the complete interpretation. No smoothing parameter was adopted. Power-up BOR/POR, actual calibration-failure LEDs/retry, fan controls and raw ABA remain outside this documentation pass. Work stops here for the maintainer's next decision.

## December 2, 2026 — on-site observations, WAV recovery and offline smoothing

The maintainer authorized ordered on-site power/reset/B1/calibration tests and a 30-minute fixed-fixture listen, then reported leaving and requested continued fixes. **Firmware and the deployed image remain unchanged; no commit or push. Overall physical acceptance is still partial:** the USB power-up boot flags were not captured, and neither tapping attempt produced an invalid calibration/red-blue failure state. Those items must not be marked passed from native tests or from a later valid calibration.

### Physical observations and reset-cause contrast

| Ordered step | Recorded evidence / result |
| --- | --- |
| USB unplug/replug | An early set of maintainer actions occurred before logger readiness and is not counted as acceptance evidence. The repeated unplug/replug was observed as VCP disconnect/reconnect, followed by feature seq 0, uptime 568 ms. Its received bytes contain **no boot event**; **BOR/POR is unverified**. USB enumeration/CDC timing is a plausible explanation for missing the header, not an instrumented diagnosis. |
| Black RESET button | Maintainer reported pressing the black RESET once with USB connected; recorded boot **`0x04000000`**, **PIN only**. Matches the requested hardware-reset check. |
| CubeProgrammer `-rst` | The first HotPlug/SWrst command returned 0 but its boot was missed because of a host recorder failure. After correction, one bounded repeat recorded **`0x14000000` = SFTRST + PIN**. Exact serial, **`mode=HOTPLUG reset=SWrst -rst -run`**; no programming/option operation. |
| Quiet B1 calibration and LEDs | Recorded B1-release event, **32 settling + 468 collection windows**, approximately **32.110 s** reset-event-to-summary host time. **466 accepted / 2 outliers**, std **2.06 dB**, valid. Maintainer observed **blue during calibration, green on completion**. |
| Continuous gentle desk tapping | B1 calibration **464 accepted / 4 outliers**, std **4.66 dB**, valid; maintainer reported green. **Did not trigger calibration failure**. |
| Two seconds quiet / one second tapping | B1 calibration **435 accepted / 33 outliers**, std **2.33 dB**, valid; maintainer again reported green. **Did not trigger calibration failure**. Red/blue alternation and retry from an actual failed state remain unverified. |
| Thirty-minute stability | **Continuity criteria passed.** Closed `stream-03` phase `stability_30min`: **28,052 features, seq 5965–34016**, **1800.068251 s host / 1800.051 s device span**, **438 health records**, zero boots, B1 resets, missing sequences, overruns or clipped samples. Uses the last valid burst-tapping baseline; fixture/fan condition was not confirmed by the absent maintainer. |

The calibration guard rejects more than 25% unusable windows (for 468 seen, fewer than 351 accepted), or a no-signal baseline. Both physical tapping attempts retained far more than 351, so green is consistent with the current implemented criterion. Continuous disturbance can broaden a learned baseline instead of becoming a rejected outlier; these attempts do not establish contamination robustness. No thresholds/firmware were changed to manufacture a failure. B1 recalibration from an existing valid state works; retry from an invalid state is still a separate pending gate.

The reset contrast resolves the earlier PIN-only report at the configuration level. The pinned [STM32CubeProgrammer 2.24.0 documentation](https://dev.st.com/stm32cube-docs/prog/2.24.0/en/docs/markup/CubeProg_Command_Lines.html) specifies **HWrst for UR**, with HWrst driving NRST; SWrst requests a Cortex system reset, while HotPlug attaches without a connection reset. The old `UR reset=HWrst -rst` yielded PIN only; the controlled `HOTPLUG reset=SWrst -rst` yielded an SFTRST bit. The generic CLI phrase “Software reset is performed” alone does not establish the selected electrical reset mode. The additional PIN bit is recorded as observed; its internal propagation was not electrically measured.

For a future power-up capture, a proposed procedure is to hold RESET through USB insertion, wait for VCP/listener readiness, then release RESET. It may preserve POR/BOR alongside PIN while delaying firmware transmission until capture is ready. **Not performed or verified**; it requires the maintainer on site. No firmware field/delay was added to work around USB enumeration.

### Host capture failures and corrected recording boundary

`outputs/physical_acceptance_20261202_01/` preserves every attempt. The first observer stopped when it read a transient empty `control.json` during a non-atomic host update. This was a host orchestration defect; atomic replacement and defensive control-file reads corrected it. The separate `stream-02` recovery attempt stopped strictly on mixed stale/invalid UART bytes after reset; it was not silently repaired or merged into a passing capture. `stream-03` preserves a bounded one-second attach drain in its wire journal, accepts complete live telemetry, and preserves explicitly labelled reset/pre-boot boundaries. Interior invalid data after alignment stops strict acceptance. No incoming serial bytes were transmitted by these recorders; they are feature-only.

The completed 30-minute interval is separately labelled in `stream-03`, not a concatenation of failed attempts or earlier physical actions. The watchdog reached **1800.004252 s with 28,051 frames** and requested closure; one further complete frame arrived during automatic shutdown, giving the full closed-record counts above. Both scopes are preserved in `stability-result.json` and `stability-closed-record.json`; no frame was deleted to make them match. The final event-journal SHA-256 is **`8a811792e5963054f39020018c1f2169d2b89de42817d795f48d7efc2902e683`**. Observer and watchdog exited 0, and the serial port was closed automatically.

Predictions included **two anomaly episodes, 36 windows total**, with onsets **10:25:38.915614 UTC** (17 windows) and **10:25:52.776780 UTC** (19 windows), approximately **1.091 s / 1.219 s** by window duration. Both recovered. These are unlabelled acoustic warnings, not diagnosed faults or established false positives. There is no confirmed fan/fixture scene label for this unattended interval and no per-hour alert-rate extrapolation. Evidence includes unedited wire bytes, event/transport journals, control history, operator reports, reset logs, `recorder-failure.json`, `calibration-audit.json`, `acceptance-summary.json`, and the watchdog/closed-record results. Expected operator resets are outside the stability interval.

### Timing correction and the 115200 constraint

The previous 66 ms interpretation is corrected: it is the **one-off calibration-finalization path**, which performs the robust fit and sends an additional calibration summary; the **observed steady-path budget is 38 ms**. Original health at processed windows **64, 128, 192, 256, 320, 384 and 448** is 38 ms. The lifetime maximum first becomes **66 ms at 512**, the interval containing calibration completion at seq 499; 576 still reports the same historical maximum. **A cumulative maximum remaining 66 does not mean subsequent windows each take 66 ms.** This attribution follows the observed transition and the once-per-calibration code path; health is not a per-window trace and cannot independently count every peak or establish the exact post-finalization steady maximum.

Exact compact feature lines in that capture are **370–381 bytes**, median **377**. At configured **115200 8N1**, their serialization estimate is **32.12–33.07 ms**, median **32.73 ms**, supporting **UART approximately 33 ms** within the 38 ms ordinary path. The extra calibration summary is 229 bytes, approximately 19.88 ms. These UART values come from byte counts and configured baud, not logic-analyzer measurement. Evidence: `timing-audit.json`; foreground duration excludes ISR cost and the later health transmission.

**At 115200 baud, do not add feature fields.** Any expansion requires a separate bandwidth decision and acceptance. This is also recorded in TELEMETRY.md. No feature schema or firmware was expanded by the host fixes.

### WAV interruption fix and copy-only spike repair

After the M2 correction recorded above, the host writer uses buffered PCM output with an explicit flush and physical-size check after every complete frame, updates lengths at each checkpoint, and on finalization derives RIFF/data lengths from physical bytes rather than potentially interrupted Python counters. CLI SIGTERM and Ctrl-C unwind capture cleanup; the dashboard also receives the termination guard. A complete checkpoint survives an abrupt process exit; SIGKILL/power loss in the middle of a file operation cannot be guaranteed atomic. Error/incomplete pairing remains invalid for evaluation. The WAV can have a physically complete orphan audio window after interruption; `wav_sample_frames` is recorded separately and does not fabricate a paired feature.

Executed:

```sh
.venv/bin/python tools/repair_wav.py \
  --input outputs/spike_sram_20261202_01/capture/audio.wav \
  --output outputs/wav_repair_20261202_01/spike-repaired.wav \
  --report outputs/wav_repair_20261202_01/header-repair.json
```

Independent reader/pattern verification passed: **9128 full windows, 9,347,072 PCM24 samples, 28,041,216 payload bytes**, zero pattern mismatches, no partial window, payload bit-identical. Repaired file SHA-256 **`621bd138b359ad594d5fee3615a2ebf8dad1767875fe7eb9680ff806350a9648`**. Original WAV SHA-256 remains **`9579f3cb4562598f7e2eb6f4e2032b3f23770b9b4aeb39adb8a560a196d5e87d`**; original/header/session absence unchanged. The WAV reader duration is **585.766247 s** at declared 15957 Hz, distinct from synthetic device pacing. The journal's 9129th pair has no persisted PCM window; repair cannot recover it. **`valid_for_evaluation=false` remains unchanged.** Reports are in `outputs/wav_repair_20261202_01/`.

Native CTest **12/12 PASS**, ASan/UBSan **12/12 PASS**, including **seven WAV interruption/recovery tests** and **five offline-smoothing tests**, plus the existing v2/safety/transport suites. Tests cover SIGTERM, SIGINT, abrupt checkpoint exit, payload/counter interruption, source-preserving repair and partial-sample refusal. The raw-dashboard worker additionally refuses to convert a SIGTERM-induced stop after a complete pair into a valid clean EOF; its regression is in the v2 suite. Exact build/CTest commands and logs are in `host-checks-final/`, with the final signal-worker regression rerun in `host-checks-termination/`; earlier intermediate checks are retained separately. These are host checks, not a new firmware build, raw microphone run or ABA acceptance.

### One-second smoothing replay — analysis only

[SMOOTHING_ANALYSIS.md](SMOOTHING_ANALYSIS.md) records the causal exact-one-second dB method and reusable `tools/analyze_smoothing.py`. All complete calibration replays use exactly 468 collection samples and the same robust-fit/0.5 dB floor/6-sigma rule. Initial results: original std **2.58 → 2.031 dB**, hypothetical entry offset **±15.48 → ±12.18 dB**; quiet B1 **2.06 → 0.667 dB**, **±12.36 → ±4.00 dB**; continuous tapping **4.66 → 0.712 dB**, **±27.96 → ±4.27 dB**; intermittent tapping **2.33 → 1.907 dB**, **±13.98 → ±11.44 dB**. The corrected immutable-input result is `smoothing-initial-02.json`.

After recorder closure, the full stability phase was replayed separately in `smoothing-final-stability.json`: **28,052 raw values**, **28,037 smoothed values** after one-second warmup; descriptive sample std **2.809 → 1.975 dB**, corresponding offsets **±16.85 → ±11.85 dB** if that entire unlabelled interval were fitted. This is **not** a new calibration: the installed baseline stayed at the prior reported std **2.33 dB / ±13.98 dB**. All predicted states, including the two warnings, remain in the descriptive analysis. A smaller std does not certify a normal baseline; smoothed values overlap and response-time/sensitivity changes remain untested. **No firmware change or parameter adoption.**

**Work stopped after these authorized checks. No commit, push, new flash or further device operation.** Physical acceptance remains incomplete for power-up BOR/POR and actual calibration-failure LEDs/retry. Fan controls and the first raw ABA remain separate future operations requiring their scoped approval.

## December 2, 2026 — approved Stage B normal-v2 Flash deployment and initial boot

The maintainer's latest **`核准階段 B`** superseded the preceding decline and authorized the exact [Stage B plan](V2_FLASH_PLAN.md#approval-b-exact-normal-v2-write-and-protection-restoration), including conditional scoped v1 recovery. **Normal v2 is now in Flash and running; only initial deployment/boot reception is verified.** No raw microphone image was loaded. No physical B1/LED/fixture action, power cycle, 30-minute run, fan controls or ABA was performed. No commit or push; branch remains `feat/board-mvp`, HEAD `677697a80c72c7d2b3d9010c604c73d02528507d`.

### Executed programming and protection verification

- Rehashed normal-v2 ELF **`421202f920be6f8a1c7cfe0ee480f024e1c1d074489e0100770d14aebddf4ed7`** and BIN **`bd7b4c4b54eadece53a948ddab9c01a7da836b62b77e45861220ac42927b587e`**; **24,080 load bytes**. Stage A backup and rollback fingerprints also matched. No rebuild or firmware source change occurred in this deployment.
- Official **STM32CubeProgrammer 2.24.0** reidentified probe **`STLINK_SERIAL_REDACTED`**, **NUCLEO-C5A3ZG**, device **`0x45A`**, **Rev Z**, **3.29 V**, **1 MiB**. A fresh full under-reset pre-write Flash read matched current v1 SHA-256 **`7a592984433f12fa4d211d4c804f77abc677395c6a5ab61ca330a4205acd2c42`**; all 24 actual options matched Stage A before any write.
- Executed only the approved **`WRPSGn1: 0xFFFFFFE0 → 0xFFFFFFE3`**, and verified that temporary value with every other option unchanged. Programmed the exact normal-v2 ELF with `-w ... -v`. CLI erase range was **`[0 2]`**, meaning pages **0–2 inclusive**; no mass/bank erase was used.
- Official download verification passed. Full **1,048,576-byte** readback independently matched both ELF file-backed load segments: **23,984 bytes at `0x08000000`**, **96 bytes at `0x08005DB0`**. Every byte from **`0x08006000`** onward is identical to the fresh v1 backup, including page 3. The entire expected post-program image also matched after accounting for erased-page padding. Full v2 readback SHA-256: **`bc66cfbd2e23da40531953d3b04698802d240b341b97b4192f82bf29a692e4ec`**.
- Immediately restored **`WRPSGn1=0xFFFFFFE0`**, displayed and compared **all 24 actual option fields**: zero differences from preflight, including `WRPSGn2`, HDP, RDP, BOOT_LOCK, BOOTADD and SWAP_BANK. All four preflight/unprotect/program/restore commands returned 0. Independent host checks repeated the readback comparisons. **No v1 rollback was required or executed; recovery programming remains untested.**

Executed programming orchestrator (full command arrays, return codes and timestamps are saved in `execution.json`; its `finally` restoration path was prepared before the first target write):

```sh
.venv/bin/python outputs/v2_stage_b_20261202_01/execute_flash.py
```

### Reset/run and receive-only boot verification

The serial port was selected from OS USB metadata by the same exact ST-LINK serial: **`/dev/cu.usbmodem21202`**, VID/PID **`0x0483/0x3754`**. Opened at **115200**, requested RTS/DTR inactive, sent **zero serial bytes**. Normal firmware remains feature-only; static ELF/BIN inspection and the observed v2 boot both identify the raw path as disabled. No WAV/raw-audio recording was created.

1. `boot_check.py` opened the listener before the approved under-reset `-rst -run`. The CLI returned 0 and logged reset/run, but strict JSON recording stopped on a **pre-reset partial line** (`Extra data: line 1 column 4`). The failed `boot-capture/session.json`, zero-event journal, **10,854 pre-reset bytes**, **1020 post-reset bytes** and trailing bytes were retained. Pre-reset bytes include a large `0xFD` region and valid already-generated v2 features (for example seq 15494, uptime 994828 ms). These buffered bytes do not establish a fresh boot or a long continuous run. A CLI `halted` message is only a point-in-time report; post-disconnect execution was not measured by the Flash script.
2. A second reset/run and bounded receive-only boot check, within the authorized Stage B verification, used `boot_check_aligned.py`. It retained **4155 pre-reset bytes** and an explicit **189-byte pre-boot prefix** separately, accepting only a schema-valid normal-v2 boot as the session start. No byte dropping or resynchronization occurred after that boot; strict schema and continuity checks were unchanged. One final partial byte at the intentional stop was retained as a boundary, not treated as a feature.
3. Successful session **`boot-aligned-02/boot-capture/`** completed over **40.748240 s host time**: **615 feature events, seq 0–614**, **one boot**, **zero missing sequences**, **zero calibration resets**, **zero overruns** in all feature/health reports, **zero clipped samples**, and **nine health reports**. First/last feature uptime **568..39969 ms**, device span **39.401 s**. States: **500 calibrating**, **115 normal**. Automatic startup calibration saw **468 windows**, accepted **436**, rejected **32 outliers**, rejected zero clipped windows; **valid=true**, reason `none`, configured no-signal guard **-120 dBFS**. This is an uncontrolled startup baseline, not fixed-fan/B1 calibration acceptance.
4. Reported maximum foreground-plus-UART time is **66 ms**, excluding ISR cost and the subsequent health transmission. It is close to/exceeds one nominal I2S window (~64.17 ms) for at least one observed iteration; the short record reports zero overruns but does not establish timing margin or long-run continuity. The 30-minute acceptance remains pending.
5. Boot declares **v2 microphone**, sample-rate field **15957 Hz**, window **1024**, **`raw_capture=false`, `raw_bits=0`, `raw_audio_storage=false`, baud 115200**, spike false. `reset_flags=67108864` (**`0x04000000` = PIN/NRST**), using [pinned official DFP reset-bit definitions](https://github.com/STMicroelectronics/stm32c5xx-dfp/blob/a5f65bc64535cfa723e9d25f58d7ce23d0937aed/Include/stm32c5a3xx.h) and HAL2 2.1.0. The command's connection explicitly uses `reset=HWrst`, while its CLI log labels `-rst` as a software reset; **a software-only reset flag and power-cycle cause were not independently verified**. Do not promote this to full reset-cause acceptance or diagnose the discrepancy without a controlled test. No further reset was issued to force a preferred flag.

Executed boot helpers (the first is deliberately retained as failed evidence):

```sh
.venv/bin/python outputs/v2_stage_b_20261202_01/boot_check.py
.venv/bin/python outputs/v2_stage_b_20261202_01/boot_check_aligned.py
```

Evidence is local/ignored **`outputs/v2_stage_b_20261202_01/`**: latest authorization and preceding decline, raw CLI logs, before/after images, `execution.json`, `receipt.json`, both boot attempts and serial boundary bytes, `boot-measurements.json`. Initial deployment and feature reception passed; the failed first listener was not deleted or relabeled as passing.

**Not executed / fresh scoped approval and maintainer operation required:** controlled physical power/reset-cause confirmation, B1-release settling and LED timing, deliberate failed-calibration/LED/retry behavior, fixed-fixture 30-minute continuity, fan-off/on twelve-band differences, any raw microphone image load and labeled ABA/WAV comparison. Native safety tests and this valid automatic calibration do not substitute for those physical acceptance steps. No further device access is left running by the host tools.

## December 2, 2026 — approved Stage A device preflight completed

Historical Stage A result, before the later Stage B above. The maintainer explicitly replied **`核准階段 A`** after reviewing [V2_FLASH_PLAN.md](V2_FLASH_PLAN.md). Executed only its reset/halt, exact-target identification, option reads, two full Flash reads and host-only rollback preparation. **No Flash/SRAM programming, erase, option-byte/WRP/HDP write, serial opening, run/resume, commit or push occurred within Stage A. Stage B had not yet been authorized at that point.**

Verified with official **STM32CubeProgrammer 2.24.0**: probe **`STLINK_SERIAL_REDACTED`**, **NUCLEO-C5A3ZG**, device **`0x45A`**, **Rev Z**, **3.29 V**, **1 MiB Flash**. Connected **SWD under hardware reset**, explicitly halted the core, then read option bytes. Requested SWD 4000 kHz; the CLI reported actual 3300 kHz. Fresh measured values:

| Field | Actual Stage A value | Stage B proposal only |
| --- | --- | --- |
| `WRPSGn1` | `0xFFFFFFE0` | Temporarily `0xFFFFFFE3`, then restore `0xFFFFFFE0` |
| `WRPSGn2` | `0xFFFFFFFF` | Unchanged |
| `HDP1_STRT` / `HDP1_END` | `0x0` / `0xB` | Unchanged |
| `HDP2_STRT` / `HDP2_END` | `0x1` / `0x0` | Unchanged |
| `RDP_level` | `0xED` (Level 0) | Unchanged |
| `BOOT_LOCK` / `BOOTADD` | `0xB4` / `0x80000` | Unchanged |
| `SWAP_BANK` | `0x0` | Unchanged |

Preflight and both backup connections yielded **24 identical actual option fields**, with no changes. The historical 26-entry parser also counted log metadata `Bank` and `Address`; the present comparison excludes those labels while preserving every actual field and all original logs. The protection values happen to match the historical snapshot, but were independently measured this time. The proposed `WRPSGn1 | 0x3` is based on these reads, not a universal setting; see the pinned [RM0522 Rev 1 table 29 reference in the plan](V2_FLASH_PLAN.md#approval-a-device-preflight-and-backup-only).

Both full under-reset reads returned **1,048,576 bytes**, **byte-identical** to each other and to the preserved current-v1 snapshot. Full SHA-256: **`7a592984433f12fa4d211d4c804f77abc677395c6a5ab61ca330a4205acd2c42`**. Vectors are plausible: SP **`0x200055D0`**, reset **`0x08000A61`**. This establishes stored v1 identity and full-byte visibility; it is not a new runtime/serial observation. Backups are retained as host read-only files.

Prepared host-only rollback file **`outputs/v2_stage_a_20261202_01/v1-rollback-pages-0-2.bin`**, **24,576 bytes**, SHA-256 **`3664c82bbd77aff2c9859d26ac9c5ac8771d16e2ba7109bbfc778a37ea5a0c77`**. It exactly matches the first `0x6000` bytes of both fresh full reads and the preserved v1 backup. **Rollback programming remains untested.** Normal-v2 ELF/BIN were rehashed before/after these reads and still match the frozen identities below: ELF **`421202f920be6f8a1c7cfe0ee480f024e1c1d074489e0100770d14aebddf4ed7`**, BIN **`bd7b4c4b54eadece53a948ddab9c01a7da836b62b77e45861220ac42927b587e`**, 24,080 load bytes ending at `0x08005E10` exclusive.

Executed device command structure (the exact expanded backup commands and return codes are recorded in `readbacks/backup-commands.json`):

```sh
.tools/STM32CubeProgrammer/STM32CubeProgrammer.app/Contents/Resources/bin/STM32_Programmer_CLI \
  -c port=SWD sn="$STLINK_SERIAL" mode=UR reset=HWrst freq=4000 \
  -log outputs/v2_stage_a_20261202_01/preflight-authorized.log -halt -ob displ -score
.venv/bin/python outputs/v2_stage_a_20261202_01/read_backups.py
```

The read script invokes the same exact-target under-reset connection twice, each with `-halt -ob displ -u 0x08000000 0x100000 ASCII_RELATIVE_OUTPUT -score`. All successful commands returned 0; raw read logs contain `Data read successfully` and **`Core is halted`**. No run/resume was sent; that is the last programmer-observed status, not an observation of post-disconnect execution.

Two setup failures were retained: the first sandbox invocation could not see the probe; its approved outside-sandbox retry succeeded. An absolute output path containing Chinese characters was rejected by the CLI before connection, so it produced no backup; the revised ASCII relative-path script succeeded. Do not discard these failures or reuse non-ASCII CLI file arguments.

Evidence: ignored **`outputs/v2_stage_a_20261202_01/`** contains authorization, unedited preflight/backup logs, both full backups, actual options and three-snapshot comparison, host rollback image, `receipt.json` and **`stage-b-proposal.json`**. The latter prepares commands only; none of its WRP/program/reset-run commands has executed. The precise next proposal is **normal-v2 pages 0–2**, **`WRPSGn1: 0xFFFFFFE0 → 0xFFFFFFE3 → 0xFFFFFFE0`**, full readback/ELF verification, unchanged bytes from **`0x08006000`**, restoration of every saved option field, then specifically approved reset/run and receive-only v2 boot verification; scoped v1 rollback is available for inclusion in that approval. WRP grouping also unlocks page 3 temporarily, but page 3 is not in the erase/write set. Physical LED/B1, calibration retry, stability, fan controls and ABA remain **not executed**.

## December 2, 2026 — verified spike handoff, corrected analysis and v2 builds

**Offline handoff disposition (before the later approved Stage A above):** synthetic transport capability is established on the preserved prefix, but the spike did not close cleanly: **`valid_for_evaluation=false`**. Per maintainer decision, **do not repeat the spike; retain PCM24 at 921600 baud**. v1 return was completed separately by Claude after the maintainer physically replugged USB. The three source fixes were cross-compiled into the v2 images below. **That offline follow-up contacted no device:** no serial opening, probe connection, reset, Flash/SRAM/protection write, commit or push. Branch remained `feat/board-mvp`, HEAD `677697a80c72c7d2b3d9010c604c73d02528507d`; existing unrelated worktree changes were preserved.

### Recorded facts independently checked from existing local files

- Frozen spike ELF `build/v2-spike-ram/openfault.elf` still hashes to **`40ab30c80d7f428ad8bc311165d852d047e1308320e66d5402bd37ef9b9522e7`**. The SRAM receipt records verified SRAM loading and no Flash write. Rehashing its 1 MiB installed-v1 backup gives **`7a592984433f12fa4d211d4c804f77abc677395c6a5ab61ca330a4205acd2c42`**, matching the December 1 post-flash record. This is a historical readback check, not a fresh device read.
- `outputs/spike_sram_20261202_01/execution.json` remains at `capturing_605_seconds`, with staging return code 0 and error null. The capture directory has **no `session.json`**; `capture.log` is empty. Last persisted feature has host elapsed **603.646769 s**, versus the requested 605 s capture. **Termination cause is unknown.** Termination of the recorder with the Codex session is the maintainer's hypothesis, not an established cause. The last persisted timestamp is not proof of the exact process termination time.
- `capture/events.jsonl` contains one raw-v2 synthetic boot, **9129 feature rows, seq 0–9128**, one successful calibration summary, no sequence gap, reset or error event; all reported overruns are zero. The recorder checks raw frame CRC/format/pattern and audio/feature pairing before progressing; the journal supports **9129 recorder-validated pairs before interruption**. No CRC/framing error was recorded before that point. Original wire headers/CRCs were not retained, so independent CRC replay and final zero error counters cannot be reconstructed from the journal/WAV. Do not fabricate them in a replacement session file.
- Feature uptime is **44..593363 ms**, a **593.319 s** device span. All **9128** adjacent intervals are accounted for: **9125 × 65 ms**, **one 64 ms** initial interval, then one **73/57 ms** pair at seq 498→499→500. The latter totals 130 ms, with phase recovering from +7 ms to -1 ms; final phase is -1 ms, with no accumulated lag. The handoff's 65/57/73 list omitted the initial 64 ms interval; this is an evidence correction, not another capture.
- Calibration accepted **468/468**, rejecting zero clipped/outlier windows; `valid=true`. Mean device interval is **64.999890447 ms**. First-to-last host feature exposure is **593.223222 s**, distinct from total host elapsed: the raw boot was first journaled at **10.423144 s** after startup. The recorder's timed 605 s interval starts at raw boot, not listener creation.
- **Persistence limit discovered during this audit:** physical WAV payload has **28,041,216 bytes = 9128 complete PCM24 windows**, all matching the deterministic sample pattern, with no trailing partial window. Its stale data-length field declares only **3072 bytes**. Thus the journal's 9129 validated pairs are not 9129 recoverable on-disk PCM windows; one final window is absent from persisted audio. Buffer loss on abrupt termination is consistent with this observation, but was not instrumented. Original files and header were left unchanged.
- `outputs/v1_return_check_20261202/` is complete: **10.005060 s**, **156 v1 microphone features**, seq **102–257**, zero gaps and three health records, each **`overruns=0`, `process_ms_max=16`**. The maintainer reports physically unplugging/replugging USB, then **Claude** ran `monitor.py` receive-only for 10 s, with no device programming. Actor/physical-action attribution comes from this handoff; the recorded counts/health were independently recomputed. No new device operation was performed by Codex in this follow-up. This reception completes the final return-to-v1 step of the previously approved SRAM workflow; it is not a rollback-flashing test or a captured v1 boot-header test.

### Corrected criterion and post-hoc result

The old **64.2 ms synthetic cadence / 9427-frame target was an incorrect criterion proposed by Claude**, not a firmware implementation defect. `main.c` uses `HAL_Delay(64-elapsed)` on the synthetic path. The pinned official HAL2 source (`stm32c5xx_drivers/hal/stm32c5xx_hal.c`, commit `9cc83edc954b163ab86bf7e2f16a5356c2d38680`, `HAL_Delay`) adds one tick to guarantee its delay; the measured synthetic path is 65 ms. See [the official source](https://github.com/STMicroelectronics/stm32c5xx-drivers/blob/9cc83edc954b163ab86bf7e2f16a5356c2d38680/hal/stm32c5xx_hal.c).

The corrected [checker](../tools/check_spike.py) and [raw-capture contract](RAW_CAPTURE.md#corrected-spike-acceptance--december-2-2026) require stable **65 ms**, allowing isolated timestamp excursions that recover on the next pair, with no cumulative lag. Frame count uses **device span / 65 ms + one endpoint frame**, with one-frame rounding tolerance. The explicit engineering interpretation is ±1 ms phase for tick quantization, and larger isolated excursions must return to it on the following pair. This is a **post-hoc rule correction**, not a pre-registered performance result. Real microphone raw capture instead follows I2S (`1024/15957`, approximately **64.17 ms**) and independently requires **overrun=0**, integrity and WAV/MCU consistency.

Executed, offline only (expected exit **2**):

```sh
.venv/bin/python tools/check_spike.py \
  --session outputs/spike_sram_20261202_01/capture --post-hoc \
  --metadata outputs/spike_sram_20261202_01/metadata.json \
  --elf build/v2-spike-ram/openfault.elf \
  --expected-elf-sha256 40ab30c80d7f428ad8bc311165d852d047e1308320e66d5402bd37ef9b9522e7 \
  --out outputs/v2_handoff_20261202_01/spike-post-hoc-02.json
```

**Post-hoc result:** `cadence_passed=true`; device-span expected count **9129**, observed journal pairs **9129**. **Overall `passed=false`, `valid_for_evaluation=false`**: incomplete closure, missing final integrity counters and <600 s measured host exposure. **Counterfactual:** had the original nominal 605 s post-boot run continued at this cadence, with zero integrity/overrun errors and clean final file/metadata closure, it would meet the revised transport gate. Merely writing final metadata for the existing 593.223 s prefix would still fail the duration gate and would not recover the missing PCM window. The unrecorded remainder is not treated as measured data. No rerun is planned.

Evidence: `outputs/v2_handoff_20261202_01/spike-post-hoc-02.json` includes original input SHA-256 values and the persistence/CRC limits; `v1-return-audit.json` includes recomputed v1 counts/health and backup identity. All original capture and return-check files remain unchanged. These local outputs are ignored and are not published datasets.

### Newly executed v2 cross-builds and software checks

Built from the current source containing calibration-failure retry, clipped-window warning evidence and the `no_signal` guard, into **new directories**, leaving the frozen spike and v1 images unchanged:

```sh
.venv/bin/python tools/build_stm32.py --build build/v2-20261202-mic-flash --microphone --fresh
.venv/bin/python tools/build_stm32.py --build build/v2-20261202-raw-mic-flash --microphone --raw-capture --fresh
.venv/bin/python tools/build_stm32.py --build build/v2-20261202-raw-mic-ram --microphone --raw-capture --ram --fresh
.venv/bin/cmake --build build/host-v2
.venv/bin/ctest --test-dir build/host-v2 --output-on-failure -V
.venv/bin/cmake --build build/sanitize-v2
.venv/bin/ctest --test-dir build/sanitize-v2 --output-on-failure -V
```

All three cross-builds **PASS**. Tools verified locally: **Arm GCC 14.3.1 / 14.3.Rel1, CMake 4.1.2, Ninja 1.13.0, Python 3.12.8, Apple Clang 21.0.0**; SDK **STM32CubeC5 2.1.0** and all three dependency revisions match the enforced CMake pins. Native CTest **10/10 PASS**, ASan/UBSan CTest **10/10 PASS**, including the three detector-safety cases and **seven** revised spike-check cases. The sanitizer flags were checked in its cache. No physical acceptance is implied by these software checks.

Cross-link logs retain the `nosys.specs` warnings for unimplemented `_close`, `_lseek`, `_read` and `_write`; these were not hidden or called warning-free builds. Application telemetry uses direct HAL UART transmission rather than those OS/file I/O stubs. Their presence does not constitute a physical runtime check.

| Image directory under `build/` | ELF SHA-256 | ELF file bytes | BIN / load bytes | text / data / bss bytes |
| --- | --- | ---: | ---: | --- |
| `v2-20261202-mic-flash` | `421202f920be6f8a1c7cfe0ee480f024e1c1d074489e0100770d14aebddf4ed7` | 1,395,752 | 24,080 | 23,984 / 96 / 34,880 |
| `v2-20261202-raw-mic-flash` | `a0fd9b3092ba06442f6fee90fc954e24278f0973eb1efdeb292eb893714afc4a` | 1,407,460 | 24,752 | 24,656 / 96 / 37,976 |
| `v2-20261202-raw-mic-ram` | `cc175e4083a421ba60f87d5091b642b74404e2b723afd406a45b34ede24f45b9` | 1,407,460 | 24,752 | 24,656 / 96 / 37,976 |

`arm-none-eabi-nm` and BIN inspection confirm **no raw transmit symbols or `OFR2` signature in the normal image**, while both raw microphone candidates contain them and no synthetic spike function. The offline SRAM parser accepts the raw microphone SRAM ELF (two file-backed segments, SP `0x200194B8`, PC `0x20000DD5`); it made no probe connection. File-backed normal Flash range ends at **`0x08005E10` exclusive**, requiring only pages **0–2**. The raw Flash candidate reaches page 3 and is not interchangeable with the normal-image plan.

Build commands/logs, source hashes, tool versions, symbol/size logs, BIN hashes and load segments are in ignored `outputs/v2_handoff_20261202_01/`. [V2_FLASH_PLAN.md](V2_FLASH_PLAN.md) contains the concrete fingerprints, fresh under-reset backup/protection preflight, necessary-page write/readback/protection restoration and current-v1 rollback method. **Current WRP/HDP has not been re-read.** The old December 1 WRP constants must not be reused as universal settings.

**Not executed / approval and maintainer operation required:** device preflight, normal-v2 Flash deployment, reset-cause observation, B1 settling/calibration/LD3 and failed-calibration retry, 30-minute stability, fan-off/on twelve-band differences, experimental microphone load and the first labeled PCM24 ABA/WAV comparison. Planned order is normal-v2 deployment/acceptance, fan controls, then a separately approved raw microphone ABA. There is no authorized device operation pending execution in this turn.

## December 2, 2026 — maintainer follow-up and frozen-image approval history

The maintainer authorized a **specific** SRAM-only sequence using ELF SHA-256 `2d5b24a65fa0449e77aad6f93626da6461bc758273b3d357d88377c387985309`: reset/halt, back up current Flash, write/read-back/run only SRAM, record 921600 for about 605 s, then reset to installed v1 and confirm reception. Flash, option-byte, WRP and HDP writes were expressly prohibited.

The pre-execution hash check instead found `40ab30c80d7f428ad8bc311165d852d047e1308320e66d5402bd37ef9b9522e7`, the existing image built after the exact int64 DC-sum correction. **All device operations were held and matching replacement approval requested.** No reset/halt, backup, SRAM write/run, return reset or raw capture was executed under the mismatched approval. The maintainer later approved the exact current `40ab30...` digest for the same scope; its separate execution record is under `outputs/spike_sram_20261202_01/` and is reported independently. The frozen ELF was not rebuilt during source follow-up; repeated SHA-256 reads remained identical. The earlier cross-build/memory table below describes that frozen candidate, not the newly revised source.

Authorized independent source changes:

- Calibration rejection no longer halts firmware or host recording. A failed attempt emits one invalid summary, keeps acquisition/features running, alternates red/blue with green off, and accepts B1-release retry. Native `calibration_failure_retry` exercises continued updates and successful reset/retry. Physical LED/B1 behavior is untested.
- High-score clipped windows now count toward entry evidence; clipping remains in telemetry and cannot cause recovery. Native `clipped_anomaly_entry` covers entry with clipped windows and recovery only after valid evidence.
- Calibration below -120 dBFS fails with reason `no_signal`. The value is a conservative engineering margin below the official ICS-43434 low-power typical noise specification, with A-weight/reference limitations documented in [ACOUSTIC_MVP.md](ACOUSTIC_MVP.md#source-follow-up-no-signal-calibration-guard). Native `no_signal_guard` covers zero/reporting-floor input, below/boundary guard and retry. It does not claim a measured noise floor.

**Historical criterion, superseded by the handoff correction above:** the initial spike script required 9427 frames ±1%, 64.2 ms mean cadence ±1%, individual 63–66 ms intervals and 600–611.05 s exposure. The synthetic cadence/frame target was incorrect (Claude's proposed criterion), not an implementation error. The current script uses 65 ms and device-time volume. The frozen header has no timestamp; pairing uses feature uptime. Synthetic spike contains **no I2S ISR load**; real microphone raw sessions independently require overrun=0.

Native follow-up evidence lives in `outputs/source_followup_20261202_01/`: native and ASan/UBSan CTest logs, command records and the frozen-image hash/source snapshot. No new target images were built for the three source fixes, and no follow-up hardware acceptance is claimed. Executed `.venv/bin/cmake --build build/host-v2`, `.venv/bin/cmake --build build/sanitize-v2`, and `.venv/bin/ctest --test-dir build/{host-v2,sanitize-v2} --output-on-failure -V` as separate commands: **native 10/10 PASS and ASan/UBSan 10/10 PASS**, including three separate C safety cases, 19 legacy Python cases, 21 v2 host cases and four spike-acceptance cases. Tools remain Clang 21.0.0, Python 3.12.8 and CMake 4.1.2.

## December 2, 2026 — acoustic v2 software preparation (hardware gates pending)

Historical preparation snapshot, before the later approved SRAM execution and handoff above. Initial check: branch `feat/board-mvp`, HEAD `677697a80c72c7d2b3d9010c604c73d02528507d`, clean worktree. This preparation increment changed local source only; no target image load, reset or protection change occurred during that increment. Results below retain its original scope; consult the newest section for current disposition.

### Historical data: independently recomputed offline

Executed:

```sh
.venv/bin/python tools/audit_baseline.py \
  --input outputs/mic_fan_baseline_01/events.jsonl --out outputs/baseline_audit_v2_02
```

Evidence: `outputs/baseline_audit_v2_02/audit.json` and `replay/session.json`. Input SHA-256: `fb4f37e2827d2f8267718af09ec31f5dc2c76be239a16b5fee5f5d56c7c26a25`. The audit validates and replays all **9311 features, 150 controls, six boots and one B1 reset**, with zero missing sequences. The post-B1 data contain 6479 windows (32 calibrating, 6044 normal, 403 anomaly).

| Offline recomputation from truncated v1 RMS | Result |
| --- | --- |
| Calibration mean / sample standard deviation | 0.0021875 / 0.0027990494 FS |
| Linear-score denominator | max(std, 0.005) = 0.005 FS |
| Approximate upward trigger | mean + 6×0.005 = 0.0321875 FS |
| Trigger ratio / level increase | 14.7143×; 20 log10(0.0321875/0.0021875) = +23.3548 dB |
| Calibration histogram (`rms_milli`: windows) | 1:21, 2:3, 3:2, 4:4, 5:1, 16:1 |
| Normal windows at least 5× reconstructed mean | 2727 / 6044 |
| Smallest observed anomaly `rms_milli` | 32 |
| Final 160 windows | All normal; RMS 4–64/1000; median 14/1000 |
| Final median above reconstructed baseline | 20 log10(0.014/0.0021875) = +16.1236 dB |
| Final `rms_milli` ≥32 / longest run | 9 / 1 |
| Final stored score ≥6 / longest run | 8 / 1 |
| Maximum downward score, at zero RMS | mean/0.005 = 0.4375; cannot reach 6 |

**Discrepancy with the initial handoff:** it reported 18/32 calibration windows at 1, final median approximately 13 and six final windows ≥32. The complete current file instead gives **21, 14 and 9**. No original data were changed. Earlier approximately +15 dB wording is replaced by this full-file +16.12 dB reconstruction. The physical “LD1 recovery” observation has no instrumented action boundary; the final 160-window slice is a stated analysis convention.

These values use integers truncated by v1 firmware, not original samples or exact MCU baseline floats. A stored value of 32 cannot establish the exact original RMS threshold crossing. The score fields show only isolated high-score windows, consistent with the three-window entry rule. LD1 means below the old state rule, not a return to the calibrated acoustic condition. V2's gain-free dBFS is not directly comparable with v1's gain-8 amplitude without accounting for preprocessing.

### Executed native and target checks

Tool versions: Apple Clang **21.0.0** (`clang-2100.4.1.1`), Python **3.12.8**, CMake **4.1.2**, Ninja **1.13.0.git.kitware.jobserver-pipe-1**, Arm GNU **14.3.Rel1 / GCC 14.3.1**, pySerial **3.5**. The local pinned CubeC5 **2.1.0** checkout and its three dependency revisions were verified by CMake. New RCC/UART names were checked in the actual pinned headers/source and [RM0522 Rev 1](https://www.st.com/resource/en/reference_manual/rm0522-stm32c5-series-armbased-32bit-mcus-stmicroelectronics.pdf#page=253); details are in [ACOUSTIC_MVP.md](ACOUSTIC_MVP.md).

```sh
.venv/bin/cmake -S . -B build/host-v2 -G Ninja -DCMAKE_BUILD_TYPE=Debug \
  -DCMAKE_MAKE_PROGRAM="$PWD/.venv/bin/ninja"
.venv/bin/cmake --build build/host-v2
.venv/bin/ctest --test-dir build/host-v2 --output-on-failure -V
.venv/bin/cmake -S . -B build/sanitize-v2 -G Ninja -DCMAKE_BUILD_TYPE=Debug \
  -DCMAKE_MAKE_PROGRAM="$PWD/.venv/bin/ninja" \
  '-DCMAKE_C_FLAGS=-fsanitize=address,undefined -fno-omit-frame-pointer'
.venv/bin/cmake --build build/sanitize-v2
.venv/bin/ctest --test-dir build/sanitize-v2 --output-on-failure -V
.venv/bin/python tools/build_stm32.py --build build/v2-synthetic
.venv/bin/python tools/build_stm32.py --build build/v2-mic --microphone
.venv/bin/python tools/build_stm32.py --build build/v2-mic-ram --microphone --ram
.venv/bin/python tools/build_stm32.py --build build/v2-raw --microphone --raw-capture
.venv/bin/python tools/build_stm32.py --build build/v2-spike --raw-capture --raw-spike
.venv/bin/python tools/build_stm32.py --build build/v2-spike-ram --raw-capture --raw-spike --ram
```

- Native CTest **PASS 6/6**, including **19 existing host integration tests and 19 v2 tests**. ASan/UBSan also **PASS 6/6**, including the same integration cases with instrumented C binaries. Coverage includes low-level 24-bit sign/alignment, quiet dB precision, FFT/band normalization, robust clipping/transient exclusion, contaminated calibration failure, upward/downward score and recovery hysteresis, strict schemas, C/Python CRC agreement, corruption/gap rejection, PCM24/PCM16 WAV comparison, one-clock markers, raw-journal replay, explicit event review and the retained linear rule. This is constructed input, not measured acoustic performance.
- The DC mean now accumulates exact signed samples in int64 before normalization. A native regression resolves half-LSB AC above a large DC offset (~-144.49 dBFS), preventing float accumulation drift from being mistaken for quiet energy. This remains a numerical test, not a measured mic-noise floor.
- A persistent **synthetic-only** 650-window raw/WAV comparison passed with maximum RMS/band error about 0.00497 dB: `outputs/software_v2_01/synthetic_capture/` and `synthetic_comparison/comparison.json`. It is not an acoustic/serial/ABA session.
- All three existing STM32 targets and three experimental variants produce ELF/BIN/MAP. Evidence: `outputs/software_v2_01/commands.json`, per-command logs, `final-commands.json`, `*-final.log`, `images.json`, `*-size.txt`, `*-symbols.txt`, and the source hash snapshot. The source worktree is not a new committed firmware release; preserve its snapshot with candidate ELFs.
- Normal synthetic/microphone Flash/microphone SRAM symbol tables contain no `of_raw_audio`, `of_raw_json` or spike sample function; their BIN files contain no `OFR2` signature. Experimental images do contain the framed path. No audio path is linked into normal firmware. This static check does not replace a physical port inspection after deployment.
- The persistent synthetic-only WAV comparison in `outputs/software_v2_01/synthetic_comparison_final/comparison.json` passed for 650 windows, with maximum RMS/band error 0.004970 dB, one-bin frequency agreement and exact PCM24 clipping counts. It is not real VCP or microphone evidence.
- The SRAM image parser accepted `build/v2-spike-ram/openfault.elf` (two load segments; SP `0x20016498`, PC `0x20000d15`) and refused the Flash-linked spike ELF. **No probe connection or SRAM write** was performed by that parser check.
- Existing newlib nosys `_read/_write/_close/_lseek` linker warnings remain. Application telemetry uses HAL UART, not those stubs; warnings are not treated as hardware validation.

| Target | Text | Initialized data | BSS including reserved stack/heap | Code allocation | RAM allocation |
| --- | ---: | ---: | ---: | ---: | ---: |
| Synthetic normal | 22,272 | 96 | 22,560 | 22,368 | 22,656 |
| Microphone normal Flash | 23,664 | 96 | 34,880 | 23,760 | 34,976 |
| Microphone normal SRAM | 23,664 | 96 | 34,880 | 23,760 | 34,976 |
| Microphone raw candidate | 24,344 | 96 | 37,976 | 24,440 | 38,072 |
| Synthetic raw spike Flash / SRAM | 22,912 | 96 | 25,656 | 23,008 | 25,752 |

All sizes are **bytes and linker allocations**, including 4 KiB reserved stack and 512-byte heap, not runtime high-water or timing measurements. Four int32 microphone buffers cost 16,384 bytes, FFT workspace 8,192 bytes, and calibration arrays 4,096 bytes. The normal microphone RAM increase versus historical 21,968 bytes is 13,008 bytes. SRAM images reserve a 64 KiB code region and 192 KiB data region. Linker maps are under each corresponding `build/v2-*/openfault.map`.

### Executed USB reception and local dashboard checks

The maintainer requested a connection check. Read-only USB enumeration and `pyocd list` found STLINK-V3 and the explicit port `/dev/cu.usbmodem21202`. No debugger attach/reset or write was used. A three-second **existing-v1** listener recorded **46 features**, zero sequence gaps and a health event reporting zero overruns, configured 15957 Hz and maximum foreground-plus-UART time 17 ms. Evidence: `outputs/connection_check_20261202/`.

```sh
.venv/bin/python tools/monitor.py --port /dev/cu.usbmodem21202 --source microphone \
  --session-id connection_check_20261202 --seconds 3 --out outputs/connection_check_20261202
python3 -m venv build/clean-venv
build/clean-venv/bin/python tools/live.py \
  --input outputs/connection_check_20261202/events.jsonl --source microphone \
  --out outputs/live_replay_clean_02 --speed 30 --http-port 8765
.venv/bin/python tests/smoke_usb.py --port /dev/cu.usbmodem21202 --out outputs/live_usb_http_02
```

- Clean venv replay starts without installed third-party packages; its API reports all **46** replayed features and zero gaps. Evidence: `outputs/live_replay_clean_02/session.json`.
- Eight-second live USB/HTTP smoke check: **123 features**, zero missing sequences, zero overruns/clips, zero observed boot/B1 events. The HTML, JS and CSS returned HTTP 200. Token-authenticated marker start/end requests were stored in the same journal. Evidence: `outputs/live_usb_http_02/http-smoke.json`, `events.jsonl`, `session.json`. Markers are named `software_api_check`, expressly **not physical experiment labels**; fixture metadata were not collected. Initial/final serial boundary bytes (2486 / 32) are reported separately; the interior validated sequence has no gap. This is not a lossless capture from MCU boot.
- **Later continuity check FAIL:** `outputs/live_usb_http_03/` contains 131 features but a single 473,646-window sequence gap. `continuity-review.json` preserves the before/after records: the first seven old records arrived as a burst within ~0.14 ms; the gap's device uptime advance was 30,394,244 ms while host arrival advanced only 51.233 ms. The following 124 records were contiguous. **Inference:** stale VCP/OS buffering on reopening after the port was closed is more consistent with this pattern than 473,646 samples being lost during the eight-second observation; this cause is not independently proven. No reset, write or protection action occurred. The original `http-smoke.json` has `complete=true` because it reached its endpoint; that flag was not a lossless acceptance check. It is expressly superseded as a pass by `continuity-review.json` status `FAIL_CONTINUITY`. The smoke tool now requires zero gaps/overruns for `passed=true`; the model separately exposes `capture_healthy`, and the view warns/breaks its plots at gaps. This failure is retained, not trimmed into a passing session.
- Experimental serial startup now retains all pre-boot bytes separately in `startup_prefix.bin` with counts/hash in `startup.json`, and waits for a CRC-valid v2 raw boot at JSON sequence 0. The timed raw interval begins at that boot, with strict no-resynchronization framing afterward. Constructed tests cover an old-JSON prefix followed by raw boot/audio/features. This is software preparation; it has not yet been exercised on a real raw VCP session.
- JavaScript syntax compiled successfully using the available Node REPL `vm.Script`. The shell has no `node` binary. This is syntax checking, not execution in a browser.
- **Browser visual/hotkey QA NOT EXECUTED:** the in-app browser reported “The browser access host is unavailable.” HTTP/API success is not a claim that plotted appearance or physical keyboard interaction was visually accepted.
- Initial sandbox attempts failed for SDK DNS, USB serial configuration and loopback binding; authorized retries succeeded. The failed first smoke/replay output folders were retained and are not counted as passes. One early native CMake attempt used a relative Ninja path and failed; the absolute path above succeeded. A later direct cross-build invocation omitted the Arm bin PATH and failed at the objcopy post-step; the log is retained as `outputs/software_v2_01/build_synthetic-env-failure.log`. Rebuilding with `tools/build_stm32.py`, which supplies PATH, succeeded for every candidate. No failed attempt is presented as a completed measurement.

### Design choices and still-unexecuted gates

**Design choices:** 24-bit unamplified features; -160 dBFS reporting floor; 12 bands from 60–7500 Hz; 32 settling + 468 collection windows; median/MAD outlier rejection with a 1.5 dB floor; fail if >25% rejected; configurable std floor 0.5 dB, entry 6/3 windows and recovery 3/8 windows. Bands do not affect state. PCM24 at 921600 is only a transport candidate. These values are not fitted sensitivity/accuracy results.

**Estimates:** theoretical payload/baud budgets and the possible higher-rate microphone cost are documented in [RAW_CAPTURE.md](RAW_CAPTURE.md) and [ACOUSTIC_MVP.md](ACOUSTIC_MVP.md). No higher-performance/rate mode was enabled.

**Not executed:** any v2 image load/flash, WRP change, reset-cause experiment, physical LD3/B1 acceptance, measured v2 processing/ISR/stack timing, ≥600 s high-baud VCP spike, fan-off/on band separation, 30-minute fixed-fixture stability, or a real labeled raw ABA. Known-tone coupling/alignment remains unresolved from the historical trial. The [protocol/checklist](EXPERIMENT_PROTOCOL.md) and private metadata templates are ready; all physical-session table entries remain pending. The retained old six pre-B1 boots remain unexplained.

Historical proposal, subsequently approved and executed as reported at the top: reset/halt, installed-Flash backup and SRAM-only staging/readback/execution of `40ab30c80d7f428ad8bc311165d852d047e1308320e66d5402bd37ef9b9522e7`, then capture and v1 return. The capture was interrupted; Claude later verified v1 reception after the maintainer's physical replug. No repeat is proposed. The runner's historically named `factory_flash.bin` contains installed v1, not a new factory image.

## December 1, 2026 — first acoustic MVP bench loop accepted

The owner confirmed normal fan operation from an independent supply, B1 calibration with **LD1**, a change to **LD2** when airflow directly hit the microphone, and recovery to **LD1** after returning the microphone to its original roughly 20 cm position outside direct airflow **without pressing B1**. This demonstrated the first warning/recovery loop. **Scope correction (December 1 offline audit): LD1 recovery only means the old score was below its decision rule. It does not establish a return to the calibrated acoustic state.** The full recording's last 160 windows have median RMS 14/1000, about +16.12 dB above the truncated calibration mean (the earlier approximately +15 dB description was an estimate). The approximate upward threshold is +23.35 dB; see the audit below. It is not a mechanical-fault diagnosis, a vibration-sensor result or a measured accuracy claim.

- Evidence is retained in `outputs/mic_fan_baseline_01/` (`events.jsonl`, fixture notes and measurement summary). The initial capture includes **six boot events before the accepted B1 calibration**; their cause is unconfirmed. No boot, error or additional calibration event occurred in the accepted post-B1 prefix. Earlier data were retained rather than merged into an uninterrupted baseline claim.
- Acceptance prefix: sequence **26–4727**, uptime **2235–303902 ms**, **4702 windows over 301.667 s** after the recorded B1 reset. It includes exactly **32 calibration windows**, 4270 normal and 400 anomaly windows, **zero missing sequences** and **zero reported overruns**. Maximum reported foreground-plus-UART time was **17 ms**. This prefix includes both the owner's variation and recovery observations; full timed capture results are recorded separately when available.
- The full **600 s** session subsequently completed: **9311 feature records**, 150 control records, six boot events and one B1 calibration reset, with **zero missing sequences** and no recorded error. After B1, **6479 windows over 415.698 s** contained 32 calibration, 6044 normal and 403 anomaly windows, with no further boot/calibration/error events and zero reported overruns. The last **160 windows** were all normal with no clipped samples. The owner was asked about the six earlier boots and answered **unsure**; their cause remains open rather than being labeled manual or spontaneous.
- Replayed all saved events through the unchanged strict recorder into `outputs/fan_event_replay_20261201_01`: **PASS**, identical 9311 feature count, six boots, one B1 reset and zero missing sequences. The final microphone build reported `ninja: no work to do`, confirming the tested ELF is current for these unchanged firmware sources. Source/ELF hashes are retained in `outputs/flash_20261201_01/source-snapshot.json`.
- Across the post-B1 variation prefix, RMS ranged **1–521/1000**, with **880 clipped samples in 53 windows**. These are mixed normal/airflow/handling conditions, not a stable normal dataset. Individual physical actions have owner-reported rather than independently instrumented boundaries. Recent data still contain occasional threshold excursions; no false-alert rate or long-term stability is established.
- Direct airflow is a nuisance input to a microphone and must be controlled in the fixture. The present RMS-only score responds to changes in captured energy; FFT frequency is reported but does not contribute to detection. This experiment verifies the warning/recovery mechanism, not mechanical specificity. For subsequent machine experiments, keep position and airflow exposure fixed and label normal/variation sessions separately.
- LD1 was physically reported during normal operation and after recovery; LD2 was reported during direct airflow. LD3's physical calibration indication has not been separately reported. Independent sampling/alignment/calibrated response, repeatable labeled fan variations, stack/ISR measurements, long-duration evaluation, vibration and Ethernet remain future gates.

## December 1, 2026 — physical USB cycle and acoustic-change response

This earlier acceptance step established physical boot and acoustic response. The owner reported completing the USB replug and speech/clap test. A read-only watcher observed the expected ST-LINK disappear and reappear, verified its USB identity and recorded a fresh session. No programming or SRAM reload occurred after reconnection.

- `outputs/mic_powercycle_01`: **1866 windows over 120 s host time**, sequence **0–1865**, device uptime **567–120245 ms**. The stream started with 32 calibration windows, then normal operation; the boot header itself was not captured. Physical disconnection/reconnection is timestamped in `outputs/flash_20261201_01/power-cycle-observation.json`. This establishes operation from installed Flash after the owner-performed USB power cycle.
- **Zero missing sequences**, **zero overruns** across 29 health records, maximum reported foreground-plus-UART time **16 ms**. Normal monitoring retained features/control records only.
- During the owner-reported speech/clap test, RMS reached **347/1000** and detector state changed between normal and anomaly, returning to normal afterward. There were **29 anomaly windows in 10 short episodes**. The individual speech/clap actions were not separately timestamped; these counts are acoustic-change response evidence, not true/false-positive metrics or fault diagnoses.
- **178 clipped samples in 9 windows** were observed. Short impulses can have a high score while state remains normal because the detector requires three consecutive high-score windows. Reassess gain using the normal fan fixture; do not infer acoustic amplitude or classification accuracy from clipped claps.
- The owner reported **LD6 green, LD4 red**, plus an independent fan supply. Per [UM3616 Rev 2, table 7](https://www.st.com/resource/en/user_manual/dm01239539.pdf#page=25), LD6 is ST-LINK power status and LD4 is ST-LINK communication status. Application indication uses LD1 green/LD2 red/LD3 blue. Their physical observation remains pending.
- Reviewed the actual generated `mx_system.c` and `mx_gpio_default.c`: system initialization does configure PA5 output for LD1; application `board_init()` configures PG1/PG2 for LD2/LD3. No LED code change was required. Software configuration is not a substitute for observed light output or PCB solder-bridge confirmation.
- Saved the complete summary, transitions and fixture limitations in `measurement-summary.json`; the flash receipt now records physical-cycle verification. **Still pending:** B1-triggered calibration, observed application LEDs, a stable guarded-fan baseline and safe acoustic variation/recovery. Independent sample-clock/alignment/frequency measurements and detection metrics remain outside this acceptance result.

A fresh feature-only listener `mic_fan_baseline_01` was started for up to 600 s. The owner was asked to run a safely fixed fan from its own supply, place the microphone about 20 cm away and out of direct airflow, press B1 after stable operation, wait quietly and report LD1/LD2/LD3. No fan-baseline pass is claimed until those actions and their records are confirmed.

## December 1, 2026 — persistent Flash deployment

This deployment record supersedes the earlier SRAM-only status below; see the later physical-cycle result above. The owner explicitly approved the scoped temporary WRP change, then requested testing. Source remains the local `feat/board-mvp` working tree based on `122bf6f`; no remote push or contest submission occurred.

- Official STM32CubeProgrammer **2.24.0** reidentified the same NUCLEO-C5A3ZG, device **0x45A**, revision **Z**, **3.29 V**. A fresh full under-reset backup again matched the preserved factory SHA-256 `808f9d63fda2a8d9622d30a925f430e65a8916b277d5ee6133887d8dee5e0032`.
- Executed the authorized temporary **`WRPSGn1: 0xFFFFFFE0 → 0xFFFFFFE3`**, programmed `build/stm32c5-mic/openfault.elf` (**17,816 bytes**, ELF SHA-256 `b7bf7ddbabe21706de96b540f8d8eeafdef5b5a1bba40818c28f753fb4991a0d`), and verified through the official CLI. Only pages **0–2** were erased. An independent comparison of the full 1 MiB readback matched every ELF load segment and confirmed every byte at/after **0x08006000** unchanged from the factory image. No mass erase was used.
- Restored **`WRPSGn1=0xFFFFFFE0`** immediately after programming. Parsed and compared all **26 displayed option fields** before/after: **no differences**, including RDP, BOOT_LOCK, BOOTADD and HDP. No key/OTP provisioning or RDP transition was performed. Full-readback SHA-256 is `7a592984433f12fa4d211d4c804f77abc677395c6a5ab61ca330a4205acd2c42`.
- Executed software reset/run from Flash. The first listener `mic_flash_boot_01` failed immediately on an oversized serial event; its failed session was preserved. A 2 s UART diagnostic retained a short `0xFD` prefix followed by valid microphone JSON. The observed prefix is consistent with serial data accumulated during programming/reset; its electrical cause was not measured. The validator was not loosened to accept it.
- The next strict capture `mic_flash_boot_02` recorded **622 windows over 40 s host time**, **zero missing sequences**, **zero overruns**, **zero clipped samples**, all normal-state events, maximum foreground-plus-UART time **16 ms**. This is running Flash capture/telemetry evidence; it does not establish labeled acoustic response or detection accuracy. Boot header was not captured by the failed first listener.
- Evidence is local/ignored: `outputs/flash_20261201_01/` contains the owner authorization, preflight/upload/program/restore/reset logs, full before/after images, option comparison and flash receipt. `outputs/mic_flash_boot_02/` holds strict events, session, boundary and measurement summaries. Factory restoration has not been exercised.
- **Pending:** observed physical USB power cycle, maintainer speech/clap response, B1/LED observation, guarded normal fan baseline and safe variation, I2S alignment/acoustic calibration and detection metrics. A read-only watcher was started for a maintainer-performed USB disconnect/reconnect and a new 120 s feature capture; no result is claimed until it completes.

Executed deployment sequence, with explicit device serial and per-step logs (the option values are specific to the measured board, not generic defaults):

```sh
STM32_Programmer_CLI -c port=SWD sn=EXACT_SERIAL mode=UR reset=HWrst freq=4000 \
  -ob WRPSGn1=0xFFFFFFE3
STM32_Programmer_CLI -c port=SWD sn=EXACT_SERIAL mode=UR reset=HWrst freq=4000 \
  -w build/stm32c5-mic/openfault.elf -v \
  -u 0x08000000 0x100000 outputs/flash_20261201_01/post-flash.bin
STM32_Programmer_CLI -c port=SWD sn=EXACT_SERIAL mode=UR reset=HWrst freq=4000 \
  -ob WRPSGn1=0xFFFFFFE0 -ob displ
STM32_Programmer_CLI -c port=SWD sn=EXACT_SERIAL mode=UR reset=HWrst freq=4000 -rst -run
python tools/monitor.py --port /dev/cu.usbmodem21202 --source microphone \
  --session-id mic_flash_boot_02 --seconds 40 --out outputs/mic_flash_boot_02
```

## December 1, 2026 — first physical microphone execution

This earlier run superseded the preparation-only status. Its execution was **volatile SRAM**; see the later Flash deployment above. The maintainer confirmed microphone wiring and reconnected CN1. Exact physical PCB revision remains unconfirmed.

- STM32CubeProgrammer **2.24.0** identified NUCLEO-C5A3ZG, Cortex-M33, device **0x45A**, revision **Z**, ST-LINK firmware **V3J17M10** and **3.29 V** target supply. A factory-data read under hardware reset confirmed **1024 KiB** Flash.
- A successful 1 MiB hot-plug upload contained zero-filled protected regions. Read-only option-byte inspection found RDP Level 0, `BOOT_LOCK=0xB4`, `WRPSGn1=0xFFFFFFE0`, `HDP1_STRT=0`, `HDP1_END=0xB`. The original image contains `Starting OEMiRoT`, consistent with a protected factory boot path. Protection rules: [ST RM0522 Rev 1, sections 6.4–6.5](https://www.st.com/resource/en/reference_manual/rm0522-stm32c5-series-armbased-32bit-mcus-stmicroelectronics.pdf#page=155).
- A second full read **under hardware reset** returned plausible original vectors (`SP=0x20022FE8`, reset `0x08003AF1`). Backup SHA-256 **808f9d63fda2a8d9622d30a925f430e65a8916b277d5ee6133887d8dee5e0032**. Evidence: ignored `outputs/bringup_20261201_01/factory-under-reset.bin`, CLI logs and receipt. Restore has not been tested. The initial hot-plug backup and first RAM-runner backup share SHA-256 `37978707c22c1d437175fcca6d7b4e7504eb0f9d1a2b3ca637efb851392059d5`; these contain HDP zeros and are not complete factory images.
- pyOCD **0.45.0** loaded and read-back verified every SRAM ELF load segment, then started the microphone firmware. UART emitted `mode=microphone`, calibration and normal states. No Flash erase/write or option-byte modification was performed.
- Physical session `outputs/mic_ram_01`: **838 feature windows** over **53.711 s** first-to-last device uptime; **zero missing sequences**, 32 calibration and 806 normal windows; **zero overruns** in 13 health records. RMS ranged **1–103 / 1000**. **One clipped sample** occurred. Maximum foreground processing plus UART time was **16 ms**; this excludes ISR CPU cost and does not measure inference latency. The 75 s host session includes time before SRAM execution began. See its local `measurement-summary.json`, `events.jsonl`, `session.json` and boundary receipt.
- Reported **15957 Hz** is register-derived, not instrument-measured. The initial room audio was uncontrolled and the fan was requested off. This demonstrates running capture/telemetry, not labeled anomaly detection or calibrated acoustic fidelity.
- Updated the RAM runner to reset-and-halt **before** identity/backup reads, record backup mode/vector plausibility and refuse SRAM execution for an unrecognized non-erased original image. The updated sequence was then executed as `outputs/ram_start_02`: plausible vectors, successful SRAM read-back, and backup SHA-256 identical to the official under-reset image (`808f9d63...e0032`). The subsequent microphone boot was recorded.
- **Pending:** labeled speech/clap response, LED/B1 observation, normal fan baseline and safe variation, persistent Flash deployment, I2S alignment/frequency calibration, instrument measurements and detection accuracy. No remote push or contest submission occurred.

The follow-up `mic_sound_check_01` session recorded **4519 windows over 300 s host time**, including one intentional SRAM reload/boot, with zero missing sequences, zero overruns, zero clipped samples and a maximum foreground time of **17 ms**. Speech/clap labels were requested but have not been confirmed by the maintainer; this is continuity evidence only.

A generated 3 s, 1 kHz WAV was played with macOS `afplay -v 0.3`, without changing system volume. Initial sandbox playback failed (`AudioQueueStart -66680`); approved playback succeeded but began after `mic_tone_check_01` had ended, making that trial invalid. The corrected `mic_tone_check_02` captured **934 windows over 60 s**, zero sequence loss and overruns. It included **61 windows during playback**, but **none** reported a dominant frequency in 970–1030 Hz; RMS median remained 2/1000 before, during and after. Speaker routing, audibility and physical acoustic coupling were not confirmed. **Known-tone response is not established**; do not treat running nonconstant features alone as proof of correct microphone alignment or acoustic fidelity. Playback receipts and feature-only analyses are retained locally.

Persistent Flash deployment was prepared as ignored `outputs/bringup_20261201_01/flash-plan.json`: the 17,816-byte image uses pages 0–2 (8 KiB/page). [RM0522 Rev 1 table 29](https://www.st.com/resource/en/reference_manual/rm0522-stm32c5xxx-series-advanced-armbased-32bit-mcus-stmicroelectronics.pdf#page=153) maps one WRP bit to two pages for C59x/5A3. The proposed temporary change is only `WRPSGn1: 0xFFFFFFE0 → 0xFFFFFFE3`, followed by page-scoped programming/read-back verification and restoration to `0xFFFFFFE0`. This option-byte command was rejected before execution by approval review because explicit owner authorization for that protection change is required. The owner was asked; the change and Flash deployment remain unexecuted. Do not retry through another interface without that authorization.

Read-only `-ob displ` under hardware reset subsequently reconfirmed original `WRPSGn1=0xFFFFFFE0`, RDP Level 0, BOOT_LOCK and HDP settings unchanged (`protection-under-reset-unchanged.log`). A direct hot-plug Flash-register read while the RAM application ran returned zero and was not used as authoritative option-byte evidence. `ram_start_03` again produced the identical complete original Flash hash and verified SRAM execution. A feature-only `mic_user_check_01` listener was then left running for up to 600 s awaiting the maintainer's speech/clap response; its final result is not yet asserted.

Device operations used an explicitly selected ST-LINK. Official CLI operations were `-c port=SWD mode=HOTPLUG` with `-r32`, `-r16`, `-ob displ` and `-u 0x08000000 0x100000`; then `-c port=SWD mode=UR reset=HWrst` with `-r32 0x08000000 0x20`, `-r32 0x08FFF800 0x10` and the full upload. The hot-plug factory-size read failed, while the under-reset read succeeded. Sandbox ST-LINK discovery and serial configuration initially failed; approved device access succeeded. No failed attempt is counted as a successful measurement.

```sh
python tools/monitor.py --port /dev/cu.usbmodem21202 --source microphone \
  --session-id mic_ram_01 --seconds 75 --out outputs/mic_ram_01
python tools/run_stm32_ram.py --elf build/stm32c5-mic-ram/openfault.elf \
  --probe EXACT_SERIAL --out outputs/ram_start_01
```

## December 1, 2026 — acoustic MVP preparation

Current work is in a local development checkout on `feat/board-mvp`, derived from `122bf6f`; the previous checkout was preserved. This section supersedes older not-implemented statements for the new code; physical acceptance remains pending.

- Maintainer confirmed receipt of NUCLEO-C5A3ZG and availability of ICS-43434 and a 9 V computer fan. Observed STLINK-V3 and `/dev/cu.usbmodem21202`; pyOCD attach identified Cortex-M33. Physical PCB revision is not confirmed.
- Native CTest PASS **3/3**, including **19 Python integration cases**. Clang ASan/UBSan also PASS **3/3**. New checks cover signed 24-bit slot conversion, ignored low byte, gain, sign, saturation, timed serial boundaries, strict capture health, raw-field rejection and overrun errors.
- Replayed 80 explicitly synthetic events through `tools/monitor.py`, observed calibration/normal/anomaly, zero missing sequences. Ignored output: `outputs/software_console_20261201`. This is not acoustic evidence.
- Cross compilation PASS: synthetic Flash target, microphone Flash target and microphone SRAM target. Microphone image text 17,720 + data 96 = **17,816 bytes**; allocated data/BSS/stack/heap RAM **21,968 bytes**. SRAM code allocation uses the first 64 KiB, with data/stack in the remaining 192 KiB. These are linker allocations, not runtime measurements.
- Tools: Apple Clang 21.0.0, Python 3.12.8, CMake 4.1.2, Ninja 1.13.0, Arm GCC 14.3.Rel1 / 14.3.1, pyOCD 0.45.0 and pinned CubeC5/HAL2/LL 2.1.0. Arm archive SHA-256 matched the published value `30f4d08b219190a37cded6aa796f4549504902c53cfc3c7e044a8490b6eba1f7`.
- Downloaded the official MacOS Arm STM32CubeProgrammer 2.24.0 and installed under ignored `.tools/STM32CubeProgrammer`; CLI `--version` confirmed **2.24.0**. Local installer ZIP SHA-256 `3ece69d09cf2d375ea6009c83de183fb6e32d252043a7183226e341ee74219f6` is an integrity record, not an independently published ST digest. No device programming or backup has run.
- RAM runner parsed the SRAM ELF and refused a Flash-linked ELF. Target backup, SRAM write/read-back and execution remain **unexecuted**.
- Reviewed CN7 and AF6 against official sources. Final wiring uses 3V3 pin 5, GND pin 19 and a separate SEL-to-GND pin 20 jumper. The SVG physical guide retains the original ST board photo and was visually inspected in the browser. A generated photo annotation was rejected as inaccurate.
- **Pending:** wiring confirmation, actual microphone execution, sample alignment, measured sample clock, capture continuity, ISR load, state LEDs/button behavior, clipping, baseline behavior and safe fan variation tests. No measured anomaly accuracy is claimed. No Flash write, remote push or contest submission occurred.

Native commands used `.venv/bin/cmake` and `.venv/bin/ctest` with `build/host` and `build/sanitize`, and the sanitizer flags below. Target builds use separate `build/stm32c5`, `build/stm32c5-mic`, and `build/stm32c5-mic-ram` directories. See [ACOUSTIC_MVP.md](ACOUSTIC_MVP.md) for the new flags and procedures. The previous checkout's read-only pinned SDK was selected with explicit `-DST_CUBE_ROOT`; no SDK source was changed. Existing newlib nosys linker warnings remain as described below.

## Historical validation — October 29, 2026

Executed on October 29, 2026, on macOS Apple Silicon. Local build/test results below do not demonstrate operation on either physical board.

| Area | Status | Evidence / limits |
| --- | --- | --- |
| Shared C signal processing | PASS, native | Silence, DC removal, 1 kHz tone, two-tone centroid, Nyquist/clipping, invalid inputs |
| RMS baseline and events | PASS, native | Calibration, variance floor and measured-variance branch, frozen baseline, debounce and recovery |
| JSON serialization | PASS, native | 80 parsed synthetic events; bounds and integer timestamp checks |
| Offline WAV pipeline | PASS, native | Shared C reader, normal-only train fit, session/device leakage checks, metrics and report |
| Event recorder | PASS, replay and virtual terminal | Source/schema/sequence/boot validation, valid-prefix preservation; no physical serial device |
| Host integration cases | PASS, 17 Python tests | Executed inside the offline_pipeline CTest target |
| Address/undefined behavior sanitizers | PASS, native | All three CTest targets with Clang ASan + UBSan |
| STM32C5 cross build | PASS | GCC 14.3.1; ST CubeC5/HAL2 2.1.0; ELF/BIN/MAP generated |
| XIAO microphone cross build | PASS | Arduino CLI 1.5.1; ESP32 core 3.3.2; XIAO_ESP32S3 with hardware CDC |
| Physical flash / boot | NOT EXECUTED | Neither target has been flashed by this work |
| Sensor acquisition and continuous timing | NOT EXECUTED | XIAO wiring follows Seeed guide; actual sample rate, overruns and timing unmeasured |
| STM32 external sensors | NOT IMPLEMENTED | Exact microphone, accelerometer and pin map still pending |
| Detection accuracy / false alarms | NOT MEASURED | No real dataset or labeled hardware sessions |
| TinyML / Ethernet | NOT IMPLEMENTED | Later increments |

## Executed native commands

```sh
cmake -S . -B build/host -G Ninja -DCMAKE_BUILD_TYPE=Debug
cmake --build build/host
ctest --test-dir build/host --output-on-failure
cmake -S . -B build/sanitize -G Ninja -DCMAKE_BUILD_TYPE=Debug \
  '-DCMAKE_C_FLAGS=-fsanitize=address,undefined -fno-omit-frame-pointer'
cmake --build build/sanitize
ctest --test-dir build/sanitize --output-on-failure
```

Both native builds now pass **3/3 CTest targets**, including **17 Python integration tests** in the offline pipeline target. Versions: Apple Clang 21.0.0, CMake 4.1.2, Ninja 1.13.1, Python 3.14.6. The synthetic integration case first reports an anomaly at sequence 50, after an amplitude step at 48; these are constructed software inputs.

## Executed STM32 commands and linked memory

```sh
python3 tools/fetch_st_sdk.py
python3 tools/build_stm32.py --fresh
```

The SDK-fetch helper was exercised against an existing pinned checkout; fresh-clone behavior follows the same Git commands but was not independently repeated end-to-end. CMake verifies the parent SDK and three dependency commit IDs.

- Flash allocation: **15,744 bytes** (text 15,648 + initialized data 96).
- RAM allocation: **15,656 bytes**, including the 4 KiB reserved stack and 512-byte heap.
- These are linker allocations, not measured stack/heap high-water marks or CPU load.
- Newlib `nosys` emits linker warnings for unimplemented file I/O stubs (`_read`, `_write`, `_close`, `_lseek`). The application sends telemetry directly through HAL UART and does not use file I/O; hardware execution is still required to verify startup/runtime behavior.
- ST-generated initialization is reused, not regenerated locally with STM32CubeMX2.

For future measurements, record the date, revision, tools, board revision, fixture, command/procedure, and actual output. Do not report synthetic tests as real-machine performance.

## Executed XIAO build

```sh
python3 tools/build_xiao.py --config-file .tools/arduino-cli.yaml
```

- Build result: **318,291 bytes** program storage; **30,824 bytes** global dynamic-memory allocation (Arduino report).
- Outputs under `build/xiao/`; sources staged under `build/xiao_sketch/`.
- These numbers exclude runtime stack/heap high-water and do not measure acquisition timing.
- Local serial discovery showed only generic debug/Bluetooth ports and no identifiable XIAO USB target. No upload or microphone recording was performed.
- The GitHub native workflow is provided; its remote run is separate from the executed local checks above.

## Executed no-flash workflow (increment 2)

The existing firmware sources and target binaries were not changed by this increment, so the previous target builds were not repeated. New code is confined to native extraction, host analysis/recording, tests and documentation.

```sh
cmake -S . -B build/host -G Ninja -DCMAKE_BUILD_TYPE=Debug
cmake --build build/host
ctest --test-dir build/host --output-on-failure
cmake -S . -B build/sanitize -G Ninja -DCMAKE_BUILD_TYPE=Debug \
  '-DCMAKE_C_FLAGS=-fsanitize=address,undefined -fno-omit-frame-pointer'
cmake --build build/sanitize
ctest --test-dir build/sanitize --output-on-failure
python3 tools/offline.py demo --out outputs/offline_demo_20261029
./build/host/synthetic_demo > build/synthetic-events.jsonl
python3 tools/record_events.py --input build/synthetic-events.jsonl \
  --source synthetic --session-id host_replay_01 --device-id simulated_fan \
  --out outputs/telemetry_replay_20261029
```

Results:

- Both native suites passed 3/3 CTest targets. All 17 host integration cases passed with the normal and sanitized C extractor.
- The complete offline demo generated five deterministic synthetic WAV sessions, trained only on two normal sessions, and evaluated three held-out sessions.
- Expected synthetic outcome: 30 true positives, 0 false positives, 224 true negatives and 34 false negatives. One of two variation intervals was detected: amplitude change was detectable, equal-amplitude frequency change was missed. This tests both intended behavior and an explicit RMS-only limitation; it is not measured accuracy.
- The detected interval's nominal sample-timeline delay was 192 ms (three windows), not measured MCU inference latency. Normal exposure was only 14.336 seconds, so zero false episodes does not establish real-world reliability.
- Replayed and validated 80 feature-only firmware-format JSON events, with no missing sequence events. No raw audio was recorded by the logger.
- Exercised the serial adapter against a POSIX pseudo-terminal only. No real USB port, camera, microphone, firmware upload or flash command was used in this increment.
- Opened the final generated HTML report locally and visually checked the synthetic-data banner, metrics, normal/amplitude/frequency plots and limitations. It contains no raw audio or external assets.
- Local generated WAVs, results, screenshots and capture logs stay under ignored `outputs/`; only the original tooling, template and documentation are committed.

A second evaluation of the same synthetic inputs into `evaluation_final/` exercised the standalone evaluate command and produced the report used for visual QA. Existing output directories were never overwritten.


## Local toolchain cleanup — November 21, 2026

- At the maintainer's request, removed `.tools/arduino/` and `.tools/arm-gnu-toolchain-14.3.rel1/`, reclaiming approximately 7.93 GiB. The small local `.tools/arduino-cli.yaml` configuration is retained.
- Before and after removal, SHA-256 checks matched for all 43 tracked files and all 276 regular files under `build/`. Existing source, validation evidence, compiled firmware, `.deps/` and generated experiment outputs remain in place. This record was appended after that comparison.
- No source changes, new firmware builds, flashing, hardware tests or sensing measurements were performed in this cleanup.
- Before resuming target builds, reinstall Arm GNU Toolchain 14.3.Rel1 (GCC 14.3.1) and the documented Arduino ESP32 core 3.3.2 as applicable. Follow `firmware/stm32c5/README.md` and `firmware/xiao_sense/README.md`; ensure the local Arduino YAML paths match the current checkout.
