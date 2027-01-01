# Acoustic phase gating on the C5

This experimental policy uses the existing ICS-43434, the C5 and the same 12 → 6 → 12 autoencoder. It requires a trusted local profile export and the corresponding network header. The [B revision replay log](VALIDATION.md#ae_v3-b-revision) distinguishes simulated starts, physical telemetry and injected features. No printer connection is needed by the firmware.

## Experimental revision C

Use the same weights and profiles as B. Pass `--revision-c` explicitly to
`tools/phase_replay.py`, `tools/phase_regression.py` or the ae_v3 SRAM
build below. Omit the flag to retain B. C reports `"revision":"C"` in
the USB boot event. Verification requires the corresponding revision.
BLE packets have no revision tag. Associate the ELF hash or USB boot
event with each wireless session.

- Keep the two short boot retries. If the third attempt ends with an
  unstable baseline, wait another 3,231 complete windows and try **once**
  more. At 15,957 Hz, 3 × 460 + 2 × 32 + 3,231 = 4,675 windows, about
  five minutes from the initial start. B1 begins a new cycle. No new
  automatic retry is available for silence or a model mismatch.
- In locked running mode, six consecutive clean 78-window blocks can
  return to idle even if an alert already exists. Each must vote
  transition, have a median at least 9 dB below the running reference,
  and be within the existing 4 dB idle proximity limits. A different
  vote or an invalid sample breaks this additional streak. Normal B
  paths remain available. The operating fit stays frozen. Keep prior
  alerts in the host journal.
- A quiet pause or unexpected stop may also qualify. Validate both
  against a new print before treating this as reliable recovery.
  Do not use this result to control the machine.

See [replay results](VALIDATION.md#revision-c-offline-candidate).
The following B sections document the default policy.

## Testing the B revision

The [paired results](validation/ae_v3_b_2026-12-30.csv) compare the previous and revised policies with the same network, eleven profiles and input boundaries. The [validation record](VALIDATION.md#ae_v3-b-revision) covers the separate synthetic stress checks and the RAM image hash. Short commit IDs in the experiment log identify local development revisions. The [public code snapshot](https://github.com/MAXXTANG/OpenFault-Lab/commit/1e04ba0c4638a0e2bae319b826d628845bd9da4b) has the same tracked files as the tested local revision `28161da`.

- **Captures.** Each `attachment_NN` starts with empty references. Divide the sum of running windows by the sum of all windows in that group. Keep short captures and failed starts in the denominator. Alert columns count windows, so a long alert can span many rows of telemetry within one case.
- **Simulated starts.** Each `restart_HHMM` starts at a local five-minute boundary (UTC+8). These probes overlap the captures. Analyze them separately. A blank wait means the case never entered operation. Times start at the first feature, exclude microphone warmup and use 1,024 samples at 15,957 Hz per window.
- **Limits.** The CSV contains counts and elapsed times only. Local journals, network weights, installation profiles and firmware images are excluded. The public synthetic tests can run without these inputs. Replaying this exact job requires the original local inputs.

For the next hardware trial, keep the network, profiles and thresholds fixed. Record firmware identity, microphone placement and a new session identifier. Capture idle, preparation, sustained printing, finishing and at least five minutes after completion. Keep every USB reconnection in its own segment. Compare requested LED states with physical observations and check for overruns and resets. Mark printer observations separately so a quiet pause can be distinguished from confirmed completion. Report the delay to running, time spent unconfirmed, alert episodes and recovery before tuning again.

## What the lights mean

| Phase | Indication | Interpretation |
| --- | --- | --- |
| startup | Blue LD3 | Fit the initial acoustic reference for about 30 s. A rejected fit alternates red and blue. |
| idle | Green LD1, red LD2 for sustained deviation if an idle boot fit exists | The sound resembles a known quiet condition. |
| transition, uncertain | Blue LD3 | A preparation sound or insufficient evidence. This time is excluded from monitored operating time. |
| learning, checking | Blue LD3 | Collect and check a separate operating fit. |
| running | Green LD1 or red LD2 | Compare current sound with the frozen operating fit. |
| cooldown | Blue LD3 | Possible end of operation. The detector is checking for a return to idle. |
| signal_loss | Red LD2 | Repeated invalid signal. Check the input before interpreting any anomaly. |

Green cannot certify mechanical health. Blue does not count as a successful decision. A pause or sustained return to a familiar quiet condition can end operating monitoring even when the operator expected more motion. This prototype makes no printer control decisions. It cannot identify the particular machine component making a sound.

## Acoustic evidence

A profile contains a median level and 12 median band energies in centi-dBFS. Each group of 78 consecutive windows covers about five seconds at 15,957 Hz. With at most three invalid windows the firmware computes coordinate-wise medians over usable vectors. Let D be the difference in level from a profile. The distance in dB is

    (6 × |D| + sum over bands of |band difference − D|) / 18

Use the smallest distance per class. Reject a best distance over 4 dB or a lead below 0.5 dB against the next class. The three classes are idle, transition and running. These constants are pilot choices. They require review under different fixtures and jobs. The profiles characterize a particular installation. Printer UI timestamps help label development data only.

### Acquiring the operating reference

1. Keep the [ae_v2 startup fit and retry rules](C5_AUDIO_PLAN.md#ae_v2-calibration). The last three complete idle blocks qualify an idle reference. A quality-checked boot fit can go directly to verification if at least three of its five complete blocks voted running and none voted idle or transition. Unknown blocks earn no votes.
2. Otherwise wait for three consecutive running blocks. A separate operating fit takes 24 settling, 420 centering and 16 guard windows. Require a valid signal, the reference self-check, at most 3 dB of retained level scatter and at least three of five additional running votes. Two consecutive idle votes or two consecutive transition votes cancel a candidate.
3. Discard the partial block. Check 78 **fresh** windows for a running vote, zero invalid scores and at most seven scores at or above 3.0. Only an unknown vote permits one more fresh block. The cumulative high-score budget stays at seven. This makes the first possible operating decision about 35 seconds after power-up including microphone warmup. In a changing environment it may take minutes.
4. After the third failed operating candidate, and after each further failure, wait at least six blocks (about 30 s) and require four consecutive fresh running votes. These votes can occur during the wait. Confirmed idle resets the attempt count. The separate initial boot failure limit is unchanged. Only an uncommitted reference can retry. B1 deliberately clears all state. Normal operation requires no button.

### Monitoring and return to idle

The running vote requires 24 of the latest 32 scores at or above 3.0 for alert and 24 at or below 1.5 for recovery. Three consecutive clipped or low-signal windows trigger a separate input warning. Eight usable windows clear it. The operational band centers and last qualified running level remain frozen across a stop and restart.

At a **new** alert vote with a valid high score, a sustained fall can start a bounded blue confirmation period. An existing alarm cannot enter this period. All thresholds below are development choices for B. No printer state or clock time enters the detector.

- At least 20 of 32 windows must fall by 3 dB in RMS and by 4 dB in at least seven bands including two of the upper four. No band may rise by 8 dB in a falling window.
- In the next 16 windows require at least ten falling windows with three upper bands down by 8 dB. If at least eight of the previous 16 already met this deeper condition, these ten must also match idle as the winning class and be near idle. Seven misses fail immediately. This screens a single sudden gain change.
- A valid window is near idle if its level is within 4 dB of an idle profile and its distance is at most 5 dB. Require 24 of 32 near-idle windows within 156 windows (about 10 s). Require that quorum for 78 consecutive evaluations to confirm idle. The whole confirmation is limited to 702 windows (about 45 s).
- Continue scoring the operating fit throughout. A recovery vote returns to running. Signal loss, a rise of at least 8 dB in any band in eight of 16 windows, fewer than eight falling windows in 32, a failed check or a timeout restores red. Blue confirmation is excluded from running coverage. A real slowdown that resembles a stop can delay an alert or be classified as idle.

Outside this confirmation period, three consecutive idle blocks also end operating monitoring. After a confirmed stop with a locked fit, an ambiguous or transition block within 4 dB in both level and distance of an idle profile may maintain idle. A running vote takes precedence. Three consecutive running blocks restore the frozen fit. With an idle boot fit, two idle blocks each containing at least 58 high boot scores warn of an idle change. Without that fit, green idle only represents a profile match. Unrecognized periods stay blue while unarmed. After about two minutes of pending transition evidence the label changes to uncertain.

A repeatable abnormal sound present during initial learning could still be absorbed. Keep independently reviewed healthy references and test on complete independent jobs before relying on any detection rate. Report time unconfirmed, time monitored, alert episodes, duration and gaps separately. Rate calculations require verified exposure. Do not count every red window as a separate incident.

## Reproducible local build

Start with the [model and training medians](C5_AUDIO_PLAN.md#automatic-startup-and-model-leds). Use only locally generated, trusted C headers. Keep the manifest and derived exports outside version control. This example shows the interval layout, with paths relative to the manifest. Use actual contiguous sequence numbers and verified stage labels. Provide at least one interval in each class, each at least 78 windows. Multiple profiles per class are permitted, with 16 profiles total at most.

```json
[
  {"label":"idle",       "journal":"quiet/events.jsonl", "first":100, "last":599},
  {"label":"transition", "journal":"prep/events.jsonl",  "first":200, "last":509},
  {"label":"running",    "journal":"print/events.jsonl", "first":300, "last":799}
]
```

```sh
.venv/bin/python tools/phase_profiles.py --manifest "$TRAIN/intervals.json" --out "$NEW_EXPORT"
.venv/bin/python tools/phase_replay.py --journal "$SESSION/events.jsonl" \
  --weights "$BAND_DIR/weights.h" --profiles "$NEW_EXPORT/profiles.h" --out "$NEW_REPLAY"
.venv/bin/python tools/build_stm32.py --microphone --ram --build build/phase-ram \
  --audio-model "$BAND_DIR/weights.h" --shadow-report --shadow-fast --band-fit --model-led \
  --ae-v3 "$NEW_EXPORT/profiles.h"
```

The replay command compiles the same C detector locally. Each invocation starts at the first available feature with empty references. An interrupted capture cannot recreate the history in a gap. Use one invocation per contiguous section. Use the optional `--verify` flag only on a complete ae_v3 capture from boot with the exact profiles and weights. It compares phase, scores, calibration timing and decisions. Separately run the [shadow audit](TELEMETRY.md#model-driven-decisions) for timing, boot-fit reconstruction and transport integrity. A native replay success does not measure target execution time. The build command does not program a board.

### Interpreting a replay

Check `summary.json` → `comparison` before interpreting alert counts. The denominator of `running_fraction` is all feature windows in that section. If `first_running_seq` is null the section provides no operating comparison. A short section can end before calibration finishes. Longer ones may also remain unconfirmed.

The base decision is the ae_v2 branch evaluated from the same simulated start as ae_v3. Its full-section state counts and alert entries appear in `base_states` and `base_entries`. Only windows with ae_v3 in `running` contribute to `both_normal`, `both_alert`, `only_base_alert` and `only_v3_alert`. These four counts sum to `running_windows`. Compare them with the phase counts to spot lost coverage. Keep observed device states separate, especially after a USB interruption or a change in boot conditions.

### Fast regression before a board trial

Freeze the input files, event ranges and reference counts once. Run the same private manifest for each candidate. Compile the detector once per invocation. Each case starts from an empty reference. A named event inherits the preceding context in its case. Store the reviewed inputs and expected counts outside version control.

```sh
.venv/bin/python tools/phase_regression.py --manifest "$SUITE/suite.json" \
  --weights "$BAND_DIR/weights.h" --profiles "$NEW_EXPORT/profiles.h" --out "$NEW_RESULT"
```

Example layout with illustrative counts. Replace the placeholder with the input file's SHA-256. Use unique case names, relative journal paths and inclusive sequence numbers.

```json
{
  "cases": [{
    "name": "job_01", "group": "attachments", "journal": "trial/events.jsonl",
    "sha256": "replace_with_64_hex_digits",
    "events": [
      {"name": "known_background", "first": 2800, "last": 2859, "expect_normal": true},
      {"name": "unidentified", "first": 3050, "last": 3150},
      {"name": "known_stop", "first": 3900, "last": 4499, "expect_cooldown": true}
    ]
  }],
  "limits": {"attachments": {"windows": 4500, "min_running": 3200, "min_armed_cases": 1}}
}
```

The optional `min_armed_cases` counts cases with at least one running window. Combine it with the total running floor. For a reviewed stop, `expect_cooldown` requires exactly running → cooldown → idle, in order, without an alert anywhere in the interval. Include operating time before the stop and a confirmed idle tail. An always-green detector or one that never arms fails this check.

Keep overlapping restart probes in a separate group. Never sum their exposure with the parent captures. A missing event, changed input, changed denominator or recording gap invalidates the run. A drop below the reference count, an alert or any unmonitored window during an `expect_normal` event returns a failure after writing the summary. Unlabeled and uncertain events remain descriptive. Inspect per-case coverage and alarm counts even after a pass. These checks cannot establish detection rates or prove timing on the C5.
