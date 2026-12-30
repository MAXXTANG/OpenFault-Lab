# OpenFault Lab — An Open-Source Acoustic Anomaly Detection Testbed on STM32C5

OpenFault Lab learns the sound of one repeatable operating phase and flags changes on the board. The current setup uses **NUCLEO-C5A3ZG + one ICS-43434**. The first target is a Bambu Lab P1S during an ordinary print. Both boards sit outside the printer. Normal operation keeps only features and status.

**[Start with the P1S placement and calibration guide](docs/P1S_QUICKSTART.md)** · [Six-wire pinout](docs/ACOUSTIC_MVP.md#wiring) · [Validation evidence](docs/VALIDATION.md)

## Development checkpoint before printer trials

| Area | Evidence | Next check |
| --- | --- | --- |
| Board and microphone | Normal v2 was programmed and verified on December 2. It sends derived features over ST-LINK USB. | Confirm microphone-v2 telemetry before each trial. |
| Continuous capture | 28,052 windows in 30 minutes without a sequence gap, overrun or reboot. Two alerts had no confirmed cause. | Count alerts during independently marked normal operation. |
| Calibration | The Mac can screen the existing firmware. The unflashed candidate rejects retained scatter above 3.00 dB. Seven of ten historical fits passed, including brief tapping. | Measure first-attempt acceptance and compare baseline means across independent jobs. |
| Software | Native and sanitizer suites each passed 14/14. The rebuilt normal microphone binary matched the candidate byte for byte. | Verify the candidate on hardware only after a separate deployment decision. |
| P1S | The placement guide, printer metadata template, live view and calibration replay tool are ready. | Collect a stable print interval, then repeat on separate jobs. Mechanical diagnosis remains unvalidated. |

For a job already printing, skip the idle comparison and record it as missing. Keep the printer running normally. Start feature logging before pressing B1. After a usable calibration, mark a fresh minute of comparable operation. See the [pilot procedure](docs/P1S_QUICKSTART.md) and [evidence log](docs/VALIDATION.md).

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

The original proposal included synchronized acoustic and vibration sensing. The current scope is acoustic only. Vibration is documented future work. The December 2–15 increment covers measurement validity, a USB laptop live view, and a controlled experiment protocol with operator labels. TinyML, DMA and Ethernet are deferred; Ethernet has a week 3–4 feasibility spike. STM32CubeMX2 regeneration remains a submission commitment for early January. The [official challenge rules](https://www.elektormagazine.com/stm32cube-terms-conditions) list February 14, 2027 at 24:00 CET for final submissions.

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
