# OpenFault Lab on a Bambu Lab P1S

**Goal for the first run** — Can the same ordinary print phase produce a repeatable acoustic baseline? The printer is an external sound source. The detector uses only a NUCLEO-C5A3ZG and an ICS-43434. No printer connection, control software, separate fan, accelerometer or raw audio is needed.

## Position the microphone

```text
Top view, outside the enclosure                     fixed, independent support

  +-----------+      air gap, start at 20 cm       +-------------------------+
  |    P1S    |  · · · · · · · · · · · · · · · ▶   | port ◀ ICS-43434        |
  | side wall |                                    |          │ six leads    |
  +---door----+                                    |   NUCLEO-C5A3ZG         |
                                                   +----------│--------------+
                                                              USB power
                                                              optional Mac log
```

1. Keep the existing [six CN7 jumpers](ACOUSTIC_MVP.md#wiring). Both boards and all wiring stay outside. Keep the microphone off the printer and its vibrating panels. Aim the actual sound port at the middle of a fixed side panel. Keep the port unobstructed and clear of direct air, vents, moving parts, door travel and heat.
2. Mark both positions. Measure panel-to-port distance and height. **20 cm is a starting trial**, independent of any clearance the printer needs. Keep the printer's normal safe door, lid and ventilation settings for that material. Record them. Do not open the printer or change cooling for the test.
3. Use ST-LINK USB power. The detector runs locally. Use the Mac view below for the first trial so the calibration summary is actually observed. Normal v2 sends features and status only.

The [P1S Quick Start Guide, specifications](https://cdn1.bambulab.com/documentation/quick-start-59b0cefdc0fc4/P1S/English%20version-Quick%20Start%20Guide%20for%20P1S.pdf#page=13) lists several controlled fans. Sound can change with cooling and toolpath during a healthy print. No printer state is inferred automatically.

For optional Mac-only analysis of acoustic patterns against observed printer status, see [Print context and reference projects](PRINT_CONTEXT.md). Keep the Mac and board baselines separate.

## Acoustic phases with ae_v3

Only use this interpretation when the boot record reports `ae_v3`. Follow the [phase guide](AE_V3.md). Keep the fixture fixed. After startup, LD3 can stay blue during preparation, uncertain sound, learning and verification. Look for `phase=running` before measuring operating alerts. Green while idle has a different meaning. Red with `phase=signal_loss` calls for an input check. No B1 press is required for normal operation.

## Automatic startup with ae_v1 or ae_v2

Use this path only for a verified [model LED build](C5_AUDIO_PLAN.md#automatic-startup-and-model-leds). The indicator works locally. A complete host audit needs the boot record and all feature windows at 230400 baud.

1. Start monitoring during a stable, representative sound. A quiet room produces a quiet-room baseline. The microphone cannot tell when printing begins.
2. Leave the position fixed and let blue LD3 finish in about 30 seconds. No button press is needed. Green LD1 means a match. Red LD2 signals a sustained change or unusable input. Alternating red and blue means calibration failed.
3. Leave the reference frozen during observation. Use B1 only to deliberately replace it after moving the microphone, changing phase or correcting a rejected calibration. An SRAM trial ends on power loss. Reconnecting USB can start the older Flash firmware.

The [ae_v2 build](C5_AUDIO_PLAN.md#ae_v2-calibration) retries up to twice after a rejected fit. A low-level baseline can be accepted by the board while remaining unsuitable for labeled printer evaluation. An idle-to-print transition can produce a red alert. Keep the time of printer startup, movement of the microphone and any environmental interruptions separate from confirmed fault labels.

## First run with the earlier level detector

**Joining a print in progress** — Keep the job running. Mark the idle interval as unavailable. Wait for a steady middle section and start with step 2. Record only the phase the operator can confirm. A second interval within the same print is still part of the same session. No printer network access is needed.

| Step | What to do | What to keep |
| --- | --- | --- |
| 1. Background | Observe 60 seconds of idle room and printer sound with the fixture fixed. | Note other equipment and the idle state. Treat any automatic boot baseline as context only. |
| 2. Select a phase | Use a normal job with repeating middle layers, for example a tall simple wall. Select at least 95 seconds with similar paths, speeds and cooling. Skip heating, homing, leveling, purge, first layers and abrupt transitions. | Write down the file ID, profile, material, layer range and fan settings before looking at alerts. |
| 3. Learn | At the start of that phase press and release **B1 once**. Leave both boards still. Wait about 32 seconds for blue LD3 to finish. | Expect 32 settling windows then 468 collection windows. Keep every summary, including failed attempts. |
| 4. Observe | If the phase stays comparable and the baseline passes, mark `walls_normal` and collect a fresh 60 seconds. End the marker before the phase changes. Leave B1 alone. | Count alert onsets during normal exposure. Record interruptions, clipping, resets, gaps and overruns. |
| 5. Repeat | Repeat at the same phase on two more independent jobs. Keep separate session IDs. | Compare all three first attempts, including rejected fits. Record mean, standard deviation, retained count, alert count and duration for each run. |

If the chosen job has no comparable interval, record that limitation and choose a more repetitive job. A rejected fit calls for a steadier phase or placement. Start a fresh labeled interval after any B1 retry. If conditions shift mid-run, keep the original run and record where it changed.

## Read the result

| Indicator | Interpretation |
| --- | --- |
| Solid blue LD3 | Settling or collecting. No anomaly decision yet. |
| Alternating red LD2 / blue LD3 | Firmware rejected calibration. Check the reason, then retry with B1 during a steady phase. |
| Green LD1 | The current board rule is in its normal state. Check baseline quality separately. |
| Solid red LD2 | Possible change or halted device error. Check continuity and the error journal before interpreting it. |

The **December 2 firmware** can still show green after a broad fit. With the printer metadata, the Mac flags a reported standard deviation above 3.00 dB as **HOST REJECTED BASELINE**. A missing summary shows **BASELINE UNKNOWN**. Wait for a new B1 calibration. Neither status qualifies a labeled reference.

The **December 16 candidate** also checks this on the MCU before scoring. It rejects an excessive retained sample standard deviation with `unstable_baseline`. The 3.00 dB limit is provisional. It caps the default 6× entry distance at 18 dB. It does **not** imply sensitivity to a 3 dB change. Brief interference can still pass. See [replay evidence](VALIDATION.md).

## Optional feature journal on the Mac

Copy [session.p1s.example.json](../dataset/session.p1s.example.json) into an ignored folder such as `outputs/prep/p1s_01.json`. Fill every placeholder with actual measurements and verified firmware provenance. For a local build record its base commit, the exact ELF hash and the working-tree changes in the notes. Keep `raw_capture` false. Use the ELF matching the installed firmware. A local hash check alone cannot verify the board contents.

After selecting the intended serial port and authorizing the observation, use a new output folder. Opening a port may affect serial control lines. This command sends no reset or programming command.

```sh
.venv/bin/python tools/live.py --port /dev/cu.EXPLICIT_PORT --source microphone \
  --metadata outputs/prep/p1s_01.json --elf PATH_TO_CONFIRMED_ELF \
  --seconds 1800 --out outputs/p1s_01
```

Open [the local dashboard](http://127.0.0.1:8765). Use **Start scene** and **End scene** only after calibration. The journal preserves the firmware verdict `baseline_valid` separately from `printer_baseline_usable`. The latter uses the rounded summary. The MCU compares unrounded values. For a retrospective cross-check after the [native build](../README.md#run-the-native-checks), run `python3 tools/audit_calibration.py outputs/p1s_01/events.jsonl`. It needs all 500 contiguous windows for each reported attempt.

**Pilot decision** — First check whether all three first attempts produce usable same-phase fits, complete labeled exposures and continuous, unclipped data. Report mean drift and every alert, even when all fits pass. If the results vary, change one factor at a time, beginning with phase and air exposure. Freeze the chosen setup before testing new whole print sessions. Idle versus printing is a contrast check. Mechanical fault detection and whole-print accuracy remain untested.
