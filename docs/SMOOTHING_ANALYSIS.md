# One-second dB smoothing — offline research, December 2, 2026

**Analysis only; firmware, parameters and deployed image are unchanged.** The original startup baseline reports std **2.58 dB**, giving an entry offset of **±15.48 dB** under `6 * max(std, 0.5 dB)`. This is an engineering decision boundary around the learned mean, not a confidence interval, calibrated SPL limit or measured detection accuracy.

## Reproducible method

`tools/analyze_smoothing.py` accepts current and future recorded microphone-v2 JSONL, including the explicitly labelled private operator journal. It computes a **causal, exactly 1.000-second, time-weighted arithmetic mean of dBFS**. Each consecutive 1024-sample window contributes `1024/sample_rate_hz` seconds (about 64.17 ms at declared 15957 Hz); the oldest window has a fractional weight when necessary. It uses no future data or host-arrival interpolation. This is averaging dB values, not averaging linear power and converting back to dB.

Reset, B1 recalibration, sequence gaps, clock changes and clipped/overrun windows reset smoothing history. Settling windows prime the filter; only collection windows with `cal_seen>0` enter calibration statistics. The last settling frame already has `settling=false` but `cal_seen=0`, so counting only the Boolean would incorrectly give 469 samples. All complete replays below contain exactly **468 collection windows**.

For calibration, the original median/MAD rule is replayed separately on raw and smoothed values: `max(3 * 1.4826 * MAD, 1.5 dB)`, then sample standard deviation and the unchanged 0.5 dB floor/6-sigma entry offset. Smoothed filtering can retain different windows and change the learned mean; this comparison is not a fixed-acceptance-mask experiment. Centi-dB telemetry reconstructs, rather than recovers, the original MCU floats. Source hashes and retained counts are in the JSON report.

## Initial replay results

| Recorded calibration | MCU reported std, dB | Current entry offset, dB | Replayed smoothed std, dB | Hypothetical smoothed entry offset, dB |
| --- | ---: | ---: | ---: | ---: |
| Stage B initial boot | 2.58 | ±15.48 | 2.031 | ±12.18 |
| Controlled HotPlug/SWrst boot | 1.60 | ±9.60 | 0.646 | ±3.88 |
| Quiet B1, blue then green observed | 2.06 | ±12.36 | 0.667 | ±4.00 |
| Continuous desk tapping during calibration | 4.66 | ±27.96 | 0.712 | ±4.27 |
| Two-second quiet / one-second tapping pattern | 2.33 | ±13.98 | 1.907 | ±11.44 |

The first calibration's raw replay std is 2.58164 dB, consistent with the reported 2.58 dB after rounding. Its smoothed fit retains 463 rather than the original 436 windows. The continuous-tapping attempt retained 464/468 raw windows and never failed calibration; the quieter/tapping pattern retained 435/468 and also passed. A small smoothed std does not establish that a contaminated scene is a valid normal baseline. The remaining low-frequency variation is session dependent, so do not assume an independent-noise `1/sqrt(N)` improvement.

The quiet B1 row is a measured feature replay with maintainer-observed LEDs, not a fan-labelled dataset. Overlapping smoothed values are correlated, and these short calibration sequences do not provide independent-sample confidence bounds. Smoothing changes response time and may change nuisance alerts; event-labelled trials are required before adopting it. These inputs are development/research data and must not later be presented as independent test data for parameters fitted from them.

Initial reproducible evidence:

- `outputs/v2_stage_b_20261202_01/boot-aligned-02/boot-capture/events.jsonl`.
- `outputs/physical_acceptance_20261202_01/smoothing-input-initial.jsonl`, an immutable complete-line copy while the source recorder continued; snapshot hash/provenance is in `smoothing-snapshot.json`.
- `outputs/physical_acceptance_20261202_01/smoothing-initial-02.json` is the corrected result. The earlier development result with 469 collection rows remains preserved and explicitly reports incomplete collection; do not use it.

Example for another frozen recording:

```sh
.venv/bin/python tools/analyze_smoothing.py --input SESSION/events.jsonl \
  --out outputs/NEW-smoothing.json
```

For the operator journal's stability interval, add `--phase stability_30min`. Post-calibration spread includes all predicted states, avoiding selection of only rows the detector already called normal. It is a descriptive offline spread, not a proposed automatically learned threshold. Do not edit a live input; preserve a complete-line snapshot or wait for capture closure.

## Completed thirty-minute descriptive replay

The closed stability phase contains **28,052 raw dB values over 1800.068251 host seconds**. After one-second warmup, **28,037** causal smoothed values remain. All predicted states are retained, including two unlabelled warning episodes (36 windows). No scene labels are inferred from those states.

| Descriptive quantity | Raw | One-second dB mean |
| --- | ---: | ---: |
| Mean dBFS | -75.9484 | -75.9487 |
| Sample std, dB | 2.8086 | 1.9751 |
| Corresponding research-only 6-sigma offset, dB | ±16.8518 | ±11.8508 |

These statistics describe the entire unlabelled interval; they do not replace its installed calibration (std **2.33 dB**, offset **±13.98 dB**, from the earlier tapping-pattern attempt). Fixture/fan state was not confirmed after the maintainer left, so this is not a labelled fan-normal dataset or a threshold recommendation. Evidence: `outputs/physical_acceptance_20261202_01/smoothing-final-stability.json`, input SHA-256 **`8a811792e5963054f39020018c1f2169d2b89de42817d795f48d7efc2902e683`**. The observer saved one extra complete frame while closing after the watchdog's 28,051-frame/1800.004252-second threshold; this analysis includes the full closed phase without dropping that frame.

## M3 — frozen calibration bands checked against the thirty-minute interval

The complete cross-check is in `outputs/claude_mustfix_20261202_01/smoothing-crosscheck.json`, with its recorded command in `analysis-command.json`. It compares the closed `stream-03/events.jsonl` phase `stability_30min` with all five calibration fits above. Each band's center and width are frozen from that calibration's separately refitted one-second-smoothed values: `mean +/- 6 * max(sample std, 0.5 dB)`. The stability interval is not used to recenter or refit those bands.

After warmup, all **28,037 eligible smoothed output windows** contribute **1799.203359 s** using `1024/sample_rate_hz` per output window, distinct from **1800.068251 s** of host span. Outside time is the sum of output-window durations for which `abs(smoothed value - frozen mean) > entry offset`, divided by that eligible duration. All predicted states are retained; there are zero sequence-gap boundaries. Band comparisons use the full-precision JSON values, not the rounded table values.

| Recorded calibration | MCU reported mean, dBFS | Smoothed fit mean, dBFS | Hypothetical entry offset, dB | Frozen band, dBFS | Outside time, s | Outside time, % |
| --- | ---: | ---: | ---: | --- | ---: | ---: |
| Stage B initial boot | -70.67 | -70.0810 | ±12.18 | -82.2646 to -57.8974 | 0.642 | 0.0357 |
| Controlled HotPlug/SWrst boot | -70.40 | -70.4662 | ±3.88 | -74.3433 to -66.5890 | 1423.538 | 79.1 |
| Quiet B1 | -74.04 | -74.0056 | ±4.00 | -78.0076 to -70.0037 | 271.193 | 15.1 |
| Continuous desk tapping during calibration | -70.29 | -70.0661 | ±4.27 | -74.3385 to -65.7938 | 1424.115 | 79.2 |
| Two-second quiet / one-second tapping pattern | -73.79 | -72.3605 | ±11.44 | -83.8053 to -60.9158 | 1.155 | 0.0642 |

The **30 full host-minute bins** have smoothed means from **-78.3070 to -73.2658 dBFS**, a **5.0412 dB** span (approximately **-78.31 to -73.27 dBFS**). The final partial minute is excluded. The five **MCU-reported calibration means** range from **-74.04 to -70.29 dBFS**, a **3.75 dB** span; these are the reported centi-dB means, distinct from the refitted smoothed means in the table. The stability interval's overall mean is **-75.9484 dBFS raw / -75.9487 dBFS smoothed**, lower than every reported calibration mean and every refitted smoothed calibration mean.

**The limiting evidence is long-duration drift and differences between calibration sessions, not single-window noise. A 30-second calibration plus one-second smoothing does not support approximately 4 dB sensitivity in these records.** The smaller calibration-window standard deviations alone do not establish that sensitivity: the three approximately 4 dB bands are exceeded for **79.1%, 15.1% and 79.2%** of eligible output-window time.

**Fan and fixture state were unconfirmed throughout this unattended thirty-minute interval.** The observed level shift cannot be attributed to sensor drift, fan changes or another environmental cause from these records. These percentages are pointwise time occupancy outside hypothetical bands; they do not replay entry/recovery persistence and are not labelled false-positive rates, diagnosed faults or measured detection accuracy. The deployed baseline and firmware remain unchanged.
