# Acoustic-only architecture and historical increments

**December 16, 2026** — The [P1S pilot](P1S_QUICKSTART.md) keeps the existing I2S and feature-only USB paths. A candidate upper limit on retained scatter protects the frozen baseline. The Mac can screen older firmware summaries independently. The printer has no electrical or software connection to the detector.

> Scope change, December 1, 2026: the current project is acoustic only, with USB to a laptop. The December 2–15 increment covers measurement validity, the live view and labeled controlled experiments. Vibration, TinyML, Ethernet, DMA and CubeMX2 regeneration are deferred. Earlier plans and bench results below are retained as history; see [the current experiment protocol](EXPERIMENT_PROTOCOL.md) and [validation](VALIDATION.md) for current evidence. CubeMX2 regeneration is still due in early January before submission.

## December 2, 2026 source

I2S3 interrupt capture on the reviewed ICS-43434 pins fills four signed 24-bit windows held in int32 RAM. The shared C core removes DC, calculates RMS dBFS and Hann/FFT band energies, fits a frozen median/MAD-filtered dB baseline, then applies bidirectional configurable hysteresis. Bands are telemetry only. UART2 sends v2 features and quality events to a loopback-only Python laptop dashboard. Serial and replay implement the same row interface; scene markers originate only at the operator UI. See [measurement details](ACOUSTIC_MVP.md), [schema](TELEMETRY.md) and [experiment protocol](EXPERIMENT_PROTOCOL.md).

Experimental raw code is included only with `OF_RAW_CAPTURE=ON`; that image frames audio and JSON with sequence/count/CRC and is visibly identified. The host writes one contiguous WAV and journal, invalidating the session on corruption/reset/gaps. Normal images contain no audio frame code. Native and cross-build evidence do not substitute for the pending transport/acoustic hardware gates.

## Historical first-increment design

Design review: October 29, 2026. The maintainer had a **XIAO ESP32S3 Sense**. Availability of the STM32 board and external accelerometer had not yet been confirmed at that review.

## Decisions

Implement one original, allocation-free C signal-processing core, shared by native tests, STM32 firmware, and an Arduino XIAO microphone sketch. Use 16 kHz, signed PCM16, 1024-sample non-overlapping windows (64 ms). Compute DC-removed RMS, peak, clipping count, zero-crossing rate, Hann-windowed FFT dominant frequency, and spectral centroid. Normalize amplitudes to full scale; these are not calibrated sound-pressure measurements.

The initial anomaly baseline models only AC RMS using Welford statistics over 32 windows. Freeze it after calibration, apply a minimum standard-deviation floor, and require three consecutive high scores. It is a demonstrator of amplitude change, not a trained fault classifier. Frequency features are reported but do not yet affect the score. Calibrate with the machine already running normally; reset to recalibrate when speed or installation changes.

Both targets report newline-delimited JSON summaries. STM32 runs explicitly labeled synthetic data until sensors are selected. XIAO uses its built-in PDM microphone. There is no vibration capture, raw-audio persistence, SD, camera, Wi-Fi, Ethernet, or TinyML in this increment.

## Verified integration boundary

- ST's STM32CubeC5 **2.1.0**, commit `abeee83eb7181ce278c65681196ede45c930a7ec`, includes a generated NUCLEO-C5A3ZG UART polling configuration. Reuse its initialization, startup, linker script, and dependencies unchanged from a local pinned checkout.
- That configuration uses USART2, **PA2 TX / PA3 RX, AF7, 115200 8N1**, marked DBGIN VCP in the generated source. Its clock setup selects 144 MHz via a 48 MHz HSE reference. Physical board revision, oscillator, solder bridges, and actual VCP routing still require inspection.
- Seeed's Sense microphone documentation specifies **PDM clock GPIO42 / data GPIO41**, PCM16 mono at 16 kHz. Use the Arduino ESP32 3.x `ESP_I2S` interface; pin Arduino core **3.3.2**. Availability on this machine does not prove operation on the owner's hardware.

Sources and version details: [TECH_RESEARCH.md](TECH_RESEARCH.md).

## Memory estimate

At PCM16 mono, a one-second ring costs 32,000 bytes. A 1024-sample PCM window is 2,048 bytes; separate 1024-float real/imaginary FFT arrays cost 8,192 bytes. Shared core plus PCM therefore needs approximately 10 KiB, excluding small metadata and runtime. A 2048-window equivalent would need 20 KiB. This increment uses streaming windows rather than the one-second ring. Target `.map` / `size` measurements must replace these estimates after linking; stack, driver, DMA, and network budgets are separate.

## Deferred hardware gates

External STM32 microphone, accelerometer, I2S/I2C pins, DMA timing, cross-sensor synchronization, and Ethernet allocation remain unresolved. Those drivers must wait for exact parts and pin-conflict review. This review clears UART bring-up and the portable core only, not the full sensor design.
