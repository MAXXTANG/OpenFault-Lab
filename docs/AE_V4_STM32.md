# ae_v4 A · SRAM candidate

Based on the [offline checkpoint](AE_V4_OFFLINE.md) at 56dedd2.
Same weights and profiles. The temporal observer runs after D and
changes the published phase and decision only. B1 and automatic retries
clear both states. Signal loss bypasses the observer and clears its history.
LED command, USB event and optional BLE mirror use the same result.
Cooldown commands blue with zero score. A persistent band warning can
command red with a low reconstruction score. BLE v1 carries no version tag
for the policy. Require the USB boot pair ae_v4 / A to establish identity.

## Build only

Arm GNU 14.3.1, CubeC5 abeee83e, CMake 4.1.2, Python 3.12.8.
From the project root in the configured development environment run

```sh
v=dataset/p1s-20270101
python3 tools/build_stm32.py --microphone --ram --build build/m15-v4 \
  --audio-model "$v/weights.h" --shadow-report --shadow-fast --band-fit \
  --model-led --ae-v3 "$v/profiles.h" --v4 --proteus-iv
```

Use a separate build directory per variant. Omit --proteus-iv for USB
alone. Substitute --revision-d for --v4 for the control. The existing
--ae-v3 argument selects the profile header. Default firmware stays unchanged.

| Linked image | SRAM code region (65536 B) | SRAM data region (196608 B) |
| --- | ---: | ---: |
| D + BLE | 35448 | 64328 |
| A + BLE | 36104 | 64448 |
| A USB only | 33832 | 63264 |

The linker reports newlib stub warnings for close, seek, read and write.
Static allocation does not measure peak stack usage or timing. The local
A + BLE ELF SHA-256 was
`7ce82e2c872c87fd912349ae2aceb79f75f54a22d033d5fa4a0b40201a5e3376`.
The file-only ram_image() validator in tools/run_stm32_ram.py accepted
all three segment layouts and vectors. Checked embedded boot pairs.
Both the build CLI and CMake rejected v4 with RAM mode disabled.

## Offline checks

```sh
python3 tools/v4_regression.py --out outputs/m15-final
cmp "$v/expected-v4.json" outputs/m15-final/summary.json
python3 tools/p1s_regression.py --out outputs/m14/checked/cd
cmp "$v/expected.json" outputs/m14/checked/cd/summary.json
for t in host san; do
  cmake --build build/v4-$t
  ctest --test-dir build/v4-$t --output-on-failure -j3
done
```

Use fresh output paths and the Debug and sanitizer configurations in
[validation](VALIDATION.md). Both comparisons matched, including the
260 alert windows in the interrupted job and 747 windows redirected
to unconfirmed cooldown in the completed job. The first test pass found
a phase schema comparison bug in the host audit. Fixed it and checked
delayed retry handling for C, D and A. Both suites passed 37/37,
including synthetic boot replay and BLE matching. The 28 local legacy
cases passed again. Older fallback segments still produced 41 and 708
alert windows. No independent fault sensitivity estimate is available.

## Third print acceptance plan

Wait for explicit shared-board return, recovery verification and run
approval. Check identity, stable power and two matching backups against
the trusted Flash baseline before SRAM execution. Stop on a mismatch.
Keep the microphone fixed behind the P1S outside direct airflow.
Collect USB from boot, BLE and separate print milestones through cooldown.
Record actual LEDs and check resets, overruns, latency, gaps, calibration,
running coverage and alert durations. Preserve interruptions separately.
Use a new job as holdout before changing any thresholds. Restore and
verify the original firmware before releasing the board.

After capture run the following checks with private journal paths.

```sh
python3 tools/phase_replay.py --v4 --verify --weights "$v/weights.h" \
  --profiles "$v/profiles.h" --journal "$USB" --out "$NEW_DIR"
python3 tools/audit_ble.py --v4 --from-boot --usb "$USB" --ble "$BLE"
```

No v4 board execution, radio reception or physical LED result is claimed.
