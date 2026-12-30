# Scope change article draft

Draft, December 2, 2026. Update only from measured evidence before publication.

> Scope change from the original proposal. The proposal planned synchronized acoustic and vibration sensing. During bench validation, the original energy-only score turned out to tolerate changes of roughly +23 dB before alerting. I therefore spent the remaining time making the acoustic measurement itself trustworthy: log-domain scoring, a cleaner baseline, quality flags, labelled controlled experiments, and a live view. Vibration sensing is left as documented future work rather than shipped half-validated.

This is proposed final-article language, **not a present completion claim**. At this preparation stage, native tests and cross builds are distinct from deployed hardware validation; labeled raw experiments remain pending. The +23.35 dB value is an approximate offline reconstruction from truncated v1 RMS. For the complete original recording, the last 160 windows' median is about +16.12 dB above that reconstructed baseline, so LD1 recovery cannot imply acoustic return to baseline. See [VALIDATION.md](VALIDATION.md) for the calculation and discrepancies with the initial summary.
