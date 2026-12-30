# Implementation plan

> Scope change, December 1, 2026: the current project is acoustic only, with USB to a laptop. The December 2–15 increment covers measurement validity, the live view and labeled controlled experiments. Vibration, TinyML, Ethernet, DMA and CubeMX2 regeneration are deferred. Earlier plans and bench results below are retained as history; see [the current experiment protocol](EXPERIMENT_PROTOCOL.md) and [validation](VALIDATION.md) for current evidence. CubeMX2 regeneration is still due in early January before submission.

## Increment 4: December 2–15 acoustic measurement and USB workflow

Software work is implemented locally; see [VALIDATION.md](VALIDATION.md) for executed checks and limits. No new image has been written to the board in this increment.

- [x] New title/scope and historical LD1 limitation correction.
- [x] Reproducible offline v1 audit and strict backward-compatible replay.
- [x] Native 24-bit/dB features, 12 bands, robust calibration, configurable bidirectional score and hysteresis.
- [x] STM32 v2/reset-cause integration and three existing cross-build targets.
- [x] Default-off raw framing, deterministic spike candidate, capture/WAV consistency tools.
- [x] Local serial/replay model, dashboard and paired operator-marker journal.
- [x] Controlled protocol, metadata template, privacy/license rules and checklist.
- [ ] Browser visual/hotkey acceptance (browser access service unavailable during preparation).
- [ ] Per-image approval and actual VCP ≥600 s spike; select raw bit depth/baud from measurements.
- [ ] v2 target timing, reset causes, LD3/B1 physical behavior and acoustic validity checks.
- [ ] Fan-off/on band comparison, 30-minute stability and first fully labeled raw ABA by Dec 15.

The [protocol schedule](EXPERIMENT_PROTOCOL.md#physical-session-progress-all-pending) tracks proposed physical-session slots. They are all pending, not completed data. Defer vibration, TinyML, Ethernet, DMA and CubeMX2 regeneration; early-January regeneration remains required for submission.

## Increment 3: historical acoustic board MVP

The December 1 bench scope is NUCLEO-C5A3ZG plus ICS-43434, with a guarded low-voltage fan and independent supply. I2S3 interrupt acquisition, feature-only UART, frozen RMS calibration, state LEDs and B1 support are implemented. Native checks and target builds passed; Flash programming/read-back, physical USB power cycle and a speech/clap response session have been executed. All temporary write-protection settings were restored.

The first acoustic loop is accepted: owner-confirmed fan baseline and B1 reset, LD1 normal, LD2 under direct airflow and LD1 recovery outside airflow without relearning. This is a nuisance-airflow demonstration, not mechanical-fault validation. LD3 observation, repeatable labeled fan operating variations, independent clock/alignment measurements, runtime stack/ISR measurements, machine-session evaluation, vibration and Ethernet remain later gates. Early pre-calibration reboots, clipped peaks and scope limits are retained in [VALIDATION.md](VALIDATION.md).

## Increment 1: initial core and UART

- Portable PCM16 window processing, FFT features, RMS calibration and debounce.
- Native synthetic tests and a demo with explicitly labeled synthetic events.
- STM32C5 HAL2 UART bring-up with generated ST initialization, with synthetic input only.
- XIAO ESP32S3 Sense PDM microphone path using the same core; raw samples are not persisted.
- Build instructions, third-party boundaries, and honest validation records.

## Increment 2: no-flash host workflow

The WAV feature-extraction CLI, session-separated frozen-baseline evaluation, deterministic synthetic experiment, JSON/HTML reports and feature-only event recorder are implemented. Native tests cover leakage rejection, malformed recordings, event continuity, error recovery and a software pseudo-terminal. See [OFFLINE_WORKFLOW.md](OFFLINE_WORKFLOW.md).

No real recordings or actual serial-device interaction are required for this increment. Remaining real-data and hardware claims stay unverified.

## Earlier device plan and remaining expansion

1. Connect the XIAO over USB and inspect its boot/event stream after flashing the locally built sketch.
2. Measure processing time, microphone signal range, serial throughput, stack/heap usage, and DMA overrun behavior. Do not assume 16 kHz operation merely because initialization succeeds.
3. Collect separate controlled sessions at known speeds, with fixtures and timestamps; add an explicit opt-in capture mode before saving raw audio.
4. Verify the physical STM32 board revision, HSE and VCP routing; run its synthetic firmware and measure actual memory high-water marks.
5. The STM32 microphone is now ICS-43434 with verified AF/pin mapping and first physical execution. Select the accelerometer, independently measure timing/alignment, and reassess ownership and interrupts before enabling DMA.
6. Expand beyond the scalar RMS baseline, evaluate by session/device, then consider TinyML and Ethernet.

The user requested implementation to begin; this increment implements the reviewed core/UART boundary. The complete multisensor P0 review is still open.
