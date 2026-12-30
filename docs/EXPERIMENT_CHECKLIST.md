# Operator experiment checklist

For the current [P1S pilot](P1S_QUICKSTART.md#first-run), use the steps in that guide. This checklist applies only to the earlier guarded fan experiments.

Version 1, December 2, 2026. An unchecked item is pending, not passed. Copy this checklist into an ignored session folder and preserve the completed copy.

- [ ] Identify the guarded fan and confirm its label/rated low-voltage operating range.
- [ ] Secure fan, microphone and cables; retain the guard; remove loose objects and direct microphone airflow.
- [ ] Measure and record microphone distance, direction, mounting and obstruction-card positions.
- [ ] Confirm every proposed operating change is safe and within ratings; select a secured pad over loose screws.
- [ ] Ensure no person speaks during raw recording; remove identifiable background audio.
- [ ] For speech playback, record source, license and permission; keep that session private.
- [ ] Fill all `session.example.json` fields with actual values and anonymous notes.
- [ ] Record the firmware commit, exact ELF hash, schema, raw mode, baud and bit depth.
- [ ] Obtain a new explicit maintainer approval before each image write/run, protection change or physical reset procedure.
- [ ] Review the December 2 interrupted-spike capability evidence and explicit no-repeat decision; retain PCM24 at 921600 without relabeling that run as valid for evaluation.
- [ ] Use the checkpointed WAV writer and verify interruption/recovery checks before the first raw ABA; a repaired header alone does not validate a session.
- [ ] Before ABA, complete separate fixed-geometry fan-off/on controls and inspect all twelve band differences.
- [ ] For the pending failed-calibration retry test, use the proposed phone tone 1 s on / 2 s off; record an actual invalid summary and red/blue alternation before claiming the failure path passed. Do not change thresholds.
- [ ] Start a new output directory; start the recorder before the approved run/reset to retain boot flags.
- [ ] Check boot mode and physical LD3 raw-mode flashing; reject unexpected raw transmission in normal mode.
- [ ] Stabilize the fan for 60 s; release B1; wait through settling and about 30 s calibration.
- [ ] Inspect calibration accepted/rejected/clipped counts; preserve failures and restart in a new folder if invalid.
- [ ] Record 60 s A1 with paired operator start/end markers.
- [ ] Mark the action and 5 s transition; record 60 s B with the actual scene name and paired markers.
- [ ] Mark restoration and settling; record 60 s A2 without recalibrating.
- [ ] End every marker and stop the recorder cleanly.
- [ ] Inspect reset, CRC, frame/sequence, overrun, clipping and session-validity counters; retain every failed attempt.
- [ ] Verify WAV/MCU consistency with `tools/offline.py capture`; record tolerances and quantization-limited comparisons.
- [ ] Replay the JSONL and check operator labels and metadata; do not derive labels from detector states.
- [ ] Preserve raw/session originals, keep analyses separate and record event-based failures and normal exposure.
- [ ] Schedule independent repeats, preferably across times; split whole sessions/devices before windowing.
- [ ] Complete a 30-minute undisturbed run with confirmed fixture/scene before that acceptance claim.
- [ ] Review consent, audio content and dataset licensing before any publication; software MIT does not license audio.
