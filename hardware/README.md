# Hardware

Target board: **NUCLEO-C5A3ZG**, received by the maintainer December 1, 2026. ST-LINK identified Cortex-M33, device 0x45A, revision Z. The maintainer confirmed ICS-43434 wiring; first volatile SRAM execution produced continuous microphone features. Exact physical PCB revision and labeled acoustic performance remain unverified. See [validation](../docs/VALIDATION.md).

The [current P1S setup](../docs/P1S_QUICKSTART.md) uses only this board and an ICS-43434. The board supplies the microphone from 3V3. A USB cable provides board power and optional feature logging. The printer remains electrically separate. The independent fan and its supply belong to earlier trials.

The first acoustic MVP uses the maintainer's **ICS-43434**. Its AF6 pin map and CN7 connector numbers were reviewed against official ST documentation; the [bench guide](../docs/ACOUSTIC_MVP.md) lists wiring, clock derivation, interrupt capture and remaining physical checks. No accelerometer is selected for this scope; the tap/shock/tilt switches shown in the Arduino kit are not continuous waveform accelerometers.

Use safe, controlled operating variations. Do not damage equipment or alter rotating blades to create anomalies. Record fixture and sensor placement so measurements can be repeated.

## Available development hardware

The maintainer confirmed a XIAO ESP32S3 Sense on October 29, 2026. Its built-in PDM microphone was the earlier acquisition target, using GPIO42 clock and GPIO41 data per Seeed documentation. No extra microphone wiring is required for that target. The camera and SD card are unused. The current bench work uses STM32 plus ICS-43434; the accelerometer remains unselected.
