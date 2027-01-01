# OpenFault Lab — An Open-Source Acoustic Anomaly Detection Testbed on STM32C5

OpenFault Lab learns the sound of one repeatable operating phase and flags changes on the board. The current setup uses **NUCLEO-C5A3ZG + one ICS-43434**. The first target is a Bambu Lab P1S during an ordinary print. Both boards sit outside the printer. Normal operation keeps only features and status.

**[Start with the P1S placement and calibration guide](docs/P1S_QUICKSTART.md)** · [Six-wire pinout](docs/ACOUSTIC_MVP.md#wiring) · [Validation evidence](docs/VALIDATION.md)

## ae_v4 A · STM32 SRAM candidate

[Build and validation](docs/AE_V4_STM32.md) · [Offline evidence](docs/AE_V4_OFFLINE.md).
USB and optional BLE builds linked. Hardware acceptance is pending.
The two January jobs are development data. A cooldown means unresolved
sound change and does not establish successful completion.

## Earlier ae_v3 C checkpoint · January 1, 2027

**One SRAM bench run passed capture and replay checks. At this checkpoint a complete P1S print was still pending.** The optional Proteus-IV carries summaries to the Mac. USB remains the reference. B is the default policy. Use [the revision C flag](docs/AE_V3.md#experimental-revision-c) for the candidate.

| Evidence | Result | Unresolved |
| --- | --- | --- |
| [C5 bench](docs/VALIDATION.md#revision-c-single-sram-bench-trial) | First short retry passed. Idle at 67.115 s. All 6,960 USB decisions matched native replay. | No running decisions. Delayed retry and physical LEDs unverified. |
| [Wireless bench](docs/BLE.md) | 6,820 consecutive BLE notifications in 437.58 s matched USB within encoding tolerances. | 6,821 module confirmations. One unmatched acceptance. No long-print reliability claim. |
| [Earlier print replay](docs/VALIDATION.md#revision-c-offline-candidate) | C reached idle 20.758 s after observed completion. Alert windows fell from 4,675 to 323 in the next five minutes. | Development data. The alert began before completion and lasted about 60 s. No labeled fault accuracy. |

[Next full-print protocol](docs/P1S_REVISION_C.md) · [Bench counts](docs/validation/ae_v3_c_bench_20270101.csv)

## ae_v3 B revision · December 30, 2026

**Offline regression passed. A trial on the C5 with a different print is next.** The [acoustic phase detector](docs/AE_V3.md) can retry a rejected operating reference after the sound stabilizes. It keeps the accepted reference fixed. When several bands fall together, it checks for idle before deciding whether to alert.

| One P1S development job | Previous B | Revised B |
| --- | ---: | ---: |
| Red during finishing | 40.94 s | 0 s |
| Five-minute simulated starts reaching operation | 14 / 15 | 15 / 15 |
| Median wait among successful starts | 71.94 s | 34.46 s |
| Operating coverage across 13 separate captures | 69.17% | 84.67% |

The last 40.94 s became 36.45 s of blue confirmation followed by 4.49 s of green idle. Neither counts as monitored operation. The restart probes reuse the same print. They cannot establish fault detection accuracy. The old and new versions each alerted in only 6 of 60 synthetic trials with a uniform 12 dB gain increase.

[Validation and limitations](docs/VALIDATION.md#ae_v3-b-revision) · [28 paired results (CSV)](docs/validation/ae_v3_b_2026-12-30.csv) · [How to read the results and test the next print](docs/AE_V3.md#testing-the-b-revision)

## Single-microphone target

[Mac wireless dashboard and long-print procedure](docs/BLE.md#mac-wireless-dashboard) · During a [P1S print](docs/VALIDATION.md#standalone-mac-dashboard), OpenFaultBLE received 1,449 consecutive acoustic summaries directly from the Proteus-IV. All matched USB within encoding tolerances. The module confirmed 1,450 submissions. The trial ended during operating reference acquisition, before any operating decisions.

[Hardware and optional C5 model](docs/C5_AUDIO_PLAN.md) · [Printer observations and reference repositories](docs/PRINT_CONTEXT.md)

**[Automatic startup candidate](docs/C5_AUDIO_PLAN.md#automatic-startup-and-model-leds)** — Start during the phase you want to monitor. Leave the microphone still for about 30 seconds while LD3 is blue. The STM32 compares 12 frequency bands with a local model and drives LD1 green for a match or LD2 red for a sustained deviation. B1 is optional for a fresh baseline. Alternating red and blue means calibration failed. This build uses 230400 baud. The earlier Flash build uses a different decision rule.

The optional 12 → 6 → 12 autoencoder ran on the STM32 in SRAM during one print. All 93 sampled reconstruction scores agreed with host replay within the transport tolerance. [Both serial traces ended early](docs/VALIDATION.md#first-on-board-model-trial), and one full processing loop exceeded its budget. The [diagnostic build](docs/C5_AUDIO_PLAN.md#proposed-ten-minute-bench-check) leaves the existing detector in charge of the LEDs. Persistent model deployment and detection performance remain unverified.

## Development checkpoint

| Area | Evidence | Next check |
| --- | --- | --- |
| Board and microphone | Normal v2 was programmed and verified on December 2. It sends derived features over ST-LINK USB. | Confirm microphone-v2 telemetry before each trial. |
| Capture | [One print](docs/VALIDATION.md#p1s-monitoring-through-completion-and-ae_v3-regression) yielded 116,484 C5 windows. The initial ae_v2 RAM session ended early. Later telemetry matched the earlier Flash policy. | Track USB gaps and boot identity separately. |
| Calibration | Ten of 13 original captures still did not reach operating monitoring. Two simulated starts took longer with the revision. | Check cold starts, idle and changing sound levels on a new job. |
| Software | Native and ASan/UBSan suites passed 26/26 each. Two C5 RAM builds matched byte for byte. | Measure C5 timing, stack margin and LED behavior with revised B. |
| P1S | The same job informed the profiles and the decision rules. | Keep the next print separate from development data and retain the idle tail. |

For a job already printing, skip the idle comparison and record it as missing. Keep the printer running normally. Start feature logging before calibration. After a usable calibration, mark a fresh minute of comparable operation. See the [pilot procedure](docs/P1S_QUICKSTART.md) and [evidence log](docs/VALIDATION.md).

## Earlier bench evidence

The December 2 normal v2 deployment added 24-bit measurement, dB scoring, filtering, clipping and reset telemetry. A complete power-up observation was obtained on the second attempt. The first attempt remains incomplete.

The **first STM32C5 acoustic bench MVP loop is working**: ICS-43434 capture, B1 normal calibration, feature-only USB telemetry, an LD2 warning during owner-reported direct airflow, and LD1 recovery when returned outside that airflow without relearning. **Under that historical v1 rule, LD1 recovery only means the score fell below its threshold: the recovery-period level was still approximately +16 dB above calibration, while the upward threshold was approximately +23 dB. It does not establish an acoustic return to baseline.** Flash programming/read-back, original protection restoration and a physical USB power cycle were verified on December 1, 2026. This establishes acoustic-change warning and recovery; mechanical-fault detection, vibration and accuracy claims remain unvalidated. See [validation](docs/VALIDATION.md) for clipping, early reboots and measurement limits.

The repository also contains the shared C/native offline workflow, a XIAO ESP32S3 Sense sketch and an explicitly synthetic STM32 UART target. The current bench uses the external ICS-43434 microphone on NUCLEO-C5A3ZG.

The maintainer received the **NUCLEO-C5A3ZG** and reported an **ICS-43434** module and a **9 V fan** on December 1, 2026. Wiring was maintainer-confirmed. ST-LINK identified device 0x45A, revision Z. Complete under-reset factory backups were preserved; the owner-approved temporary write-protection change was restored after deployment, with all 26 displayed option fields unchanged. Physical PCB revision and acoustic performance remain unverified. See the [acoustic MVP bench guide](docs/ACOUSTIC_MVP.md).
The project is being prepared for the **STM32Cube Innovation Challenge**, with an internal completion target of **January 28, 2027**. Board receipt is separate from final project submission.

## Offline work without a board

A complete local experiment is available now: controlled WAV input, the same C feature implementation as the firmware, session/device split checks, a frozen training baseline, metrics, and a self-contained HTML report.

```sh
python3 tools/offline.py demo --out outputs/demo_01
```

Build the native targets first using the commands below. Open `outputs/demo_01/evaluation/report.html`; the banner clearly marks the data as synthetic. The demo intentionally includes a frequency-only change that the current RMS baseline misses. See [offline workflow](docs/OFFLINE_WORKFLOW.md) and [event-only logging](docs/TELEMETRY.md) for real-recording preparation and serial-log replay. No device access or firmware upload is involved in this demonstration.

## Scope change — December 1, 2026

The original proposal included synchronized acoustic and vibration sensing. The current scope is acoustic only. Vibration is documented future work. The December 2–15 increment covered measurement validity, a USB laptop live view, and a controlled experiment protocol with operator labels. Embedded inference is now experimental. DMA and Ethernet remain deferred. STM32CubeMX2 regeneration remains a submission commitment for early January. The [official challenge rules](https://www.elektormagazine.com/stm32cube-terms-conditions) list February 14, 2027 at 24:00 CET for final submissions.

The historical linear RMS detector tolerated an approximate +23.35 dB increase before its energy threshold was reached. LD1 recovery meant the score fell below that rule, not a return to the calibrated acoustic state. The final 160 recorded windows had a median about +16.12 dB above the truncated baseline. See the reproducible [offline audit](docs/VALIDATION.md).

## Current experiment

```text
P1S sound ···> ICS-43434 ── I2S ──> NUCLEO-C5A3ZG ──> B1 and three LEDs
                                            └── USB features ──> optional local view
```

Compare three independent runs of the same print phase. The earlier Flash detector uses a frozen dB baseline. The experimental ae_v3 build uses all twelve bands for on-device inference. The former guarded fan protocol and experimental raw build remain separate historical or research paths.

## How it will be evaluated

- Measure calibration acceptance, mean drift and normal alert onsets during comparable print phases.
- Separate changes of phase, cooling and room noise from any claim about mechanical condition.

- Split training and test data by recording session or device, before creating overlapping windows.
- Count detected and missed events against operator labels; report failures, normal exposure, processing time and linked memory. A quiet 30-minute run is only that exposure.
- Describe the test conditions and limits instead of claiming general fault diagnosis or remaining useful life prediction.

Any public sample recordings will come from controlled bench tests with permissions and a separate, explicit dataset license. Synthetic signals, if used, will be labeled as synthetic.

## Repository guide

| Path | Purpose |
| --- | --- |
| [firmware/common/acoustic.h](firmware/common/acoustic.h) | Current 24-bit/dB detector and configurable robust baseline |
| [firmware/common/openfault.h](firmware/common/openfault.h) | Shared legacy PCM16 features and comparison detector API |
| [firmware/xiao_sense/README.md](firmware/xiao_sense/README.md) | Current XIAO microphone build and calibration |
| [docs/OFFLINE_WORKFLOW.md](docs/OFFLINE_WORKFLOW.md) | WAV evaluation, split checks, metrics and report |
| [docs/TELEMETRY.md](docs/TELEMETRY.md) | Strict summary-event logging and replay |
| [docs/EXPERIMENT_PROTOCOL.md](docs/EXPERIMENT_PROTOCOL.md) | Controlled experiments, safety and pending session schedule |
| [docs/LIVE_VIEW.md](docs/LIVE_VIEW.md) | Local USB/replay dashboard and operator markers |
| [docs/ROADMAP.md](docs/ROADMAP.md) | Phases and the first feasibility checklist |
| [docs/VALIDATION.md](docs/VALIDATION.md) | What has and has not been verified |
| [hardware/README.md](hardware/README.md) | Planned bench hardware and wiring gates |
| [firmware/stm32c5/README.md](firmware/stm32c5/README.md) | STM32C5 firmware scope and toolchain status |
| [docs/ACOUSTIC_MVP.md](docs/ACOUSTIC_MVP.md) | ICS-43434 wiring, live monitor and hardware acceptance |
| [dataset/README.md](dataset/README.md) | Data provenance, splits, and release rules |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How to contribute |

## Run the native checks

```sh
cmake -S . -B build/host -G Ninja -DCMAKE_BUILD_TYPE=Debug
cmake --build build/host
ctest --test-dir build/host --output-on-failure
./build/host/synthetic_demo
```

Requirements: C11 compiler, CMake, Ninja, and Python 3. The demo emits synthetic JSON events; it is not microphone data.

For target builds, see the [XIAO microphone guide](firmware/xiao_sense/README.md) and [STM32 UART guide](firmware/stm32c5/README.md). Neither build helper flashes a device. Review [architecture](docs/ARCHITECTURE.md), [test plan](docs/TEST_PLAN.md), and [known risks](docs/RISK_REGISTER.md) before hardware testing.

## References

- [STM32Cube Innovation Challenge](https://www.elektormagazine.com/stm32cube-innovation-challenge)
- [Challenge rules](https://www.elektormagazine.com/stm32cube-terms-conditions)
- [NUCLEO-C5A3ZG product page](https://www.st.com/en/evaluation-tools/nucleo-c5a3zg.html)
- [STM32C5A3ZG product page](https://www.st.com/en/microcontrollers-microprocessors/stm32c5a3zg.html)

## License

Original project code and documentation in this repository are released under the [MIT License](LICENSE). Third-party components retain their own licenses and must be identified when added. Datasets require their own release terms; no dataset is currently included.
