# OpenFault Lab — An Open-Source Acoustic Anomaly Detection Testbed on STM32C5

OpenFault Lab learns the sound of one repeatable operating phase and flags changes on the board. The current setup uses **NUCLEO-C5A3ZG + one ICS-43434**. The first target is a Bambu Lab P1S during an ordinary print. Both boards sit outside the printer. Normal operation keeps only features and status.

**[Start with the P1S placement and calibration guide](docs/P1S_QUICKSTART.md)** · [Six-wire pinout](docs/ACOUSTIC_MVP.md#wiring) · [Validation evidence](docs/VALIDATION.md)

## Single-microphone target

The [ae_v3 acoustic phase pilot](docs/AE_V3.md) uses five-second sound profiles to separate idle, preparation and operation. It checks an operating reference before arming the LEDs and freezes the fit during monitoring. [Validation](docs/VALIDATION.md#ae_v3-development) covers native replay and cross-compilation. The physical print capture used ae_v2.

[Hardware and optional C5 model](docs/C5_AUDIO_PLAN.md) · [Printer observations and reference repositories](docs/PRINT_CONTEXT.md)

**[Automatic startup candidate](docs/C5_AUDIO_PLAN.md#automatic-startup-and-model-leds)** — Start during the phase you want to monitor. Leave the microphone still for about 30 seconds while LD3 is blue. The STM32 compares 12 frequency bands with a local model and drives LD1 green for a match or LD2 red for a sustained deviation. B1 is optional for a fresh baseline. Alternating red and blue means calibration failed. This build uses 230400 baud. The earlier Flash build uses a different decision rule.

The optional 12 → 6 → 12 autoencoder ran on the STM32 in SRAM during one print. All 93 sampled reconstruction scores agreed with host replay within the transport tolerance. [Both serial traces ended early](docs/VALIDATION.md#first-on-board-model-trial), and one full processing loop exceeded its budget. The [diagnostic build](docs/C5_AUDIO_PLAN.md#proposed-ten-minute-bench-check) leaves the existing detector in charge of the LEDs. Persistent model deployment and detection performance remain unverified.

## Development checkpoint

| Area | Evidence | Next check |
| --- | --- | --- |
| Board and microphone | Normal v2 was programmed and verified on December 2. It sends derived features over ST-LINK USB. | Confirm microphone-v2 telemetry before each trial. |
| Continuous capture | [After print completion](docs/VALIDATION.md#shared-hub-delivery-after-print-completion), one hub attachment delivered 9,661 consecutive windows in 619.889 s. All 151 sampled model scores matched. | Test through calibration and printing. The earlier timing peak and interrupted sessions still need investigation. |
| Calibration | The [ae_v2 SRAM trial](docs/VALIDATION.md#ae_v2-board-trial) completed its first automatic fit in 30.027 s. The board accepted 429/436 windows at 3.09 dB scatter as an ambient reference. | Keep the stricter printer-data screen. Test separate references for idle and sustained printing. |
| Software | Both suites passed 24/24. In replay of the [ae_v1 startup](docs/VALIDATION.md#automatic-startup-on-the-physical-c5), ae_v2 reduced alert windows from 488 to 66 out of 556. The live idle reference still triggered during machine startup. | Test independent jobs, environmental interruptions and uninterrupted USB delivery. |
| P1S | One job supplies early training and later replay data. | Use independent jobs for threshold selection and evaluation. Mechanical diagnosis remains unvalidated. |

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

Compare three independent runs of the same print phase. The detector uses a frozen dB baseline. Twelve frequency bands are available for analysis only. The former guarded fan protocol and experimental raw build remain separate historical or research paths.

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
