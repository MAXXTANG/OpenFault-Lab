# Experimental raw capture and transport gate

Normal monitoring never transmits or persists raw audio. `OF_RAW_CAPTURE` defaults OFF and `raw_frame.c` is added to the STM32 target only when ON. Normal ELF checks must show no `of_raw_audio`, `of_raw_json`, `of_spike_sample` or `OFR2` path. Short acquisition buffers are transient RAM, not retained recordings. The legacy XIAO target remains unchanged and feature only.

## Separate experimental builds

```sh
.venv/bin/python tools/build_stm32.py --build build/v2-spike --raw-capture --raw-spike
.venv/bin/python tools/build_stm32.py --build build/v2-raw --microphone --raw-capture
```

The spike uses deterministic synthetic signed samples, 1024 per frame, and real VCP transmission. It does not acquire room audio. The microphone experimental build uses the same 24-bit feature computation as monitoring. **December 2 decision: retain PCM24 at 921600 baud.** The interrupted physical spike establishes transport capability on its contiguous prefix, but did not close cleanly and remains invalid for evaluation. The maintainer instructed that it must not be repeated. Real microphone/I2S-load validation remains pending; see [VALIDATION.md](VALIDATION.md). Format/baud changes require a separate decision and image approval. Builds never program the device. `OF_RAW_SPIKE=ON` is rejected unless raw is enabled and the microphone is disabled. Current v2 image fingerprints are in [V2_FLASH_PLAN.md](V2_FLASH_PLAN.md).

At 15957 Hz, PCM24 payload is about 47.9 kB/s and PCM16 about 31.9 kB/s; 921600 baud 8N1 has a theoretical 92.16 kB/s capacity before framing, JSON and USB/scheduling overhead. These are estimates. Native tests and a baud configuration API do not establish ST-LINK VCP capacity. LD3 flashes with a 250 ms half-period (2 Hz) in every raw-mode state, including halted errors; the boot event declares raw capture, bit depth, baud and spike mode. Physical indication and timing are untested until approved hardware execution.

## Framing v2

All messages in raw mode use this **20-byte little-endian header**, followed by payload. Normal mode remains plain JSONL.

| Offset | Type | Meaning |
| --- | --- | --- |
| 0 | 4 bytes | ASCII `OFR2` |
| 4 | uint8 | 1 = audio; 2 = UTF-8 JSON event |
| 5 | uint8 | 16/24 for audio; 0 for JSON |
| 6 | uint16 | 1024 audio samples; 0 for JSON |
| 8 | uint32 | Separate modulo-2^32 sequence per audio/JSON stream |
| 12 | uint32 | Payload bytes, 1–3072 |
| 16 | uint32 | CRC-32/ISO-HDLC: reflected polynomial 0xEDB88320, init/xorout 0xFFFFFFFF |

CRC covers header bytes 0–15 followed by payload, excluding the CRC slot. Audio is interleaved with framed JSON, so arbitrary audio bytes cannot be mistaken for newline JSON. Audio sequence equals the matching feature event sequence. Signed PCM24 is packed in three little-endian bytes without gain. PCM16 fallback divides signed 24-bit samples by 256 toward zero, without gain; MCU features remain computed on the original 24-bit samples. Boot precedes audio; one contiguous session cannot cross a reset. Serial startup explicitly waits for the first CRC-valid raw v2 boot at JSON sequence 0. Any earlier VCP bytes are retained separately in private `startup_prefix.bin` with counts/hash in `startup.json`; they are not silently joined to a waveform. The timed raw duration begins at that boot. No resynchronization or byte dropping is allowed after it.

The host rejects post-boot invalid magic/type/count/length, CRC, pattern, gaps, duplicates, backward sequences, audio/feature mismatches, unexpected boot/mode and overruns. It stops at the first error, preserves the contiguous prefix and sets `valid_for_evaluation=false`; it never fills silence or joins across a lost frame. Counters and invalid segments remain in `session.json`. Keep the failed files; correct the cause and record a new session. A timed stop waits for a complete audio/feature pair. A truncated file/timeout is a failure.

## Recording

Install `requirements.txt` into the repo `.venv`; pySerial 3.5 provides POSIX/macOS custom baud handling. Its [official API documentation](https://pyserial.readthedocs.io/en/latest/pyserial_api.html) explicitly notes that high baud support is device dependent and opening can affect RTS/DTR through the OS/driver. The tools hold requested RTS/DTR inactive, send no serial bytes and issue no reset/programming command. Do not assume opening is electrically inert.

Prepare truthful metadata from [session.example.json](../dataset/session.example.json); supply an ELF with exactly its declared SHA-256. The template alone is not a completed fixture record.

For the deterministic `--spike` only, fan voltage/distance may be `null` and fan/direction fields must say not applicable; no fan is measured. Acoustic capture still requires positive measured fixture values. This avoids inventing fixture measurements for a transport-only test.

After explicit approval for the particular image/run, start listening before boot:

```sh
.venv/bin/python tools/capture_raw.py --port /dev/cu.EXPLICIT_PORT --spike \
  --baud 921600 --seconds 605 --metadata outputs/prep/spike.json \
  --elf build/v2-spike/openfault.elf --out outputs/spike_01
```

For an acoustic trial with operator markers, use the dashboard:

```sh
.venv/bin/python tools/live.py --port /dev/cu.EXPLICIT_PORT --source microphone \
  --raw --consent-controlled-audio --baud 921600 --seconds 600 \
  --metadata outputs/prep/aba.json --elf build/v2-raw/openfault.elf --out outputs/aba_01
```

The stand-alone recorder also accepts `--consent-controlled-audio` instead of `--spike`. `--input <binary>` replays a previously captured framed stream and records `transport=binary_replay`; this cannot satisfy the physical spike. Acoustic capture saves `audio.wav`, `events.jsonl`, `session.json`; unreviewed files remain ignored and private. The dashboard's S/E markers are written by the single raw journal writer, alongside MCU events.

### WAV checkpointing and interrupted-file recovery

The host recorder now writes PCM through an unbuffered file and updates RIFF/data lengths after every complete audio frame using the public `wave.writeframes()` operation. Finalization additionally computes lengths from **physical file bytes**, covering an interrupt between a completed OS payload write and advancement of Python's counters. Both CLI entry points translate SIGTERM into normal unwinding; Ctrl-C also finalizes the WAV. A SIGTERM-aborted raw dashboard worker is marked interrupted even if it stops after a complete pair. Dashboard Ctrl-C remains an intentional pair-boundary stop; experimental completeness still requires closed labels and the protocol checks. Corrupted/missing frames, interrupted capture failures or incomplete audio/feature pairing remain invalid. A correct WAV header alone never establishes experimental validity.

This addresses process interruption; it is not an atomic filesystem/power-loss guarantee. SIGKILL cannot run cleanup, so a kill in the middle of a header/data operation can still require recovery. Tests cover readable checkpoints before close, abrupt exit after two pairs, SIGTERM, SIGINT, a payload/counter interruption, copy-only repair and rejection of partial PCM samples. Validate a real microphone recording separately before ABA acceptance; no raw microphone image/run is authorized by this host change.

To recover this recorder's canonical mono PCM16/24 header, write a **new copy** and a new report in an existing output directory:

```sh
.venv/bin/python tools/repair_wav.py --input ORIGINAL.wav \
  --output outputs/NEW-repaired.wav --report outputs/NEW-repair.json
```

The tool derives lengths from file size, verifies them through a WAV reader, and requires unchanged source and bit-identical payload. It refuses overwrite, unfamiliar layouts and partial PCM samples; it never invents audio or reconstructs missing CRC/session metadata. The December 2 spike copy was repaired and independently pattern-checked at `outputs/wav_repair_20261202_01/`: **9128 windows / 9,347,072 samples**, zero pattern mismatches, payload unchanged. The journal has 9129 pairs, so one unpersisted window remains missing and `valid_for_evaluation=false`. Original WAV/header and missing `session.json` remain untouched.

## Consistency and acceptance

```sh
.venv/bin/python tools/offline.py capture --session outputs/aba_01 \
  --extractor build/host-v2/pcm_features --out outputs/aba_01_comparison
```

This existing offline CLI now accepts PCM24/PCM16 mono at 15000–17000 Hz in its `capture` subcommand, preserving the WAV's integer clock rather than relabeling 15957 Hz as 16000 Hz. Legacy `demo/evaluate` remains a 16 kHz PCM16 linear-reference workflow. Compare the same 1024-sample windows in order, using the shared C analyzer, no resampling/gain, and the matched sequence in the original JSONL. For PCM24 the initial absolute RMS/band tolerance is 0.03 dB, covering centi-dB rounding and platform float differences. This tolerance is a design choice to confirm on hardware. Dominant-bin and sample/clip checks can be inspected in the extracted features; a dB match alone does not calibrate the microphone.

For PCM16, report a conservative amplitude-error bound of 2/32768 FS and derive a per-comparison dB tolerance from the 24-bit RMS/band amplitude. Comparisons below this bound are explicitly quantization limited, not counted as evidence of 24-bit fidelity. A quiet signal may make PCM16 unsuitable even if the transport passes.

A completed transport-gate pass requires a real ≥600 s spike with zero CRC, pattern, framing and sequence errors. The December 2 interrupted run is recorded separately as capability evidence with incomplete closure, not a completed pass; the maintainer's decision is to proceed without repeating it. The next microphone raw session must independently have zero CRC/missing frames, `overrun=0` and an actual WAV/MCU comparison. Build/native results are separate evidence.

## Corrected spike acceptance — December 2, 2026

The spike is synthetic and **does not include I2S ISR load**. Passing it establishes transport/pacing only. A separate microphone raw session must demonstrate `overrun=0` under real capture load; it must also pass CRC/frame/sequence checks and WAV/MCU consistency.

The earlier 64.2 ms / 9427-frame synthetic criterion was proposed by Claude and was incorrect; it was not an implementation defect. Synthetic pacing calls `HAL_Delay(64-elapsed)`. The pinned [official HAL2 implementation](https://github.com/STMicroelectronics/stm32c5xx-drivers/blob/9cc83edc954b163ab86bf7e2f16a5356c2d38680/hal/stm32c5xx_hal.c) adds one tick to the requested delay, and the measured cadence is **65 ms**. This is not the microphone sampling clock.

Run `tools/check_spike.py --session SESSION --expected-elf-sha256 APPROVED_SHA256 --out NEW_REPORT.json`. A completed physical serial spike requires matching audio/feature counts, zero integrity/gap/overrun counters, one boot, no B1 resets and complete/valid final metadata. First-to-last host feature exposure must be 600–611.05 s, excluding pre-boot waiting. Frame volume is checked against **first-to-last device span / 65 ms, plus one endpoint frame**, with one-frame rounding tolerance; there is no fixed 9427-frame target.

The cadence rule is stable 65 ms without cumulative lag. Its explicit software interpretation allows ±1 ms tick phase relative to the first paired feature. A larger isolated timestamp excursion is allowed only if the next pair returns to that ±1 ms phase; final phase must also be within ±1 ms. A 73/57 ms pair is compensated jitter (130 ms total); a permanent delay, multi-frame phase excursion or steadily slower stream fails. Excursion size and all interval counts remain visible in the report. This corrected rule is applied after the recorded run, not represented as a pre-registered test.

**Microphone raw sessions use I2S timing:** `1024 / sample_rate_hz`, approximately **64.17 ms** at the declared 15957 Hz. Do not apply the synthetic 65 ms gate to them. They require `overrun=0` with the same strict integrity/continuity checks and same-window WAV/MCU consistency. A derived clock is not an independent clock measurement.

The frozen audio header has no uptime field. The script pairs each audio sequence with its matching `feature.uptime_ms`, checked one-to-one by the recorder, to compute device intervals. These timestamps occur after the raw transmit in the frozen image; they measure successive paired-window pacing, not an I2S acquisition clock. Host arrival gaps are also reported, separately from MCU intervals.

Native acceptance tests cover 65 ms pacing, compensated jitter, cumulative/permanent lag, persistent/unrecovered excursions, incomplete capture, count mismatch, replay and an incorrect ELF digest. No constructed case is counted as a measured VCP pass.

For the interrupted run only, an explicit read-only analysis is available:

```sh
.venv/bin/python tools/check_spike.py \
  --session outputs/spike_sram_20261202_01/capture --post-hoc \
  --metadata outputs/spike_sram_20261202_01/metadata.json \
  --elf build/v2-spike-ram/openfault.elf \
  --expected-elf-sha256 40ab30c80d7f428ad8bc311165d852d047e1308320e66d5402bd37ef9b9522e7 \
  --out outputs/spike-post-hoc-NEW.json
```

Expected exit status is **2**, with `passed=false`, `valid_for_evaluation=false` and a separate `cadence_passed` result. This mode reads physical PCM bytes beyond a stale canonical WAV header to check the deterministic prefix; it never repairs the original WAV, creates missing session metadata, reconstructs unavailable wire CRCs or upgrades an interrupted recording to a completed pass. See VALIDATION for the actual 9129 journal pairs versus 9128 persisted PCM windows.

### Frozen image approval boundary

The maintainer's first scoped approval named SHA-256 `2d5b24a65fa0449e77aad6f93626da6461bc758273b3d357d88377c387985309`. The on-disk `build/v2-spike-ram/openfault.elf` had already been rebuilt for the int64 DC-sum correction and has SHA-256 `40ab30c80d7f428ad8bc311165d852d047e1308320e66d5402bd37ef9b9522e7`. **The mismatch stopped all device operations, and a replacement approval was requested.** No reset/halt, backup, SRAM load or return reset was performed under the mismatched approval. The maintainer subsequently explicitly approved the current `40ab30...` image for the identical restricted sequence. A fresh pre-execution check matched, and the authorized run uses `outputs/spike_sram_20261202_01/`. The mismatched-image stop remains part of the history. Source-only calibration/clipping/no-signal changes and native tests do not rebuild or alter this frozen ELF. Final measured results belong in VALIDATION.md.
