# Current risks and limits

> Scope change, December 1, 2026: the current project is acoustic only, with USB to a laptop. The December 2–15 increment covers measurement validity, the live view and labeled controlled experiments. Vibration, TinyML, Ethernet, DMA and CubeMX2 regeneration are deferred. Earlier plans and bench results below are retained as history; see [the current experiment protocol](EXPERIMENT_PROTOCOL.md) and [validation](VALIDATION.md) for current evidence. CubeMX2 regeneration is still due in early January before submission.

| Risk | Current response | Verification still needed |
| --- | --- | --- |
| Synthetic data mistaken for sensor results | STM32 and host emit `source=synthetic`; XIAO emits `source=microphone` | Inspect hardware boot logs |
| Noise/speed changes trigger alerts | Per-installation calibration; frozen RMS baseline with debounce; no fault labels | Session-based false-alarm testing |
| Quiet startup establishes wrong baseline | Run normally before boot, or send `r` to XIAO to recalibrate | Compare normal speeds and calibration stability |
| Audio capture overruns while processing/output runs | Small streaming frame and no filesystem/network work | Instrument overruns, timing, and USB disconnect behavior |
| ST sample oscillator or solder-bridge assumptions differ | Keep reference init unchanged and document PA2/PA3, HSE assumptions | Inspect exact board schematic/revision |
| Stack use exceeds reservation | STM32 reserves 4 KiB; static FFT workspace | Hardware stack watermark and full call-chain analysis |
| XIAO is a different platform | Shared core, explicitly separate acquisition adapter | Final competition demonstrator must use STM32C5 |
| External sensor drivers are not designed | No guessed STM32 I2S/I2C mappings | Exact sensor BOM, timing and pin-conflict review |
| Dataset leakage through re-cut recordings | Reject repeated session IDs, paths and exact used PCM hashes; split before windowing | Audit recording provenance for edited or overlapping excerpts |
| Offline timeline confused with MCU latency | Label window-end detection delay separately from host arrival and inference time | Real device timestamps and timing instrumentation |
| Sequence gaps confused with DMA integrity | Event logger reports gaps, wraps and boot epochs | Device-side overrun counters; sequence continuity alone is insufficient |
| ST components mistaken for MIT project code | Download dependencies separately; retain notices | License review before distributing binaries |

No public accuracy, fault-diagnosis, cross-device generalization, or remaining-life claim is supported by this increment.
