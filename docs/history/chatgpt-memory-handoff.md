# Charge-05: ChatGPT memory handoff

This is a finding aid, not a design specification, BOM approval, test instruction, or authorization to operate hardware. The archive is a reconstruction from available memory, excerpts, project instructions and older reports (21 November–15 December 2026). It is not a full export of the original chats. Its Rev.2 base is `17cf46845d6a069bfa9f14858706bfb305194532`; the archive itself is pinned to `3caa3f479bcb5d5e2a6a59c4128fa8dff569718e`. Current-document comparisons were made against `62491bd43f71c1781238cd164f94b713b3288b9d` on `feature/axon-battery-integration`. On other branches, re-check the applicable sources and latest explicit decisions.

## Source coverage and disposition

| Source | Reviewed lines | Where to recover the details / how to use them |
| --- | ---: | --- |
| [Archive README](https://github.com/naked-singularity/charge-05/blob/3caa3f479bcb5d5e2a6a59c4128fa8dff569718e/docs/archive/chatgpt-memory-2026-12-16/README.md#L1-L8) | 1–8 | Provenance and limitations. Missing excerpts are not evidence that no decision was taken. |
| [Prehistory](https://github.com/naked-singularity/charge-05/blob/3caa3f479bcb5d5e2a6a59c4128fa8dff569718e/docs/archive/chatgpt-memory-2026-12-16/01-prehistory.md#L1-L27) | 1–27 | Early TL431/M-120 measurements, PWM sweep and dead band, SerialUPDI bring-up, uncertain component identifications, and a separate flyback investigation. M-120 data do not calibrate the LRS. |
| [Rev.1 and Rev.1.1](https://github.com/naked-singularity/charge-05/blob/3caa3f479bcb5d5e2a6a59c4128fa8dff569718e/docs/archive/chatgpt-memory-2026-12-16/02-legacy.md#L1-L13) | 1–13 | Rev.1 low-side ACS/X9C, historical setpoints, firmware corrections, UART3/OPI flashing and logging assumptions; Rev.1.1 PWM proposal was discontinued. A single ACS does not measure total battery or inverter current. Do not transfer the old calibration or wiring to Rev.2. |
| [Rev.2 and S72 bench](https://github.com/naked-singularity/charge-05/blob/3caa3f479bcb5d5e2a6a59c4128fa8dff569718e/docs/archive/chatgpt-memory-2026-12-16/03-rev2.md#L1-L11) | 1–11 | Design progression, trial configurations, and monitoring history. See corrections and boundaries below. |
| [Workflow](https://github.com/naked-singularity/charge-05/blob/3caa3f479bcb5d5e2a6a59c4128fa8dff569718e/docs/archive/chatgpt-memory-2026-12-16/04-user-workflow.md#L1-L16) | 1–16 | Stable work preferences are suitable for the electronics memory; operational contracts remain in [project rules](../../AGENTS.md) and [monitor documentation](../../monitor/README.md). Old household backup/load observations remain historical and are not personalization or test limits. |
| [Source and artifact index](https://github.com/naked-singularity/charge-05/blob/3caa3f479bcb5d5e2a6a59c4128fa8dff569718e/docs/archive/chatgpt-memory-2026-12-16/05-sources.md#L1-L12) | 1–12 | Exact names, historical Git references, three distinct Rev.1 handoffs, and their availability limits. Source links do not authorize merging or restoring artifacts. |
| [Component inventory](https://github.com/naked-singularity/charge-05/blob/3caa3f479bcb5d5e2a6a59c4128fa8dff569718e/docs/archive/chatgpt-memory-2026-12-16/06-component-inventory.md#L1-L177) | 1–177 | Preserve the entire source table by reference, including article IDs, literal values, status, quantity and origin for every row. Not a current stocktake or a production BOM. |

## Corrections and boundaries that matter when resuming

- **LRS ADJ:** the archive's 13.6 V at 1 kΩ was corrected to **13.9 V at 1 kΩ** in [the original measurement note](../measurements/2026-12-05-lrs100-adj.md). A later 1.12 kΩ configuration is reported at 13.8 V. Keep these experiments separate.
- **S72 baseline vs. experiment:** the accepted 13 December [FB intermediate baseline](../rev.2/fb-intermediate-baseline.md) had R0 **10 kΩ**, Rlim **470 Ω**, Rpar **220 kΩ** (earlier measured **1030 kΩ**). The **15 kΩ nominal / 14.9 kΩ measured** R0 and **~8.94 V** passive output belong to the separate [lower-range experiment](../rev.2/fb-lower-range-v4.md). The archive places them close together; they do not describe the same setup.
- **Bench is not production:** use [ADR-0021](../decisions/0021-rev2-hardware-i2c-pinout.md) for the accepted production pinout design, not the [bench UART configuration](../decisions/0047-s72-host-autotest.md). The active PlatformIO environment at the compared commit was `s72-uart`; older separate `s72-autotest` mentions in [status](../status.md) are historical. Keep the checkpoint and raw evidence intact; changes require the appropriate approval, not an archived instruction.
- **Limits are not qualifications:** [ADR-0049](../decisions/0049-rev2-105w-10a-envelope.md) supersedes older 100 W / 6 A language with a 105 W project envelope and independent 10 A ceiling; 14.5 V PSU target, 14.8 V bench diagnostic trip, and 14.2 V loaded-trial/battery target are different concepts. The recorded 106.353 W two-strip guard abort at 14.2 V was not a loaded pass; the 13 V / 1270.927 s dwell did not measure temperature or establish hot-load-release safety. Neither record qualifies continuous 105 W, substitutes for physical protection, or authorizes a battery or inverter connection.
- **Current acquisition and tooling:** [ADR-0063](../decisions/0063-mean-current-acquisition.md) reports 4565 valid Mean128 windows in the passive 500 Hz test, not general calibration or thermal qualification. [Virtual battery integration](../rev.2/virtual-battery-integration.md) describes the common Qt flow and records passive feedback HIL as pending. Receipt timing and sampled peak are not physical latency or maximum. Use one monitor connection, capability gating, STOP, and the existing Tests dialog and report pipeline; do not carry settings from the archive forward blindly.

## Inventory map

The source identifies `components_catalog.pdf` as four pages of Nov–Dec 2022 orders (PDF created 24 November 2026). There are **169 consecutively numbered records** (row `n` is source line `n + 6`), **84** labeled `Заказ, PDF` and **85** additional records. Orders are not current stock; schematic labels, donor IDs, photos, installed items, and proposals are distinct observations.

| Rows | Source lines | Evidence class and caveat |
| --- | --- | --- |
| 1–84 | 7–90 | Order list; retain IDs and literal entries, including `«1,0 mОм»` in row 18. Do not infer sale unit or exact module model. |
| 85–108 | 91–114 | Motherboard donors; quantities unknown, markings such as `S72 / 2N7002` tentative. |
| 109–115 | 115–121 | Photo counts 1/4/3/2/4/5/1; possible overlap with donors, five NICON KME 105°C with unknown capacitance/voltage. |
| 116–129 | 122–135 | UPS schematic; do not infer exact CS2-V1.3 board fit or count parts from labels. `LM324` and `7805` U5 variants are distinct. |
| 130–149 | 136–155 | Project/installed/donor parts; UF3205L four recalled vs. two on the bench are not additive; failed 470 µF / 16 V is not available stock. |
| 150–169 | 156–175 | Equipment, loads, and battery history, not a live characterization. |

`Charge-05_donor_components.pdf` (15 positions) is referenced at line 177 but was not recovered. The EasyEDA/Rev.1 archives and three handoffs are indexed by their original names in the source, not recreated: no original ZIP, raw logs, photos or hardware measurements were independently recovered as part of this import. No new decisions or hardware validations follow from this document.
