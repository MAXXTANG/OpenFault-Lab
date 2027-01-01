# Late high-band decay · offline experiment

Two December 31 segments belong to the same P1S job. Each starts with
fresh replay state. Times below are Taiwan host timestamps. LED colors
refer to simulated commands. Studio observations were used for review
only. The window duration is 1024/15957 s.

| Segment | A red | Candidate red | Interpretation |
| --- | ---: | ---: | --- |
| 01, 13:13:42.136–13:13:44.703 | 41 | 41 | Unlabeled sound, retain |
| 02, 16:41:46.009–16:42:31.378 | 708 | 104 | Likely job ending, keep the first alarm |

In 01 the upper bands grew sharply. Across the first eight alert windows,
band 11 (one-based) rose about 24 dB and RMS about 13 dB relative to
the median from 400 to 61 windows before the alert. Studio observations
at 13:10 and 13:19 bracket the sound at 45–47% progress. The operator
record says unknown. No exact layer, source or fault is established.
All predictions were byte-identical between policies.

In 02 Studio showed printing at 16:41:35.718, finishing at 16:41:50.796
and finished at 16:42:25.701. The first frames may precede finishing.
A had zero qualifying split votes at onset, then 12 by window 16.
Its onset-only rule had already locked the alarm. Simply allowing a late
split produced a second alarm at window 94 and still left 630 red windows.

The final trial requires at onset five upper bands down at least 6 dB,
upper mean down at least 8 dB and at least 6 dB more than the lower
mean, RMS drop in [0,10) dB and no band up over 8 dB. Keep red until
12 consecutive original split votes within 24 windows and 16 quiet
windows within 94 more windows. Quiet votes are cumulative. Preserve
the overall timeout, sustained rise and contradiction guards.
Only seq 257563–258166 changed, starting 16:41:52.683. These 604
windows moved to unconfirmed cooldown with zero displayed score.
Normal coverage did not increase. Both versions still initiate one
alarm in each segment. A latched notification would still fire.

## Limits and next check

Sensitivity on 02, one change at a time in a private native replay copy.
Raising the late onset threshold to 8.5 dB kept 104 red windows but
9 dB restored 708. A 7 dB split gap kept 104 and 8 dB restored 708.
Reducing the 94-window deadline to 86 restored 708. The result depends
on small margins. An actual fault with a similar decay could also be
downgraded. Keep A on the next authorized board run. Compare this
candidate offline on an unseen job with independent phase timestamps
before deciding whether to promote it. No new model weights.

[Aggregate replay results](results/late-split.json) exclude private journals.
