# ae_v4 A · temporal acoustic decisions (offline only)

The native replay uses D's fixed model, startup, learning and independent
holdout. A 124-byte host-side C state tracks changes after D arms. It
uses no job metadata, temperatures, elapsed job time or future samples.
This checkpoint predates the [STM32 SRAM integration](AE_V4_STM32.md).

## Decision contract

- After 156 normal running windows, compare RMS and 12 bands against a
  trailing mean, then an exponential reference with gain 1/256. Freeze
  adaptation during D alarms and sustained band warnings.
- Require both absolute and RMS-relative growth of at least 10 dB in the
  same band in 24 of 32 windows. This can raise an alarm independently
  of reconstruction error. The original score remains the model score.
- At D alarm onset only, require 12 of the last 24 windows with at least
  five of six upper bands down 6 dB, upper mean drop at least 9 dB and
  6 dB greater than lower mean drop. RMS must fall by less than 10 dB
  and no band may rise over 8 dB. A simultaneous collapse does not
  qualify. The candidate shows unconfirmed cooldown, never normal.
- Require at least 16 quiet votes in the first 94 windows. A persistent
  band warning, 32 consecutive contrary frames or 935 unresolved frames
  return the alarm. A first attempt used 16 contrary frames and the
  completed print re-alerted after a brief rebound. This threshold was
  developed on these two jobs. Signal loss and clipping bypass suppression.
- D continues running during cooldown. For schema compatibility, the
  cooldown state is calibrating with score zero. Consult the paired D
  trace for the underlying reconstruction scores. A zero there in the
  v4 display does not establish normal sound.

## Evidence and reproducibility

Run from the repository root using Python 3.12 and a C11 compiler.
Use a new output directory for each run.

```sh
python3 tools/v4_regression.py --out outputs/v4-run
python3 tools/p1s_regression.py --out outputs/cd-control
cmake -S . -B build/v4-host -DCMAKE_BUILD_TYPE=Debug
cmake --build build/v4-host
ctest --test-dir build/v4-host --output-on-failure
```

The runner verifies fixture hashes. Each job or segment starts a fresh
native process. The interrupted USB segment, later continuous segment
and diagnostic listen are never joined. The 62-window listen is excluded.
See [session provenance](../dataset/p1s-20270101/README.md).

| Development case | D | v4 A |
|---|---|---|
| Interrupted, 34,634 windows | Alert 29,586–29,845 | Same 260 windows (16.7 s) |
| Second initial capture, 3,911 windows | No active running | Same, no operating coverage |
| Completed, 58,608 windows | Alert 57,406–58,152 | 747 unconfirmed cooldown windows (47.9 s) |
| Normal running in completed segment | 47,145 windows | 47,145 windows |
| First idle after finishing | 58,153 | 58,153 |

Three separate **synthetic** probes alter only band 11 on copies of
the completed segment, leaving the recorded RMS field fixed. They test
decision logic, not physical acoustics. A four-window burst at 12,000
did not trigger either version. A 78-window rise started an alarm at
12,030 on D and 12,023 on v4. A rise during cooldown at 57,600 restored
the v4 alarm at 57,623. No alert-time inference is made for the fallen
part. Its onset is unknown and the operator stopped the print.

Two older comparison segments exposed limitations. On one, a warning
began seven windows earlier (41 vs 34 alert windows) with no additional
episode. On the other, all 708 alert windows remained. The earlier warning
has no independently established cause. No claim of fault accuracy or
elimination of all finishing false alarms follows from these results.

## Next independent test

Keep the current thresholds frozen. Include an unseen normal print, a
timestamped normal pause and resume, and a controlled external sound.
Record active monitoring, unconfirmed time, alert episodes and recovery
separately. A failure with the same spectral trajectory as finishing
could be hidden during cooldown. Do not use this candidate to control
a printer. Board integration and resource timing still need verification.
