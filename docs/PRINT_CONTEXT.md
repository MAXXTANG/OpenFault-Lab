# Comparing sound with printer activity

The host can compare two acoustic patterns within a single recording. This experiment addresses a practical calibration risk. A filament change, a fan change or a different toolpath can alter the signal even when there is no known mechanical fault. There is no printer command path or firmware change in this experiment.

## Reference projects

| Repository | Relevant material | How to use it here |
| --- | --- | --- |
| [LUDO Lab, ASD3DP](https://github.com/LUDO-Lab-Research/ASD3DP) | Four microphone positions on a Voron 0.2-class printer, process context, alignment and event intervals. The authors recommend [splits by session](https://github.com/LUDO-Lab-Research/ASD3DP#evaluation-guidance). | Keep one session ID per acquisition, separate observed events from inferred phases and hold out entire print runs. Its recordings and thresholds do not characterize a P1S at another distance. |
| [Bambu Studio](https://github.com/bambulab/BambuStudio/blob/master/src/slic3r/GUI/DeviceManager.cpp#L3295-L3445) | Parsing of progress, remaining time, print errors, state and layers. The [finished predicate](https://github.com/bambulab/BambuStudio/blob/master/src/slic3r/GUI/DeviceManager.cpp#L2518-L2525) includes both FINISH and FAILED. | Save outcome separately from percent. Confirm the same job, status and actual end. Keep a sparse observation when only the UI is available. |
| [ha-bambulab](https://github.com/greghesp/ha-bambulab) | Community Home Assistant integration for P1S with AMS, status and HMS. | A possible future, separately authorized source of time-stamped state. The experiment requires no Home Assistant, credentials, MQTT or LAN access. |
| [DCASE machine sound baseline](https://github.com/nttcslab/dcase2023_task2_baseline_ae) | Autoencoder reconstruction and selective Mahalanobis scoring for anomalous machine sound. | Later benchmark once separate training and evaluation sessions exist. Keep a small statistical reference for comparison. |
| [ST audio event detection](https://github.com/STMicroelectronics/stm32ai-modelzoo-services/tree/main/audio_event_detection) | Log-mel input, consistent preprocessing, training and quantization. | A preprocessing and deployment reference. Its input tensors differ from our twelve bands. Target support, latency and memory for the C5A3ZG require separate validation. |

These are design references only. No third-party implementation, dataset, model weights or training audio are included.

## Reproduce a feature-only comparison

Use one microphone, placement and gain throughout a session. Both input files must use the same host clock. One row per integer second in the levels CSV describes the interval starting at that second. The observations file contains only directly observed states. Unobserved time is left unlabeled.

| File | Required columns | Meaning |
| --- | --- | --- |
| `seconds.csv` | `unix_sec,usable,band_60_1500,band_1500_7500` | Set usable to 0 for gaps, clipping, digital silence and incomplete seconds. In each band group sum linear powers per window, average over windows, then convert to dBFS. |
| `matched.csv` | `unix_sec,studio` | Label as `printing` or `changing` at the time of observation. Other states, including failures, stay separate. A change indicator takes precedence over the general printing label. |

Choose a calibration cutoff in integer Unix seconds before comparing additional observations. Supply a new output path each run.

```sh
python3 tools/phase_check.py --levels "$SESSION/seconds.csv" \
  --observations "$SESSION/matched.csv" --cutoff "$CUTOFF" \
  --out "$SESSION/replay_01"
python3 tests/test_phase.py
```

At time t, take the median of the **preceding five complete seconds** per band group. A missing or invalid second clears the history. Each profile needs at least two usable markers spaced 60 seconds apart per class before the cutoff. Each band's center is its median and scale is the greater of 2.5 dB or 1.4826 times the median absolute deviation. The distance to a profile is the largest absolute standardized difference across the two bands. A best distance above 3.5 or a margin below 0.75 returns uncertain. All constants are provisional. A broad profile from few samples can attract unrelated sounds.

For a second comparison, repeat the same command and cutoff with `--shared-scale` and a different output directory. This keeps both centers and uses 2.5 dB in every denominator. It prevents a broad profile from winning solely due to its larger spread. Both policies keep the same rejection criteria. If a candidate is selected after reviewing earlier outputs, compare both on **later** observations only and report uncertain and missing rows alongside disagreements.

The generated `profile.json` lists the selected observation times and parameters. Inspect `observations.csv` for agreement, disagreement, uncertainty and missing input. `estimates.csv` contains acoustic estimates after the cutoff. Sound alone cannot distinguish all printer states. The comparison does not control the printer or alter the board's alarm rule.

Intervals overlapping calibration are excluded from scoring. Results within a print are exploratory. Timing uncertainty and the choice of when to inspect the UI can bias comparisons. Evaluate frozen parameters on independent print jobs before reporting performance. Count alarms per hour only with independently verified normal time. Compute fault recall only with labeled faults.

## Point observations and ten-second review intervals

[ASD3DP annotation protocol](https://github.com/LUDO-Lab-Research/ASD3DP/blob/main/docs/ANNOTATION_PROTOCOL.md) and [annotation schema](https://github.com/LUDO-Lab-Research/ASD3DP/blob/main/docs/ANNOTATION_SCHEMA.md) motivate separating time alignment, observation source and condition. OpenFault uses its own feature-only format. No raw clips are required. A point inside an interval describes the UI at that instant only.

`openfault.printer.snapshot` is an offline adapter for already-authorized, redacted **complete** print reports. It selects progress, remaining minutes, layers, errors and stage. See Bambu Studio [state fields](https://github.com/bambulab/BambuStudio/blob/master/src/slic3r/GUI/DeviceManager.cpp#L3418-L3445), ha-bambulab [stage mapping](https://github.com/greghesp/ha-bambulab/blob/main/custom_components/bambu_lab/pybambu/const.py#L114-L126) and [handling of stage variants](https://github.com/greghesp/ha-bambulab/blob/main/custom_components/bambu_lab/pybambu/models.py#L5957-L5976). This helper distinguishes FINISH from FAILED. A percentage of 100 alone never establishes success. Unknown or conflicting stages stay unknown. Partial MQTT messages, authentication, network collection and printer control are outside the adapter.

Add twelve one-second band levels named `b00` through `b11` to the levels file, in ascending frequency order, averaged in power units. Run the following with anonymous, consistent identifiers.

```sh
python3 tools/rank_print_segments.py --levels "$SESSION/seconds.csv" \
  --observations "$SESSION/matched.csv" --cutoff "$CUTOFF" \
  --session trial01 --channel mic01 --out "$SESSION/segments_01"
```

Each row in `segments.csv` covers ten complete, contiguous seconds aligned to a multiple of ten Unix seconds. Intervals are half-open. Missing or invalid bins cannot be bridged. Mixed status, no observation and an isolated UI observation stay distinct. Fit with at least three printing-only point anchors at least 60 seconds apart, ending by the cutoff. No anchor certifies mechanical health. The three distances are experimental rankings for human review.

* Band distance includes overall level as well as spectral changes.
* Shape distance removes the overall level from each interval.
* Typical shape distance uses the within-interval median of each band's levels before normalization. Compare with the power average to spot short impulses. The elevated count is seconds at least 10 dB above that interval's own median. The 10 dB setting is exploratory.

Each distance is the root mean square of per-band deviations from the reference medians, divided by the larger of 2.5 dB and 1.4826 times the reference MAD. This simple diagonal score runs without training a neural network. The [DCASE implementation](https://github.com/nttcslab/dcase2023_task2_baseline_ae/blob/main/networks/dcase2023t2_ae/dcase2023t2_ae.py#L239-L272) uses reconstructed features and learned residual statistics. The two approaches have different inputs and score scales. Never treat a high score as proof of a specific fault. Keep sessions separate for a later blind evaluation.
