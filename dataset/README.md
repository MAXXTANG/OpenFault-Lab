# Dataset

For the [current P1S pilot](../docs/P1S_QUICKSTART.md), use [session.p1s.example.json](session.p1s.example.json). Save feature events and independent scene labels only. Each job gets a separate anonymous session ID. Keep complete jobs together when splitting data.

## Controlled raw experiments — December 2026

Scope is acoustic only. Raw audio is permitted only in the separate experimental firmware (`OF_RAW_CAPTURE=ON`, default OFF), with explicit operator consent, a visible mode indication and local recording tools. Normal monitoring has no raw-output path. Only the maintainer's own guarded, rated low-voltage fan may be recorded in these trials. No one may speak in the room during a raw session.

Speech interference must use a speaker playing a public clip whose license and permissions have been checked and recorded (source URL, author, license/version, permission evidence and playback settings). Public availability alone is not a license. These sessions are private by default, even when reuse is licensed. Exclude accidental speech, identifying background audio and unauthorized content from any proposed public dataset. Keep originals private pending content/permission review; never silently remove windows from a failed original.

Use [session.example.json](session.example.json) for session metadata and [the experiment protocol](../docs/EXPERIMENT_PROTOCOL.md) and [checklist](../docs/EXPERIMENT_CHECKLIST.md) for collection. WAV, feature events, operator start/end markers and metadata must remain together. Raw/processed recordings and all unreviewed outputs are ignored by Git. CRC/gap/reset/overrun failures invalidate the whole contiguous capture for evaluation; preserve its prefix and failure counters rather than stitching audio. Calibration/transition exclusion rules must be explicit. Do not use firmware anomaly fields as truth or split windows from one recording across train/test.

The template's example voltage/distance and zero hashes are placeholders, not measurements or provenance. Replace every placeholder before collection. All newly planned physical sessions, including the first ABA, remain pending until recorded and checked. Software synthetic tests do not count as labeled bench data.

No dataset is currently published. There are no measured detection results.

Future recordings must come from controlled, authorized bench tests. Keep unreviewed recordings under `dataset/raw/`, which is ignored by Git. Do not include speech or identifiable background audio in a public release.

Record device aliases, recording session, sample rates, sensor position, operating speed, mounting, background conditions, software version, and normal/controlled-variation labels. Split training and test sets by session or device before generating windows. Synthetic waveforms must be labeled as synthetic.

The repository MIT License does not grant a license to datasets. Each dataset release must include provenance, permissions, a separately chosen license, and its own manifest. Normal device monitoring will not retain or upload raw audio.

## Manifest and offline evaluation

[manifest.example.json](manifest.example.json) is a template, not a measured dataset. Its example WAV paths do not exist in this repository. Replace the paths and annotations with authorized controlled sessions, and set provenance truthfully. Use [the offline workflow](../docs/OFFLINE_WORKFLOW.md) to extract shared C features and evaluate held-out sessions. Synthetic demo WAVs are generated only under ignored local output folders.
