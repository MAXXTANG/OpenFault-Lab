# OpenFault on the Mac over Proteus-IV

**Experimental RAM build.** The C5 drives the LEDs using ae_v3 B by default or [revision C](P1S_REVISION_C.md) with the explicit SRAM build flag. It mirrors compact feature summaries to a Proteus-IV while retaining the 230400 baud USB reference. The Mac records the wireless stream independently. No raw sound, printer control or wireless configuration commands are included. See the [USART3 correction and validation](VALIDATION.md#usart3-enable-correction).

The [first paired trial](VALIDATION.md#first-paired-ble-trial) used a separate Mac receiver. The [subsequent P1S trial](VALIDATION.md#standalone-mac-dashboard) verified direct OpenFaultBLE reception. The scan command distinguishes an empty scan from a Bluetooth manager that never started scanning. If the latter occurs, check the Mac Bluetooth switch and the OpenFaultBLE permission prompt before loading the RAM image.

## Mac wireless dashboard

The Traditional Chinese dashboard serves local assets on 127.0.0.1. It displays level history, 12 bands, model phase, LED command, frame counts and interruptions. A blue phase at 100% startup calibration can still mean that the operating reference is being learned or checked. Only received `running` windows contribute to operating coverage. The ratio uses received packets as its denominator. Time without data is unknown.

**Replay.** On a configured Mac double-click [OpenFault-Replay.command](../tools/OpenFault-Replay.command) to open the latest completed dashboard session under `outputs/`. The following command selects a particular journal. The initial view shows the end of the session. Use the replay button to start again at original speed. No Bluetooth or USB connection is made.

```sh
.venv/bin/python tools/ble_dashboard.py --replay "$SESSION/ble/events.jsonl" --open
```

**Live.** Use the [build instructions](#build-without-accessing-hardware) once, then scan with `.venv/bin/python tools/ble_mac.py scan --seconds 15`. Verify the device identity and set `BLE_ID` locally. A subscription on the older USB-only Flash firmware yields no OpenFault data. Start the dashboard just after the BLE RAM image boots. Run only one central. The dashboard launches OpenFaultBLE itself.

```sh
SESSION="outputs/ble-live-$(date +%Y%m%d-%H%M%S)"
caffeinate -i .venv/bin/python tools/ble_dashboard.py --device "$BLE_ID" \
  --seconds 28800 --out "$SESSION" --port 8787 --open
```

The example sets an eight-hour ceiling. Adjust it for the expected job and at least five minutes of cooldown. Recordings are independent of the browser. The dashboard stop button ends reception and leaves the review page open. Ctrl-C closes the process. Use `--exit-on-end` in a supervised bench launcher. Closing the browser alone does not stop reception. The dashboard cannot load firmware, reset the board or control the printer.

- The receiver flushes `ble/events.jsonl` as events arrive. The last 60 seconds are shown on screen. After three seconds without valid data the current verdict clears. An actual disconnect triggers another search for the selected peripheral and a new subscription segment. A silent but connected link needs investigation.
- Mark preparation, printing, pauses, filament changes, finishing, completion and external noises against observed printer status. These point observations go to `markers.jsonl` with UTC time and the latest fresh segment and sequence if available. Replay reads the adjacent markers. They are independent of the detector and do not change calibration. The dashboard has no automatic Bambu Studio feed.
- `summary.json` records session counts and phases. A completed recording can still contain gaps or zero monitored windows. Keep the journal and any incomplete capture local.

### P1S long-print check

1. Coordinate exclusive access. Document firmware hash, microphone side, distance, print stage and job boundary. The short trial used the rear exterior at about 5 cm away from direct airflow. Keep the position fixed, clear of moving parts and the discharge path.
2. For a paired test start USB before boot at 230400 baud. Use an independently approved RAM run and verify that the first BLE packet arrives during startup. Record status in Bambu Studio separately. A mid-job start cannot measure print preparation.
3. Record first `running` time, running fraction, unconfirmed time, alert episodes and return to idle. Keep a distinct record for every reset or reconnection. Keep USB open after stopping BLE until a disconnected health report appears, then verify recovery of the original firmware.
4. Compare the native journals with the command below. For revision C, add `--revision-c` alongside `--from-boot` to verify the C boot tag. It streams from a verified boot, aligns an early subscription across 16-bit wraps and rejects ambiguous restarts, stale intervals and multiple subscriptions. Review `confirmation_delta` even when `contiguous_match` is true. A positive value indicates module acceptances absent from the receiver log. Report these separately from missing sequences within the observed interval.

```sh
.venv/bin/python tools/audit_ble.py --from-boot --usb "$USB/events.jsonl" --ble "$SESSION/ble/events.jsonl"
```

Do not change model thresholds or label the run successful solely because no alarms occurred. Check operating coverage against independently observed printing and preserve the final cooldown. Compare future changes on a separate job.

## Before using the shared board

Use one project at a time. Confirm the other session has released ST-LINK, USB serial and the BLE connection. Identify the running firmware and record the microphone position and radio power state. A running Flash detector does not acquire BLE support by attaching the module. Loading the RAM build interrupts the current program. The commands here do not load it.

Verify a bidirectional UART exchange independently before interpreting wireless results. The UART header is **JP2**. Use the module-side signal labels to identify the intended nets. In the EV manual, table 7 assigns pins 1/3/5/7 to the FTDI side, while the [external MCU paragraph](https://www.we-online.com/components/products/manual/UM_Proteus-IV_EV_262112902xxxx%20%28rev1.0%29.pdf#page=20) mentions those same pin numbers. Do not infer the physical row from numbering alone. The JP2 positions below follow table 7. Check the module net labels on the actual board before making any changes.

| C5 function | Pin and AF | CN10 | JP2 per table 7 | Module function |
| --- | --- | ---: | ---: | --- |
| USART3 TX | PB10 AF7 | 25 | 16 | P1.15 URXD |
| USART3 RX | PB4 AF11 | 27 | 14 | P1.04 UTXD |
| USART3 CTS | PB6 AF11 | 3 | 20 | P1.06 /RTS |
| USART3 RTS | PB7 AF11 | 5 | 18 | P1.07 /CTS |

References are [ST UM3616, table 16](https://www.st.com/resource/en/user_manual/um3616-stm32c5-nucleo144-board-mb2310-stmicroelectronics.pdf#page=35), [ST DS15137 alternate functions](https://www.st.com/content/st_com/en/technical-documents/stm32c5a3cg_asset/chunk-010-topic-stm32c5xx-db-ds-alternate-functions.html), [Würth EV manual 1.0, table 7](https://www.we-online.com/components/products/manual/UM_Proteus-IV_EV_262112902xxxx%20%28rev1.0%29.pdf#page=11) and [Proteus-IV manual 1.1, sections 8.5 and 8.6](https://www.we-online.com/components/products/manual/UM_Proteus-IV_2621011024000%20%28rev1.0%29.pdf#page=79). The implementation uses STM32CubeC5 2.1.0 HAL2 setup and LL interrupt I/O. Keep the existing I2S wiring and the factory UART command mode at 115200 8N1 with RTS/CTS. The firmware assumes this configuration and never changes it.

## Build without accessing hardware

Use the [local reference headers and toolchain](AE_V3.md#reproducible-local-build). Build the Swift receiver on macOS with the command line tools installed.

```sh
.venv/bin/python tools/build_stm32.py --microphone --ram --build build/m7-ble-ue \
  --audio-model "$BAND_DIR/weights.h" --shadow-report --shadow-fast --band-fit \
  --model-led --ae-v3 "$NEW_EXPORT/profiles.h" --proteus-iv
.venv/bin/python tools/ble_mac.py build
```

Both BLE and USB are optional for autonomous inference. A separate radio interrupt runs below SPI3 priority. A single request may wait for confirmation. While busy or offline, the driver skips new frames and counts them. There is no backlog or retransmission after a disconnect. A serial fault or a missing response after one second disables further radio transmission for that run to avoid reassigning a late confirmation. Diagnose the fault before a new run.

## Receive after the BLE image is running

1. Begin [USB recording](TELEMETRY.md) first for a paired trial. Start with a short, continuous capture. Release any previous BLE connection so the firmware can observe fresh connection events.
2. Run the scan. Allow Bluetooth access for OpenFaultBLE if macOS requests it. Use the exact CoreBluetooth UUID of the intended peripheral. Check its identity independently when multiple devices advertise the same service. Keep device identifiers and session files local.
3. Run the receiver. It subscribes to the TX characteristic and does not write to a GATT data characteristic. A first pairing can require user interaction. Reconnection targets the same UUID and starts a separate segment. Use Ctrl-C to end early.
4. Let the wireless capture finish before closing USB. Both logs must cover the same trial. The audit rejects USB gaps, ambiguous sequence reuse, empty sessions, mismatched fields and disconnected or stale trials.

```sh
.venv/bin/python tools/ble_mac.py scan --seconds 12
.venv/bin/python tools/ble_mac.py receive "$BLE_ID" --seconds 120 --out outputs/ble-trial-01
.venv/bin/python tools/audit_ble.py --usb "$SESSION/events.jsonl" --ble outputs/ble-trial-01/events.jsonl
```

Use a fresh output directory each time. The receiver shows the latest phase, LED command, sequence, RMS, score, startup progress and gap count. Each session keeps JSONL including connection events, invalid notifications, duplicates and a summary. A terminal subscription without a valid packet fails the run. A successful capture alone does not imply complete delivery. The paired audit covers only the interval between the first and last received sequence. Check duration and boundaries separately. The default short audit accepts at most 65,536 consecutive USB windows. For longer native sessions use the [from-boot procedure](#p1s-long-print-check).

## Wire contract

The module must report a successful connection, security level 2–4 and link open for the same peer before the C5 sends a point-to-point CMD_DATA_REQ. The [module confirmation](https://www.we-online.com/components/products/manual/UM_Proteus-IV_2621011024000%20%28rev1.0%29.pdf#page=94) means local acceptance. Use the Mac notification log to establish reception. The Mac uses [CoreBluetooth notifications](https://developer.apple.com/documentation/corebluetooth/cbperipheral/setnotifyvalue%28_%3Afor%3A%29). Service and TX UUIDs start with B70C0001 and B70C0003 respectively and share the suffix -686C-4036-BB28-B797AE6A8D3A.

One v1 packet fits in 19 bytes. Multi-byte integers use little endian. The theoretical maximum is one per 1,024 samples at 15,957 Hz, about 15.6 packets or 296 payload bytes per second. This is a target, not a measured radio rate.

| Bytes | Interpretation |
| --- | --- |
| 0 | OpenFault version tag 0xD3 |
| 1 | Bits 0–3 phase, 4–5 state, 6 startup failure, 7 clipping |
| 2–3 | Low 16 bits of the USB feature sequence |
| 4 | RMS magnitude in negative dBFS, rounded to 1 dB |
| 5–6 | Score in thousandths, saturated at 65535 |
| 7–15 | Twelve bands, four 6-bit values per three bytes, low bits first, negative dBFS in 2 dB steps capped at 126 dB magnitude |
| 16 | Startup collection percent out of 436, independent of running qualification |
| 17 | Low eight bits of cumulative local skips, including time before subscription |
| 18 | CRC-8 over bytes 0–17, polynomial 0x07, initial 0, no reflection or final XOR |

Phase IDs 0–8 are startup, idle, transition, learning, checking, running, uncertain, signal loss and cooldown. State IDs 0–2 are calibrating, normal and anomaly. The reported LED is a command, not a measurement of emitted light. Use the full USB features for training. Sequence accounting uses modulo 65536 and treats backward or half-range jumps as discontinuities. It cannot disambiguate every reset or long outage.

## If there is no data

Check USB health every 64 windows. The optional radio fields are emitted only on this build. Older strict readers need the updated parser.

- A transmit-complete flag alone cannot prove transmission. Check UE, TEACK and REACK before interpreting UART counts. The corrected build reports a radio fault if startup readiness fails or later drops. Confirm actual responses to the diagnostic queries before investigating the Mac link.
- `ble_rx` counts received UART bytes. A zero value **after** an attempted connection warrants checking the module TX to C5 RX path, flow control and mode. Idle silence alone is inconclusive.
- `ble_flags` contains connected (1), security established (2), channel open (4), confirmation pending (8), radio fault (16) and UART input error (32). The first three bits should all be present during a subscription.
- `ble_tx` counts bytes handed to the UART. `ble_cnf` counts module acceptances. Neither proves over-the-air delivery. Inspect `ble_bad`, `ble_reject` and `ble_skip` for malformed responses, rejections and skipped windows.
- If accepted counts increase but Mac data is absent, check the peripheral UUID, TX subscription and invalid notification counts. Never fill a gap with a fabricated normal sample.
