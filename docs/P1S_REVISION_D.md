# ae_v3 D · development replay, January 1, 2027

D is an opt-in SRAM candidate. Both prints used C on the board. The two
jobs informed the policy and are regression fixtures, not independent
evidence of fault sensitivity. No new weights were trained.

## Decision changes

- Keep boot and first-fit behavior. On operating retries only, allow up to
  3.5 dB level standard deviation when all five learning blocks vote for
  running. Keep the model mismatch and independent holdout tests. The
  original C path and the default firmware remain selectable.
- Preserve the original alarm entry rules. Add a route back to idle using
  three consecutive valid 78-window blocks (about 15 seconds). Compare
  their 12 band medians with a recent non-alarming running block. Require
  a non-running vote, proximity to an idle profile and a 9 dB level drop.
  At least nine bands must fall by 4 dB, including two upper bands falling
  by 8 dB. Reject a rise of 8 dB or a spread of drops below 6 dB. This
  route rejects flat attenuation. The older C routes still apply.
- Studio, temperatures and camera observations never enter inference.
  A pause that sounds like idle can still clear an alarm. D cannot tell
  cancellation, end of job and a fallen part apart reliably.

## Same-input replay

| Job and metric | C replay | D replay |
|---|---:|---:|
| Interrupted job, first running sequence | never | 16,352 |
| Interrupted job, running windows | 0 | 13,485 |
| Interrupted job, alert windows | 0 (no coverage) | 260 (16.7 s) |
| Completed job, first running sequence after reconnection | 10,261 | 10,261 |
| Completed job, normal running windows | 47,145 | 47,145 |
| Completed job, alert interval inclusive | 57,406–58,932 | 57,406–58,152 |
| Completed job, alert duration | 98.0 s | 47.9 s |
| Completed job, estimated idle after first observed completion | 54.2 s | 4.2 s |

The completed job still triggers one alert. Its duration falls by 51.1%.
Both replays start fresh at 4,499. The physical C run had already calibrated
and produced 1,552 alert windows. Do not compare that count directly to D.
The first job alerted around cancellation and later left idle for an
unconfirmed state. The time of the fall is unknown.

## Reproduce locally

Python 3.12.8 and a native C11 compiler were used. Use a fresh output
directory. The runner checks the [feature archives](../dataset/p1s-20270101/README.md)
against SHA-256, verifies C against both captured boot streams, resets
before the resumed stream and compares the six summaries with
[expected.json](../dataset/p1s-20270101/expected.json). The short diagnostic
listen and BLE packets are retained separately and excluded from fitting.

```sh
python3 tools/p1s_regression.py --out outputs/p1s-d-check
```

After provisioning the local STM32 dependencies, build only with

```sh
v=dataset/p1s-20270101
python3 tools/build_stm32.py --microphone --ram --build build/m13-d \
  --audio-model "$v/weights.h" --shadow-report --shadow-fast --band-fit \
  --model-led --ae-v3 "$v/profiles.h" --revision-d --proteus-iv
```

Use USB boot revision D for future hardware verification. BLE alone
does not identify the revision. Next validation needs an unseen job,
a timed ordinary pause and independent evidence of any failure. Measure
alarm onset and duration separately from return to idle. Do not use
this detector to stop a printer automatically.
