# v2 Flash deployment plan — December 2, 2026

**Stages A and B completed after their explicit maintainer approvals; normal v2 is deployed and initial boot/feature reception is verified. Physical acceptance below remains pending.** Work remains on `feat/board-mvp`; no commit or push. This plan supersedes the old proposal to repeat the synthetic SRAM spike. Every subsequent device access, including serial opening, reset/halt and protection checks, needs explicit maintainer approval. Approval of this document alone is not an executed hardware result.

## Frozen build identities

All three builds include calibration-failure retry, clipped-window entry evidence and the `no_signal` guard. These are compiled candidates, not physically accepted firmware. Built using Arm GCC 14.3.1 / 14.3.Rel1 and STM32CubeC5 2.1.0 (`abeee83eb7181ce278c65681196ede45c930a7ec`), with HAL drivers pinned to `9cc83edc954b163ab86bf7e2f16a5356c2d38680`. Evidence: ignored `outputs/v2_handoff_20261202_01/{build-commands,source-snapshot,tool-versions,images}.json` and per-image build/size/symbol logs.

| Purpose / path under `build/` | ELF SHA-256 | ELF file bytes | BIN / load bytes |
| --- | --- | ---: | ---: |
| Normal microphone Flash: `v2-20261202-mic-flash/openfault.elf` | `421202f920be6f8a1c7cfe0ee480f024e1c1d074489e0100770d14aebddf4ed7` | 1,395,752 | 24,080 |
| Experimental microphone Flash: `v2-20261202-raw-mic-flash/openfault.elf` | `a0fd9b3092ba06442f6fee90fc954e24278f0973eb1efdeb292eb893714afc4a` | 1,407,460 | 24,752 |
| Experimental microphone SRAM: `v2-20261202-raw-mic-ram/openfault.elf` | `cc175e4083a421ba60f87d5091b642b74404e2b723afd406a45b34ede24f45b9` | 1,407,460 | 24,752 |

The same-directory BIN SHA-256 values, in table order:

- `bd7b4c4b54eadece53a948ddab9c01a7da836b62b77e45861220ac42927b587e`
- `3a8f7ddcfb6fb55f83b98365007024d4cf431df9417714d9b1f0356b5b96ec37`
- `0064d9debb3cf61e8e87a8496fb00669c7ed9aeeac64c67b8b0897f09be8550c`

Only the **normal microphone Flash** image was programmed in Stage B. `OF_MICROPHONE=ON`, `OF_RAW_CAPTURE=OFF`, `OF_RAW_SPIKE=OFF`: no `of_raw_audio`, `of_raw_json`, `of_spike_sample` symbols and no `OFR2` signature in its BIN. Its feature-only UART remains 115200 baud. Both raw candidates use PCM24 at 921600, contain the raw functions/signature, and contain no spike sample function. Their use requires separate image/run approval after normal-v2 acceptance. The SRAM candidate passed the offline SRAM-only ELF parser; it has not been loaded on the target.

Normal-v2 file-backed load range is `0x08000000..0x08005E0F`; only 8 KiB pages **0–2** are needed. This page calculation does **not** apply to the raw Flash candidate, which extends into page 3. Do not substitute any other image without recomputing this plan and obtaining approval.

## Approval A: device preflight and backup only

**Executed and verified, December 2.** STM32CubeProgrammer 2.24.0 reidentified probe `STLINK_SERIAL_REDACTED`, NUCLEO-C5A3ZG, STM32C5 device ID `0x45A`, revision Z, **3.29 V**, 1 MiB Flash. SWD was under hardware reset with an explicit halt. The following values were read anew, not assumed from December 1:

| Field | Fresh measured value | Proposed Stage B temporary / restored value |
| --- | --- | --- |
| `WRPSGn1` | `0xFFFFFFE0` | `0xFFFFFFE3` / `0xFFFFFFE0` |
| `WRPSGn2` | `0xFFFFFFFF` | Unchanged |
| `HDP1_STRT` / `HDP1_END` | `0x0` / `0xB` | Unchanged |
| `HDP2_STRT` / `HDP2_END` | `0x1` / `0x0` | Unchanged |
| `RDP_level` | `0xED` (Level 0) | Unchanged |
| `BOOT_LOCK` / `BOOTADD` | `0xB4` / `0x80000` | Unchanged |
| `SWAP_BANK` | `0x0` | Unchanged |

Preflight plus both backup connections returned the same **24 actual option fields**. This count excludes the log's Bank/Address metadata; the older 26-entry comparison included those two metadata labels. All raw logs are preserved. Two full under-reset Flash reads are **byte-identical**, both SHA-256 **`7a592984433f12fa4d211d4c804f77abc677395c6a5ab61ca330a4205acd2c42`**, matching the preserved installed-v1 snapshot. Plausible v1 vectors are SP `0x200055D0`, reset `0x08000A61`. This establishes installed Flash identity, not a new running-v1 serial observation.

Evidence is in ignored `outputs/v2_stage_a_20261202_01/`: `authorization.json`, `preflight-authorized.log`, `preflight-options.json`, `option-comparison.json`, `readbacks/backup-{1,2}.log`, both `readbacks/v1-full-read-{1,2}.bin`, `receipt.json` and `stage-b-proposal.json`. Both full backups and the rollback image are host read-only files. Rollback `v1-rollback-pages-0-2.bin` is **24,576 bytes**, SHA-256 **`3664c82bbd77aff2c9859d26ac9c5ac8771d16e2ba7109bbfc778a37ea5a0c77`**, exactly the first `0x6000` bytes of both fresh and preserved v1 backups. Restoration itself remains untested.

The normal-v2 ELF/BIN hashes were rechecked and still match the frozen table above. The Stage A WRP proposal was derived from these fresh values: **`0xFFFFFFE0 → 0xFFFFFFE3 → 0xFFFFFFE0`**, changed mask `0x00000003`. Only pages **0–2** may be erased/programmed; WRP grouping also makes page 3 writable temporarily, so page 3 must be independently verified unchanged. This transition was subsequently executed and restored in Stage B below.

The initial sandbox attempt saw no probe; the approved outside-sandbox connection succeeded. One backup command was rejected before connection because the CLI rejects non-ASCII characters in file-path arguments; the successful retry used ASCII repo-relative output paths. Both failed attempts are retained. Future CLI file arguments must likewise be ASCII relative paths. No Flash/SRAM programming, erase, option-byte write, serial opening or run/resume command occurred in Stage A. The last programmer report was **halted**; no post-disconnect runtime behavior is inferred.

The approved Stage A procedure, retained for traceability:

1. Use local official STM32CubeProgrammer 2.24.0, exact serial, SWD under hardware reset (`mode=UR reset=HWrst`), as in the December 1 deployment. Save full commands, tool version and unedited logs in a new ignored output directory. Rehash the exact v2 ELF/BIN before any staging.
2. Display and save **all actual option fields**, including both `WRPSGn` values, HDP start/end for both banks, RDP, BOOT_LOCK, BOOTADD, SWAP_BANK and other boot/reset fields. Check HDP visibility under reset; a hot-plug register zero or zero-filled protected upload is not authoritative. Stop if access would require an HDP/RDP/security change; none is authorized by this plan.
3. Read full `0x08000000` / `0x100000` Flash under reset, twice, require identical bytes, plausible vectors and nonempty contents; retain both hashes/logs and an immutable current-v1 backup. Compare with the preserved December 2 current-v1 backup `outputs/spike_sram_20261202_01/ram_load/factory_flash.bin` (1,048,576 bytes; SHA-256 `7a592984433f12fa4d211d4c804f77abc677395c6a5ab61ca330a4205acd2c42`). This file is the installed v1 snapshot despite its historical filename; it is not the original OEM factory firmware. If the fresh hash differs or visibility is uncertain, stop for review before writes.
4. Prepare a rollback page image from the verified fresh v1 backup: the first `0x6000` bytes, covering pages 0–2. Hash it and verify it equals those bytes in the preserved full v1 snapshot. Keep the entire 1 MiB backup as the reference for unchanged-page verification.
5. Calculate the smallest temporary WRP change from the **freshly observed values** using RM0522 Rev 1 table 29. For STM32C59x/5A3, pages 0–2 span two WRP groups; the proposed temporary value is `observed_WRPSGn1 | 0x00000003`, preserving every other bit. This necessarily unlocks the group containing page 3, but page 3 must not be erased or written. If already writable, no protection change is needed. Show the observed, temporary and restoration values plus all unchanged fields to the maintainer, then stop for explicit write/protection approval. The old `0xFFFFFFE0 → 0xFFFFFFE3` is historical only, never a default.

Stage A completed and execution stopped at this boundary until the maintainer's subsequent explicit Stage B approval.

## Approval B: exact normal-v2 write and protection restoration

**Approved and executed.** The maintainer's latest `核准階段 B` superseded the immediately preceding decline. Normal-v2 ELF SHA-256 `421202f920be6f8a1c7cfe0ee480f024e1c1d074489e0100770d14aebddf4ed7` was programmed, with temporary/restored `WRPSGn1=0xFFFFFFE3/0xFFFFFFE0`, pages 0–2 only. A new pre-write full v1 read matched Stage A. The official CLI verification and an independent 1 MiB expected-image comparison passed. All 24 actual option fields were restored; HDP/RDP/boot fields did not change. Full v2 readback SHA-256: **`bc66cfbd2e23da40531953d3b04698802d240b341b97b4192f82bf29a692e4ec`**. No rollback was needed; rollback programming remains untested.

Executed evidence is under `outputs/v2_stage_b_20261202_01/`: authorization, `execute_flash.py`, raw CLI logs, immutable readbacks, `execution.json`, `receipt.json` and boot measurements. The original Stage A machine-readable proposal remains a historical proposal; actual commands/return codes are in the Stage B execution record.

The first reset/run succeeded at the CLI but its strict listener stopped on a pre-reset partial JSON line. Its failed `boot-capture/` and all wire bytes were retained. A second reset/run and read-only check, within the approved Stage B boot verification, explicitly retained startup bytes before a schema-valid normal-v2 boot; there was no resynchronization or dropping after that boot. `boot-aligned-02/boot-capture/` recorded **615 features, seq 0–614**, one boot, zero gaps, zero overruns, zero clipped samples and a valid automatic calibration summary (**436/468 accepted, 32 outliers rejected**). Maximum reported foreground-plus-UART duration was **66 ms**. This short run does not establish a 30-minute timing/stability result.

Boot declares feature-only v2 microphone mode at 115200, `raw_capture=false`, `raw_bits=0`, `raw_audio_storage=false`, and `reset_flags=0x04000000` (**PIN/NRST** in the pinned DFP). The command connects using `reset=HWrst`, while its log also labels `-rst` as a software reset. A software-only reset flag or power-cycle cause was **not independently verified**. No further reset was performed to force a preferred result. Physical USB-cycle/reset-cause acceptance remains pending. These observations are initial deployment evidence, not complete normal-v2 physical acceptance.

The approved procedure, retained for traceability:

1. Keep the same verified probe/target under reset. If required, change only the approved WRP bits; read back and verify that every other option field, including HDP, is unchanged. No mass/bank erase, HDP change, RDP transition, boot setting change, OTP or key operation is part of this plan.
2. Follow the December 1 ELF `-w IMAGE -v` procedure. Limit erase/program activity to the image's necessary pages **0–2** and retain the CLI erase log; do not use `-e all`. Require the reported erase set to match the planned pages. The official programmer erases before download; an unexpected erase scope is a failed deployment, not permission to continue. See [STM32CubeProgrammer 2.24.0 command documentation](https://dev.st.com/stm32cube-docs/prog/2.24.0/en/docs/markup/CubeProg_Command_Lines.html).
3. Read all 1 MiB back under reset. Independently compare every file-backed ELF `PT_LOAD` byte at its load address (including `.data` initializers), not BSS/debug sections. Require every byte at and beyond **`0x08006000`** to equal the preflight v1 backup. Record per-segment checks and full readback SHA-256. Bytes after the new load end within page 2 may be erased padding; they are within the authorized page set.
4. Restore WRP to its **exact saved preflight value**, not a remembered constant. Display/parse all option fields again and require zero differences from the preflight snapshot, including HDP/RDP/boot fields. Restoration is an obligatory step even when programming/verification fails; preserve the failure and do not run an unverified image. If restoration cannot be verified, stop and report the actual state.
5. Only after readback and option comparisons pass, start the feature listener and execute the specifically approved reset/run. Capture a v2 microphone boot, declared feature-only mode and reset flags. Any physical USB cycle or B1/fixture action is performed by the maintainer after its specific approval. Serial opening can affect RTS/DTR; it is part of device access.

The Flash/protection procedure follows [RM0522 Rev 1, sections 6.4–6.5 and table 29](https://www.st.com/resource/en/reference_manual/rm0522-stm32c5xxx-series-advanced-armbased-32bit-mcus-stmicroelectronics.pdf#page=153) and the local pinned official tool. Historical success is not a measurement of current protection state.

## Rollback to the current v1 backup

**Prepared and included as conditional recovery in Stage B approval, not exercised.** Future rollback outside that completed scope needs explicit approval. Under the same verified under-reset access and exact saved protection state, temporarily unlock only the required WRP groups, reprogram the hashed **v1 pages 0–2** extracted from the verified current-v1 full backup, and verify. Restore the original WRP and compare every option field. A full 1 MiB readback must match the current-v1 backup SHA-256 `7a592984433f12fa4d211d4c804f77abc677395c6a5ab61ca330a4205acd2c42` before the approved reset/run and receive-only v1 confirmation. Do not blindly download the whole 1 MiB backup: pages outside the authorized set are preserved. No factory restoration, mass erase or security reset is proposed.

## Subsequent physical acceptance — partial observations

The subsequently authorized on-site session confirmed black-RESET PIN, HotPlug/SWrst SFTRST+PIN, and B1 blue-to-green calibration. USB power-up boot flags were not captured. Both tapping attempts remained valid/green, so failure LEDs and retry from failure are still pending. The separately labelled 30-minute listener is recorded in [VALIDATION.md](VALIDATION.md); the raw microphone image/ABA and fan controls remain unexecuted. Host WAV recovery and one-second smoothing analysis do not change firmware or complete these physical gates.

The maintainer operates the board and fixture. Obtain specific approval before each device-connected step; preserve failures and raw evidence in new session directories.

1. Verify boot reset cause against the known authorized reset/power action. A software-reset flag alone does not validate power-on flags.
2. Release B1; observe about 2 s settling (32 windows) plus about 30 s collection (468 windows), solid LD3 during normal-image calibration, and a valid summary. Verify debounce/release timing and LEDs physically.
3. For the still-pending failure test, use the proposed phone pure tone **1 s on / 2 s off** through collection after settling, without threshold changes. Record an actual invalid summary/reason, green off with alternating red/blue, continued features and successful B1-release retry after silencing the tone. The 33% tone duty cycle does not guarantee 33% rejected windows; retain any valid/green result without claiming failure-path acceptance. This stimulus is planned, not executed.
4. Record 30 minutes with the fixed normal fixture: zero unexplained resets, sequence gaps and overruns. Preserve boot/calibration, clipping, alerts and health/timing evidence. An unexplained reset is a failed run even if the restarted stream is continuous.
5. Record separate fixed-geometry fan-off and fan-on controls; report all twelve per-band median dB differences, sample counts and rejected/clipped windows.
6. After normal-v2 acceptance, request approval for one exact experimental microphone image and run. Perform the first complete labeled raw ABA per [EXPERIMENT_PROTOCOL.md](EXPERIMENT_PROTOCOL.md), `overrun=0`, valid metadata/markers, strict integrity and same-window PCM24 WAV/MCU RMS/band comparison. I2S cadence is approximately 64.17 ms, not the synthetic 65 ms. SRAM is an available candidate, not a selected or executed deployment.
