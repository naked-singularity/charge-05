# Charge-05 historical chat handoff

The [source snapshot](../archive/chatgpt-memory-2026-12-16/README.md) is a reconstruction from available chats, memory, project instructions and older reports, not a complete chat export. All seven files are preserved unchanged from `3caa3f479bcb5d5e2a6a59c4128fa8dff569718e`. These are historical records, not design specifications, a current parts count, or permission to operate hardware.

| Source | What it preserves | How to use it |
|---|---|---|
| [README](../archive/chatgpt-memory-2026-12-16/README.md) | Provenance and original Rev.2 base | An absent record does not mean no decision was made. |
| [01 — Prehistory](../archive/chatgpt-memory-2026-12-16/01-prehistory.md) | M-120/W-120 TL431 work, actual PWM sweep, SerialUPDI bring-up and separate flyback donor | Do not apply the M-120 dead band, settings or early pin assignments to LRS. Flyback failure cause was not established. |
| [02 — Legacy](../archive/chatgpt-memory-2026-12-16/02-legacy.md) | Rev.1 circuit and firmware, T1 monitoring, OPI UART flashing, discontinued Rev.1.1 PWM proposal | Distinguish reported host checks from hardware verification. Do not carry over wiring, calibration or thresholds. One charge-path current sensor does not establish net battery current with an inverter on another path. |
| [03 — Rev.2](../archive/chatgpt-memory-2026-12-16/03-rev2.md) | Design chronology, S72 trials, PWM load/ACS filtering observations and Axon bring-up | Use the corrections below; historical host names and UART assumptions do not define the active setup. |
| [04 — Workflow](../archive/chatgpt-memory-2026-12-16/04-user-workflow.md) | Historical project priorities, preferences, Qt transition and personal load context | Use [project rules](../../AGENTS.md) and the [monitor contract](../../monitor/README.md) for active work. Historical equipment details are not inventory or test profiles; do not republish them outside the private repository. |
| [05 — Sources](../archive/chatgpt-memory-2026-12-16/05-sources.md) | Historical report and artifact names, source gaps and then-existing branches | A reference is not proof that an original ZIP, schematic export or raw measurement was recovered. |
| [06 — Components](../archive/chatgpt-memory-2026-12-16/06-component-inventory.md) | 169 records: 84 order rows plus 85 historical additions. Exact order IDs, literal marks, quantities and provenance retained. | Orders, donors, photos, schematic labels and installed parts may overlap. Do not add counts across sources or infer current stock; this is not the MVP BOM. |

## Corrections for future reference

- The original [LRS ADJ measurement](../measurements/2026-12-05-lrs100-adj.md) corrects the recalled 13.6 V at 1 kΩ to **13.9 V at 1 kΩ**. Do not combine separate configurations.
- The accepted [FB intermediate baseline](../rev.2/fb-intermediate-baseline.md) used **R0 10 kΩ**. Nominal 15 kΩ / measured 14.9 kΩ and the ~8.94 V passive result belong to the [separate follow-up](../measurements/2026-12-13-s72-r0-15k-145v-autotest.md), not that baseline.
- [ADR-0021](../decisions/0021-rev2-hardware-i2c-pinout.md) is the production-design map; [ADR-0047](../decisions/0047-s72-host-autotest.md) is a bench UART decision, with one active `s72-uart` profile at the reviewed revision. [ADR-0049](../decisions/0049-rev2-105w-10a-envelope.md) supersedes the older project envelope. Neither the two-strip power-limit abort nor the 13 V dwell qualifies continuous output, thermal safety or battery operation.
- For open versus accepted MVP decisions use the [MVP register](../rev.2/mvp.md), not the archive's list of branches or recommendations. No design or hardware verification was performed during the import.
