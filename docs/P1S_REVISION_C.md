# Revision C · first complete P1S print

**Executed January 1, 2027.** See [the two results](VALIDATION.md) and [D replay](P1S_REVISION_D.md). This is the original protocol. Use an independent ordinary print to test startup, sustained monitoring, finishing and return to idle. Preserve the [January bench result](VALIDATION.md#revision-c-single-sram-bench-trial) as a separate session. Do not train on this job before evaluation.

## Before printing

1. Obtain a fresh, single-run authorization for the exact SRAM image and exclusive access from the other board user. Check the probe identity, supply, free serial port and BLE peripheral. Keep the original Flash reference and two matching full readbacks. Stop on mismatch. No Flash, option byte or protection changes.
2. Use the [bench image and fixed profiles](VALIDATION.md#revision-c-offline-candidate). Check the ELF hash. Place the microphone outside the rear enclosure about 5 cm away, clear of direct airflow, moving parts and the waste chute. Secure the cable. Record actual placement and whether the printer is powered and idle.
3. Start a fresh USB journal at 230400 baud from boot. Require ae_v3 and revision C, microphone at 15,957 Hz, raw capture off. Subscribe once via the [Mac dashboard](BLE.md#mac-wireless-dashboard) during startup. Avoid a second BLE client.
4. Record idle for at least two minutes. Wait for successful calibration and a valid idle decision before starting the job. If calibration fails, keep the failure record and observe automatic retries. Do not press B1, reset, move the mic or inject faults. A delayed retry only applies to the unstable-baseline condition.

## During and after the job

Record Bambu Studio observations in UTC with the same-job check, displayed stage, percent, layer and total layers. Sample preparation, first layer, sustained printing, any observed pause or material change, and finishing. Check at least every ten minutes while stable and more often near changes. Mark unknown intervals explicitly. Printer observations never enter model decisions. Do not control the printer from the monitor.

- Record gaps, subscription boundaries, resets, clips, overruns and health flags. A BLE fault fails the wireless test. Continue USB independently if the target and acquisition remain healthy. Keep each break separate. Never reload automatically.
- Record the last finishing and first explicit completed observation. Zero minutes remaining is insufficient. Keep capturing for at least 300 seconds after confirmed completion. Distinguish cancellation, another job and a missing completion witness.
- Close BLE first. Retain USB through a disconnected radio health report. Restore original Flash execution, compare the full post-run readback with both backups, verify the vector and advancing tick, close connections and release the shared board.

## Evaluate each channel separately

Use a fresh private output directory. For a continuous paired capture from boot run

```sh
.venv/bin/python tools/audit_ble.py --from-boot --revision-c \
  --usb "$USB" --ble "$BLE"
.venv/bin/python tools/phase_replay.py --revision-c --verify \
  --journal "$USB" --weights "$WEIGHTS" --profiles "$PROFILES" --out "$REPLAY"
```

Require matching USB replay, no window gaps, clipping or overruns, and actual running decisions during observed printing. Report time to first running, running fraction, unconfirmed time and alert intervals. A zero-alert run without coverage is inconclusive. For wireless, require one uninterrupted subscription, no missing or invalid packets and no USB mismatches. Report the confirmation delta separately. Retain incomplete attempts even if the strict audit cannot align them.

Compare the five minutes before and after first observed completion. Report alert windows, episode length, time to idle and any later re-entry. A useful development target is idle within 30 seconds and no further alert in the remaining observation period. Check whether a pause was mistaken for completion. A normal print cannot measure fault sensitivity.
