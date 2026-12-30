# Acoustic MVP bench guide

**December 16, 2026** — Start with the [external P1S pilot](P1S_QUICKSTART.md). Keep the [same six jumpers](#wiring). The guarded fan setup below is historical. The candidate adds a calibration stability check to the December 2 normal build.

> Scope change, December 1, 2026: the current project is acoustic only, with USB to a laptop. The December 2–15 increment covers measurement validity, the live view and labeled controlled experiments. Vibration, TinyML, Ethernet, DMA and CubeMX2 regeneration are deferred. Earlier plans and bench results below are retained as history; see [the current experiment protocol](EXPERIMENT_PROTOCOL.md) and [validation](VALIDATION.md) for current evidence. CubeMX2 regeneration is still due in early January before submission.

Scope agreed December 1, 2026: **NUCLEO-C5A3ZG + one ICS-43434 microphone + a guarded low-voltage fan**. The maintainer has a 9 V computer fan and a six-pin microphone module marked `SEL LRCL DOUT BCLK GND 3V`. The microphone labels are maintainer-reported; the breakout schematic has not been supplied. An Arduino sensor-kit sheet shows sound comparators, tilt/tap/shock switches and buzzers, but does not establish possession of a three-axis accelerometer. Vibration sensing remains a later increment.

The first useful loop is continuous acoustic capture, normal-only calibration, a frozen RMS baseline, an anomaly score, three state LEDs and a feature-only host log. This is an acoustic anomaly demonstrator; it does not identify mechanical faults. FFT dominant frequency is reported but does not yet contribute to the RMS detector score. Changing microphone distance or fan speed may change the score without implying damage.

December 1 acceptance: the owner confirmed B1 calibration with the fan running, LD1 normal, LD2 when airflow directly hit the microphone and LD1 recovery after moving back outside direct airflow without relearning. Treat this as a warning/recovery demonstration driven by nuisance airflow; it does not establish mechanical-fault sensitivity. Keep the microphone out of direct fan airflow for future normal baselines. See [VALIDATION.md](VALIDATION.md) for clipped peaks, early pre-calibration reboot events and measurement limits.

## References and reviewed configuration

- [ST UM3616, Rev 2, March 2026](https://www.st.com/resource/en/user_manual/um3616-stm32c5-nucleo144-board-mb2310-stmicroelectronics.pdf), sections 6, 7.5, 7.8, 7.9, 7.12 and table 15: CN1 ST-LINK, 48 MHz HSE, PA2/PA3 VCP, user LEDs and CN7 pins. Physical PCB revision and solder bridges must still be checked on the received board.
- [ST DS15137 alternate-function table](https://www.st.com/content/st_com/en/technical-documents/stm32c5a3cg_asset/chunk-010-topic-stm32c5xx-db-ds-alternate-functions.html): PC10 I2S3_CK, PC11 I2S3_SDI and PA4 I2S3_WS use AF6. PA4 avoids PA15's debugger connection; PA2/PA3 remain dedicated to VCP. This selection does not use the board's RMII pins.
- [TDK ICS-43434, DS-000069 v1.2](https://www.invensense.tdk.com/en-us/products/microphone/ics-43434): 24-bit Philips I2S, 64 bit clocks per stereo frame, LR low selects the left slot. Nominal 16 kHz uses the microphone's low-power operating range, not its high-performance range. The microphone needs no MCLK.
- Pinned ST CubeC5/HAL2/LL **2.1.0**, revisions already enforced by the STM32 CMake target; [official LL source](https://github.com/STMicroelectronics/stm32c5xx-drivers/blob/9cc83edc954b163ab86bf7e2f16a5356c2d38680/ll/stm32c5xx_ll_spi.h). Application code uses the actual SDK declarations. ST-generated system/UART initialization is reused without regeneration.

## Deployed normal-v2 core

**Candidate delta** — After retention and no-signal checks, the new shared detector rejects retained sample standard deviation above `max_baseline_std_db` (default 3.0 dB). The firmware emits `unstable_baseline`, preserves measured scatter and keeps scores inactive until B1 retry. Alert and recovery thresholds are unchanged. This change has [offline evidence](VALIDATION.md) only.

The current STM32 source uses unamplified signed 24-bit samples, 12 logarithmic 60–7500 Hz band energies and dBFS relative to 8388608. The 15957 Hz integer rate has Nyquist 7978.5 Hz, above the upper band edge. Hann-weighted one-sided band power is normalized by `N * sum(Hann^2)` with factor 2 except Nyquist; bin centers in each half-open band are summed. These are integrated band energies, not per-Hz spectral density or calibrated SPL. RMS removes window DC before squaring. Silence/band floor is -160 dBFS, explicitly a reporting floor.

The initial detector score is `abs(rms_db - mean_db) / max(std_db, 0.5 dB)`. CMake parameters `OF_STD_FLOOR_DB`, `OF_ENTER_SCORE`, `OF_EXIT_SCORE`, `OF_ENTER_WINDOWS` and `OF_EXIT_WINDOWS` expose the settings. Defaults are entry 6 for 3 valid windows and recovery 3 for 8 valid windows. The lower recovery threshold and approximately 0.51 s recovery persistence reduce chatter; they are engineering starting values, not fitted/tested sensitivity. Clipped windows count toward anomaly-entry evidence when their score is high. They retain quality flags and cannot count toward recovery. This supersedes the initial candidate behavior that suppressed entry under clipping.

B1 **release** starts 32 settling windows (~2.05 s), then 468 collection windows (~30.03 s). Startup also uses this sequence after the existing 500 ms I2S discard. Clipped windows are rejected; the remaining dB values are filtered by median/MAD (`max(3 * 1.4826 * MAD, 1.5 dB)`). Frozen mean/sample standard deviation use retained values. Rejecting more than 25% or retaining fewer than four windows invalidates calibration with reason `excess_rejection`. Acquisition/features keep running with calibrating state and alternating red/blue at 2 Hz, green off; B1 release restarts settling/calibration without a reboot. The failure summary is emitted once per attempt. Record all exclusion counts. Native tests do not prove transient rejection adequacy on a real fan.

Four int32 windows use 16 KiB versus the old 8 KiB PCM16 queue; the FFT workspace uses 8 KiB and robust calibration arrays 4 KiB. Actual linked allocations and the 4 KiB reserved stack are in [VALIDATION.md](VALIDATION.md). The observed ordinary foreground-plus-UART budget is 38 ms, with a 66 ms calibration-finalization lifetime peak; ISR CPU cost and stack high-water remain unmeasured. DMA remains deferred. Normal firmware uses plain feature-only JSONL v2 at 115200; **do not add feature fields at this baud**. The raw path is compiled separately and not linked by default; see [RAW_CAPTURE.md](RAW_CAPTURE.md). One-second dB smoothing is [offline research only](SMOOTHING_ANALYSIS.md); it is not in deployed firmware.

Reset reporting was checked against [RM0522 Rev 1, section 9.3.4 and RCC_RSR](https://www.st.com/resource/en/reference_manual/rm0522-stm32c5-series-armbased-32bit-mcus-stmicroelectronics.pdf#page=253) and pinned [HAL2 RCC header/source](https://github.com/STMicroelectronics/stm32c5xx-drivers/blob/9cc83edc954b163ab86bf7e2f16a5356c2d38680/hal/stm32c5xx_hal_rcc.c). `HAL_RCC_GetResetSource()` reads masked `RCC->RSR` before system initialization; `HAL_RCC_ClearResetFlags()` forces then releases RMVF. Boot reports the bitmask, preserving combined causes: bit 26 PIN, 27 BOR/POR, 28 software, 29 IWDG, 30 WWDG, 31 low-power. A zero mask is unknown/previously cleared, not proof of no reset. On-site black RESET reported PIN; HotPlug/SWrst reported SFTRST+PIN. USB power-up boot flags were not captured and BOR/POR remains pending; see VALIDATION.

### If fan/background separation is too small

Report the actual off/on band differences first. [TDK DS-000069 v1.2](https://invensense.tdk.com/wp-content/uploads/2016/02/DS-000069-ICS-43434-v1.2.pdf#page=1) lists low-power rates 6.25–18.75 kHz (230 µA, 64 dBA SNR) and high-performance rates 23–51.6 kHz (490 µA, 65 dBA SNR). The present ~15.96 kHz setting is low-power. A higher rate could change noise/aliasing behavior but offers only a nominal 1 dBA SNR improvement in those specifications; it does not guarantee useful separation in this fixture. It also raises I2S interrupt rate, raw bandwidth, processing pressure and changes the frequency resolution/window duration unless N is increased. At ~32 kHz PCM24 payload alone is ~96 kB/s, exceeding theoretical 921600 8N1 capacity. Rework clock, timing, calibration counts, bands, transport and memory budgets only after a separate decision. No high-performance-mode change was made.

## Wiring

Disconnect USB and all power before wiring. Use short leads and the connector/pin markings on the physical board. The fan uses its own rated low-voltage supply; do not drive it from a GPIO or the microphone's 3V3 wire.

| ICS-43434 module | NUCLEO-C5A3ZG |
| --- | --- |
| 3V | 3V3, CN7 pin 5 (third row, left) |
| GND | GND, CN7 pin 19 |
| SEL | GND, CN7 pin 20; a separate jumper selects left channel |
| BCLK | PC10, CN7 pin 1 |
| LRCL (word-select) | PA4, CN7 pin 32; also exposed as A2 |
| DOUT | PC11, CN7 pin 2 |

Use **3.3 V**, not 5 V. Verify module decoupling; the IC reference circuit specifies 100 nF near its supply. The MCU enables a data-input pull-down because the mic tri-states SD outside its active slot. A physical pull-down and shorter wires may be needed if signal integrity is poor; wiring alone does not prove correct data alignment.

The final wiring replaces the earlier CN7 pin 16 power suggestion with the electrically equivalent 3V3 pin 5, which is easier to locate. Pins 19 and 20 are separate GND terminals: use six independent jumpers, with no Y cable. With ST-LINK USB-C at the top and Ethernet at the bottom, CN7 odd pins run down the left column and even pins down the right, starting with 1/2 at the top. The local physical guide under ignored `outputs/wiring_20261201/physical-wiring.svg` uses the unchanged official board photo with explicit row markers. An AI-generated photo annotation was rejected for incorrect routing and must not be used for wiring.

## Historical v1 firmware behavior and limits (superseded by normal v2)

- I2S3 master receive, Philips format, 32-bit slots, no MCLK; the 24 meaningful bits occupy the upper part of each slot. The left slot is converted to PCM16 with fixed digital gain **8**, using a saturating, native-tested conversion.
- The existing 144 MHz peripheral clock divided by 141 and 64 clocks/frame gives **15957.4468 frames/s** (nominal 16 kHz). Features use 15957 Hz. The `health.sample_rate_hz` value is derived from clock configuration, **not an instrument measurement**. Do not interpret the nominal boot `sample_rate=16000` as measured exact sampling.
- A continuous SPI3 receive interrupt fills four 1024-sample RAM windows. The first 500 ms are discarded for startup. The foreground never holds off capture while transmitting UART. A peripheral overrun or full queue stops processing with `i2s_overrun`; an all-constant audio window stops with `no_audio_signal`. These checks do not establish microphone identity or acoustic fidelity.
- Initial calibration takes 32 windows, approximately 2.05 s. Keep the fan in the intended normal state. Blue LD3 means calibrating; green LD1 means normal; red LD2 means anomaly or a halted error. Inspect UART to distinguish anomaly from error.
- Press B1 to relearn a normal baseline. B2 resets the MCU. Calibration is volatile. There is no baseline persistence or trained ML model.
- Features use UART2 at 115200 8N1. Every 64 windows, a health record reports captured/processed counts, overrun count and maximum foreground processing plus UART time in millisecond tick units. This does not measure ISR CPU cost, stack high-water or sample-clock accuracy.
- Normal monitoring retains only short in-memory capture buffers and writes derived features/control events to the host. There is no raw-audio saving or transmission in this build.

## Reproducible build

Use Arm GNU Toolchain 14.3.Rel1, CMake and Ninja. Place the pinned SDK in `.deps/STM32CubeC5` using `tools/fetch_st_sdk.py`, or pass its existing verified path. With the compiler and CMake/Ninja on PATH:

```sh
cmake -S firmware/stm32c5 -B build/stm32c5-mic -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$PWD/firmware/stm32c5/arm-gcc.cmake" \
  -DST_CUBE_ROOT="$PWD/.deps/STM32CubeC5" -DOF_MICROPHONE=ON
cmake --build build/stm32c5-mic
```

Default `OF_MICROPHONE=OFF` preserves an explicitly synthetic target for board-only tests. Nothing in the build programs a device.

For temporary SRAM execution, use a **separate** directory and add `-DOF_RUN_FROM_RAM=ON`. This links code into the first 64 KiB of SRAM and data/stack into the remaining 192 KiB. ST startup sets VTOR from the linked vector table. The RAM runner refuses Flash-linked ELFs and requires an explicit probe ID. It uses pyOCD 0.45.0 and pyelftools, resets and halts before reading identity and all 1 MiB of original Flash into a new ignored output directory, checks chip ID/flash size and original vector plausibility, verifies SRAM read-back, then starts the reset handler. It does not erase or program Flash or option bytes. On the received board, factory OEMiRoT hides part of Flash after boot; a successful hot-plug upload can contain zeros and is not a complete backup. See [VALIDATION.md](VALIDATION.md).

```sh
python tools/run_stm32_ram.py --elf build/stm32c5-mic-ram/openfault.elf \
  --probe EXACT_STLINK_SERIAL --out outputs/ram_start_01
```

Reset or power cycling ends volatile SRAM execution and starts whichever firmware is currently installed in Flash. On December 1, the owner explicitly authorized a scoped temporary write-protection change; official STM32CubeProgrammer 2.24.0 then programmed and verified the microphone Flash target. Only pages 0–2 were erased. The original WRP value was restored, and all 26 displayed option fields matched their original values. Software reset and a maintainer-performed physical USB power cycle passed; the two-minute capture responded to reported speech/claps with anomaly and recovery states. Gain/clipping, application LEDs/B1 and the guarded-fan fixture still require acceptance. See [VALIDATION.md](VALIDATION.md) for exact settings and evidence. These board-specific protection values are not general defaults. The SRAM runner itself never mass erases, changes RDP, provisions keys or modifies option bytes.

## Acceptance sequence

1. Confirm USB ST-LINK identity and exact board revision. Reconnect CN1 after the wiring check.
2. Start the monitor **before** starting the SRAM image so the boot event is captured. Use a new output directory per run:

   ```sh
   python tools/monitor.py --port /dev/cu.EXPLICIT_PORT --source microphone \
     --session-id mic_baseline_01 --seconds 30 --out outputs/mic_baseline_01
   ```

3. Check the actual boot label, blue-to-green transition, nonconstant RMS, frequency response to a known sound and no clipping. A synthetic event stream is not microphone evidence.
4. Check at least 30 seconds of health records: no missing feature sequences, zero overruns, captured/processed counts staying close and foreground time below a 64 ms window. Validate longer sessions separately before unattended use.
5. With a stable fan position/speed, press B1, observe calibration then normal operation. Make a harmless, labeled change in sound level or microphone distance; observe anomaly and recovery. Treat this as an acoustic-change demonstration, not a diagnosed fault.
6. Repeat normal and variation sessions independently and preserve fixture notes. Do not report detection accuracy or false alarms/hour from a short bench demonstration.

The monitor intentionally aligns a timed serial capture at the first complete JSON line and drops a final incomplete line at its deadline, recording the exact discarded byte counts in `serial_boundaries.json`. Every complete interior line is still strictly validated. `session.json` records missing sequences, resets and incomplete/error status. Replay remains strict by default in `record_events.py`.

Actual results belong in [VALIDATION.md](VALIDATION.md). Pending hardware actions are not completed results.

## Source follow-up: no-signal calibration guard

The latest source additionally rejects a retained calibration mean below **-120 dBFS**, with `calibration_summary.valid=false`, `reason=no_signal`. It keeps acquiring/transmitting and permits B1 retry; no anomaly decision uses an invalid baseline. `OF_MIN_SIGNAL_DBFS` makes the guard configurable. A failed attempt remains in the journal; a later successful retry updates baseline validity without deleting the failure. Host tools keep recording instead of treating calibration failure as a transport error.

Official basis: [TDK DS-000069 v1.2, table 3, page 5](https://invensense.tdk.com/wp-content/uploads/2016/02/DS-000069-ICS-43434-v1.2.pdf#page=5) specifies typical low-power noise floor **-90 dBFS, A-weighted RMS**, and 64 dBA SNR at nominal 16 kHz; typical values are not guaranteed. Its sensitivity reference is a full-scale sine RMS, whereas this core normalizes RMS to signed-sample full scale (a ~3.01 dB reference difference). The initial -120 dBFS guard is therefore about 27–30 dB below the nominal noise order of magnitude, with deliberate margin for weighting/bandwidth/reference differences. It is an engineering guard for absent/implausibly tiny AC input, not a datasheet minimum, calibrated acoustic floor, or diagnosis of microphone failure. -120 dBFS corresponds to roughly 8.39 raw LSB RMS; zero/DC-only streams report the -160 dBFS reporting floor and fail. Confirm the threshold with fan-off real data before any sensitivity claim.

The frozen transport-spike ELF predates this source follow-up and is intentionally not rebuilt. New target linked memory, LED behavior and microphone performance for these source changes remain pending target build/physical verification.
