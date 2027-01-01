# P1S development sessions · 2027-01-01

[Hardware evidence and limitations](../../docs/VALIDATION.md). Two independent jobs,
one microphone. Data for development and regression only. No training split or
ground-truth fault onset. The time of the reported fall is unknown.

| File stem | Complete feature windows | Context |
|---|---:|---|
| 1-boot | 34634 | Interrupted job. The part reportedly fell. End of printing is confounded with cancellation. |
| 2-boot | 3911 | Second job, initial acquisition lost during preparation |
| 2-probe | 62 | Short diagnostic listen only |
| 2-resumed | 58608 | Second job, new continuous segment through completion and cooling |

Each .jsonl.gz contains one decoded event per line. USB records retain board
sequence, uptime, 12 bands and RMS in centi-dBFS and decision fields. Some
files include boot and health events. BLE packets use seq16 and quantized
features. Pair by sequence within the corresponding subscription. Never
concatenate across a disconnect. No waveform, probe ID or printer filename.
The headers freeze the pre-existing reference and profiles for native replay.

Studio observations are intermittent. Times are UTC. The first temperature
file uses minutes and seconds within 02 UTC. For approximate alignment add
uptime_ms to 02:19:00.943 for job 1 and 02:58:52.472 for job 2. These are
estimates from host arrival times. Job 1 fan, AMS and purge were reported
around 02:25, 02:26:50 and 02:27:49. The bed was raised by 02:28:13.
Job 2 showed filament change at 04:00:22.267 and completion at 04:01:00.585.
No verified video timestamps. Studio data is excluded from inference.

From this directory run `shasum -a 256 -c SHA256SUMS`.

### ae_v4 A offline checkpoint

Run `python3 tools/v4_regression.py --out outputs/m15-backup` from the repository
root with a fresh output path. Compare its summary.json with expected-v4.json
(byte-identical on the repeat run at e0c27bd, Python 3.12.8).
See [validation and limits](../../docs/AE_V4_OFFLINE.md). These are development
replays and synthetic controls, without any board measurements for v4.
