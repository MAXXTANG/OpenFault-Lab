# Controlled acoustic experiment protocol

**December 16** — Use the [P1S feature-only protocol](P1S_QUICKSTART.md) for the current two-board pilot. The December 2 fan experiment below is a separate bench plan.

OpenFault Lab — An Open-Source Acoustic Anomaly Detection Testbed on STM32C5.
Protocol v1, December 2, 2026. This is an experiment plan, not evidence of completed recordings. The maintainer operates the fixture; Codex provides firmware, recording tools and checks. No new physical session is marked complete until its files and operator actions are verified.

## Fixture and permitted variations

Use only the maintainer's own guarded low-voltage fan, powered by its rated independent supply. Verify its model and voltage range from the label before selecting voltage steps. Never power the fan from a GPIO or the microphone supply. Keep the guard fitted, the fan secured, fingers and loose objects clear, and all mains wiring enclosed in approved equipment. Stop for abnormal heating, smell, instability or loose parts.

Fix the ICS-43434 and fan on marked fixtures. Start at a measured 20 cm microphone distance, then record the actual distance and direction, mounting material, inlet clearance and a fixture sketch/photo reference without identifying surroundings. Keep the microphone outside direct airflow and leave its acoustic port unobstructed. Mark the fan, microphone and card positions so A can be restored without guessing. Record room/background conditions and supply setting for every session. Obtain separate approval before every firmware write, SRAM load, reset procedure or protection change; USB connection alone is not approval.

| Group | Controlled scene | Required controls |
| --- | --- | --- |
| Machine operating point | Two or three voltage/speed settings, within the fan's rated range | Record actual voltage and settling time; no stall, undervoltage assumption or fault label |
| Machine operating point | Partial inlet obstruction using a secured card at a fixed measured distance | Card remains outside the guard; record fraction/distance; never fully block ventilation |
| Machine mounting | Rigid base versus secured soft pad | Prefer a pad to loosening screws. A screw may change only if retained and unable to release a part; stop if safe retention is uncertain |
| Environmental interference | Direct airflow at microphone | Keep fan operating point fixed; record the microphone/airflow movement; restore the original geometry |
| Environmental interference | Speaker playback of licensed public speech at fixed volume/location | Record source URL, license/version, permission evidence, playback gain and speaker position; private by default |
| Environmental interference | Microphone position change | Measure original and changed distance/direction; fan unchanged |
| Environmental interference | Gentle table tap | Mark tap position, use a consistent light action, avoid impact on hardware |
| Controls | Fan off background; undisturbed fan on | Separate independent sessions; same fixture and environment |

These are acoustic anomalies and controlled operating changes, not diagnosed mechanical faults. Environmental interference must be evaluated as its own group, including failures to distinguish it from fan changes. Do not inject destructive faults.

## Required session metadata and files

Copy [session.example.json](../dataset/session.example.json) to a new ignored session-preparation directory and replace every placeholder. It records fan model, measured supply voltage, microphone distance/direction, fixture, full firmware commit, ELF SHA-256, telemetry schema, raw mode, environment and anonymous operator notes. Do not place names, contact details, addresses or credentials in metadata. Preserve the ELF/source snapshot used to obtain the hash; a dirty build needs a source-file hash snapshot and must be described as such. The ELF supplied to the recording CLI must match its declared digest.

Each experimental raw session contains `audio.wav`, `events.jsonl` and `session.json`. WAV samples are unamplified PCM24 (candidate) or PCM16 (fallback), mono, at the declared integer 15957 Hz clock approximation. The physical clock remains unmeasured. JSONL includes MCU features/control events and host operator markers with UTC and monotonic elapsed timestamps. `session.json` records counters, provenance, validity, mode and any failure. Do not silently merge resets, gaps or separate recordings into one WAV.

Normal monitoring uses a separate default-off raw build configuration and saves only features/control events and markers. See [RAW_CAPTURE.md](RAW_CAPTURE.md) for the experimental framing and transport gate.

## Ordering and repetitions

Before the first ABA, complete and inspect **separate fan-off and fan-on controls** at fixed microphone/fan geometry. Record their actual scene metadata, compare all twelve band levels, and assess separation before proceeding to an ABA trial. These controls precede ABA, rather than being inferred from its predictions or postponed until after it.

For the still-pending calibration-failure/retry acceptance, the proposed stimulus is a **maintainer-operated phone-generated pure tone: 1 s on, 2 s off**, after B1 release and the approximately 2 s settling period, repeated through the 30 s collection. Record tone frequency, volume setting, placement and actual timing; keep the fixture fixed and do not change thresholds. Tone-present time is about 33%, but this does **not guarantee** 33% rejected windows: confirm the actual invalid summary, red/blue alternation, continued features, then silence the phone and verify B1 retry. Preserve a valid/green attempt as a failed attempt to trigger rejection. This stimulus has not yet been executed.

Use **60 s normal A1 → 60 s controlled variation B → 60 s normal A2** after calibration. Sixty seconds is an initial design choice: roughly 935 windows per segment at the configured clock, enough to inspect sustained behavior while keeping the first trial manageable. It is not a statistical power calculation. Reserve the first **5 s** after each physical action as an operator-marked transition; report it separately and exclude it from steady-state amplitude/band summaries. Include action time and transition delay when reporting end-to-end detection.

Before A1, power and stabilize the fan for 60 s, release B1, wait for the **2.05 s settling + 30.03 s collection**, and inspect the calibration summary. Do not relearn between A1, B and A2. More than 25% rejected calibration windows or a mean below the no-signal guard invalidates the baseline. Preserve the attempt; firmware/host stay alive, and B1 can retry after conditions are corrected. Start a new experiment folder for the accepted trial, keeping the failed/retry journal. A clean calibration is not proof of acoustic validity.

Randomize scene order for each batch using an explicitly recorded random seed. For example, use `random.Random(20261202).shuffle(scene_ids)` in a planning script, preserve the resulting order, then perform at least **three independent sessions per scene**, preferably at different times. Each session has a new recording, calibration and metadata; multiple intervals from one session do not count as independent repeats. Freeze parameters before held-out evaluation. Keep full sessions/devices together when splitting data.

## Operator sequence

1. Complete [EXPERIMENT_CHECKLIST.md](EXPERIMENT_CHECKLIST.md). Verify the exact build and raw indicator. The first high-baud spike uses deterministic synthetic data, not room audio.
2. Start the logger before the approved firmware run/reset so the boot header is captured. Confirm the declared schema, raw bit depth, baud and reset flags. In raw mode, LD3 must flash at 2 Hz; physical observation remains an acceptance gate.
3. Allow the stabilization and calibration above. Record any rejected windows, clipping, overrun, reset or sequence gap. Keep all failures.
4. In the live view, select `normal_a1`, start (S), wait 60 s and end (E). Start an explicit transition marker before changing the fixture, end it after the action/5 s settling, then record `change_<scene>` for 60 s. Mark restoration/settling separately, then `normal_a2` for 60 s. Scene names are anonymous slugs.
5. End every marker, stop cleanly, and inspect `session.json`. Confirm closed labels, complete transport and a reproducible fixture record. A keyboard event's host time includes operator reaction and transport buffering; it is not exact acoustic onset. Report this uncertainty rather than inventing synchronization.
6. Run `tools/offline.py capture` to compare the original windows and MCU features, then replay the JSONL. Inspect event boundaries and failures before including a session in evaluation. Keep original files immutable and write analyses to new folders.

## Controls and acceptance

- **Transport evidence:** the December 2 physical synthetic spike establishes transport capability but has incomplete closure and `valid_for_evaluation=false`; the maintainer instructed no repeat and retained PCM24 at 921600. See [the corrected synthetic 65 ms rule](RAW_CAPTURE.md#corrected-spike-acceptance--december-2-2026) and [VALIDATION.md](VALIDATION.md). A completed gate would require ≥600 s exposure and zero integrity/continuity errors. Next validate real microphone raw load at its I2S cadence (approximately 64.17 ms), `overrun=0`, strict framing/CRC/sequence integrity and WAV/MCU consistency. A simulated binary stream or PTY is not ST-LINK evidence.
- **Acoustic validity controls:** capture separate fan-off and fan-on scenes with fixed geometry. Report median per-band dB differences using `tools/offline.py bands`; include counts and rejected windows. If fan signal is too close to background, report it. Assess higher sample rate/high-performance mode before changing it; no automatic change is authorized.
- **Thirty-minute stability:** fixed normal fan fixture, no disturbance, no unexplained resets, no feature gaps and no overruns. Keep the boot/header and calibration. Report clipping and alerts. Zero alerts only describes that 30-minute exposure; it is not a general per-hour false-alert-rate claim.
- **December 15 minimum:** this protocol and checklist, plus one complete independent ABA trial with raw WAV, features, operator labels and metadata, verified by replay and the offline consistency report. Other scenes remain scheduled according to maintainer availability. Software demos do not satisfy this physical trial.

## Evaluation

Use operator scene start/end markers as ground truth. Firmware `state` and `score` are predictions and must never generate labels. Export window labels only after preserving the original host-time intervals and declaring their alignment uncertainty. Count predicted anomaly episodes and matched/missed operator events; match each event once, keep transition handling fixed, and report false episodes during explicit normal exposure. Window confusion counts may be supplementary, never a replacement for event counts.

Split by independent recording session or device before windowing. Do not fit thresholds or the 0.5 dB floor on test sessions. Report missed equal-energy changes, nuisance triggers, invalid calibration and corrupted transport. The scalar dB score does not inherently distinguish environmental changes; the bands support analysis only.

For reproducible event review, create an explicit scene-to-category JSON using [scene_labels.example.json](../dataset/scene_labels.example.json), then run:

```sh
.venv/bin/python tools/offline.py session --session outputs/aba_01 \
  --labels outputs/prep/scene_labels.json --out outputs/aba_01_event_review.json
```

Categories are `normal`, `machine_change`, `environment` and `exclude`. Every recorded scene must have an explicit category; names and anomaly states do not create labels. A predicted episode is matched once only when its **onset** occurs inside a machine/environment event. An episode already active before B is not counted as detecting B. Normal alert onsets and exposure are reported separately, without a per-hour extrapolation. Missing/empty/unclosed labels, calibration overlap, host-time reversals, gaps and resets cause review failure. Delay uses host arrival time and includes buffering/operator uncertainty; this is not sample-exact alignment.

## Physical-session progress

| Session group | Minimum | Initial slot | Status / dependency |
| --- | --- | --- | --- |
| Deterministic VCP spike | 1 × nominal 605 s | Dec 2 | Capability established; interrupted, invalid for evaluation; no repeat per maintainer |
| Fan-off / fan-on controls | 1 each | Before ABA | Pending scoped recording approval, confirmed fixture and maintainer operation; compare band separation first |
| Fixed normal stability | 30 min | Dec 2 | Thirty-minute continuity criteria passed; fan/fixture scene unconfirmed, not a labelled normal-accuracy trial |
| First ABA trial, one safe scene | 1 full raw ABA | By Dec 15 | Pending normal-v2 acceptance, specific raw-image/run approval and maintainer operation |
| Voltage/speed scenes | ≥3 independent each | Maintainer availability | Pending confirmed fan ratings |
| Inlet and mounting scenes | ≥3 independent each | Maintainer availability | Pending safe fixture review |
| Four environmental groups | ≥3 independent each | Maintainer availability | Speech requires license/permission evidence |

Update actual results in [VALIDATION.md](VALIDATION.md) and this table only from recorded evidence. Ethernet is a week 3–4 spike; vibration, TinyML and DMA remain deferred. CubeMX2 regeneration remains due in early January. The [official submission deadline](https://www.elektormagazine.com/stm32cube-terms-conditions) is February 14, 2027 at 24:00 CET.
