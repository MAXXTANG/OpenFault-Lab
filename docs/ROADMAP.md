# Roadmap

> Scope change, December 1, 2026: the current project is acoustic only, with USB to a laptop. The December 2–15 increment covers measurement validity, the live view and labeled controlled experiments. Vibration, TinyML, Ethernet, DMA and CubeMX2 regeneration are deferred. Earlier plans and bench results below are retained as history; see [the current experiment protocol](EXPERIMENT_PROTOCOL.md) and [validation](VALIDATION.md) for current evidence. CubeMX2 regeneration is still due in early January before submission.

The shared C core, native/offline workflow and first STM32 acoustic target are present. On December 1, 2026, the first acoustic bench loop passed Flash read-back, a physical USB cycle, B1 normal calibration, owner-observed LD2 under direct airflow and LD1 recovery without relearning. This is an acoustic/nuisance-airflow demonstration; repeatable machine-condition evaluation remains open. See [VALIDATION.md](VALIDATION.md) for clipping, early reboot records and measured scope. The internal completion target is January 28, 2027.

## P0: Feasibility and design review — partial

- [x] Receive NUCLEO-C5A3ZG and identify MCU 0x45A, silicon revision Z.
- [ ] Confirm the exact physical PCB revision and solder-bridge configuration.
- [x] Pin official STM32CubeC5/HAL2 sources for the UART increment.
- [ ] Complete board schematic, errata, and external-sensor documentation review.
- [x] Verify the first I2S microphone's official pin mapping and observe physical acoustic-change response.
- [ ] Independently measure I2S clock/alignment; reassess an ADC fallback if needed.
- [ ] Choose an accelerometer and verify its interface, bandwidth, sample rate, and mounting.
- [ ] Verify pin conflicts, DMA routing, time alignment, Ethernet resources, and power requirements.
- [x] Estimate PCM/FFT streaming memory and link the UART synthetic target.
- [ ] Measure stack high-water and budget future DMA, model, and network memory.
- [ ] Define the minimum BOM and guarded low-voltage bench fixture.
- [x] Write the first architecture, technical research, implementation, risk, and test plans.
- [ ] Resolve remaining external-sensor assumptions before integrating STM32 acquisition.

Completion gate: a documented, reviewable design with unresolved hardware assumptions clearly listed. No unverified pin mapping or substantial firmware generation before this review.

## P1: Host baseline and data — started

The no-flash tooling is implemented:

- [x] Extract PCM16 WAV features through the shared C implementation.
- [x] Validate session/device split rules, normal-only fitting, exact duplicate PCM and file provenance boundaries.
- [x] Run a deterministic synthetic experiment that exposes both detectable amplitude changes and missed frequency changes.
- [x] Report window confusion counts, precision/recall/F1, false alert episodes/hour and nominal detection delay.
- [x] Record feature-only JSONL sessions; check resets, source, gaps and counter wraps.
- [x] Generate a self-contained HTML report and test the serial adapter with a virtual terminal.
- [ ] Acquire authorized, labeled real-machine sessions and report measured results.
- [ ] Instrument device timing, DMA continuity and memory high-water on hardware.

## P2: STM32C5 implementation — acoustic acceptance in progress

- [x] Build the synthetic, microphone Flash and microphone SRAM targets reproducibly.
- [x] Back up the factory image under reset, program only required Flash pages, verify full readback and restore temporary protection settings.
- [x] Verify operation after a physical USB cycle and continuous feature telemetry without gaps/overruns in the recorded sessions.
- [x] Observe anomaly and recovery states during owner-reported speech/claps; document clipped peaks and debounce limitations.
- [x] Confirm B1 calibration and owner-observed LD1 normal/LD2 warning/LD1 recovery.
- [ ] Observe LD3's physical calibration indication.
- [x] Complete the first owner-reported fan baseline and safe airflow-change/recovery bench loop.
- [ ] Evaluate repeatable labeled normal/variation machine sessions with controlled airflow and clipped-input handling.
- [ ] Measure runtime ISR/stack budgets and independently calibrate sampling/alignment.

Verify the official toolchain and a reproducible build/flash path. Bring up UART, microphone acquisition, the accelerometer, and DSP independently before integration. Measure resources before considering TinyML. Complete UART output first, then local Ethernet summaries; acquisition must continue if the network is unavailable.

## P3: Evaluation and publication — planned

Publish the actual BOM and wiring, a reproducible test procedure, measured baseline/model comparisons, known limitations, and an English build tutorial and demo. Prepare final Elektor Labs materials before the internal deadline. Application submission, board selection, and final contest submission are separate milestones.
