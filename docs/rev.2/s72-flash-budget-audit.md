# S72 Flash budget audit — 2026-12-14

Scope: user asks for actual current firmware footprint by subsystem and estimate of remaining functionality. No implementation, pin, threshold, calibration, operating permission or merge change. Branch feature/charge-profile, source/host7f559e9faaff4391028fada8594b19c8b7c61e0d, verified CI49192586506, audit artifact16708513793 (s72-uart-symbols.txt, sections, disassembly). 4092B Flash = .text4074 + .data18; static SRAM68 = .data18 + .bss50. .debug sections do not occupy target Flash. Main prologue allocates13B stack frame, not a total stack bound. Physically tested simple-map baseline3322B, integrated candidate4092B (+770 net; compiler flags and integration changed, so not a clean feature ablation). No stack high-water or new physical test.

## Exact linked symbols
| group | bytes |
|---|---:|
| main |2160|
| UART capture550 + RX poll102 + wait84 |736|
| ADC div58 + read ADC66 + sum48 + mux64 + read_mv248 |484|
| profile_service |298|
| map table46 + map_offset44 + start_operating_ok26 + voltage_error22 |138|
| remaining runtime/startup/libgcc/initialized data |276|
| total |4092|

## Estimated functional allocation, including inlined code
Manual attribution of contiguous address ranges in disassembly, not a feature-removal build or exact independent module cost. The following account for all 2160 bytes of main (hex half-open ranges; mixed/shared branch and register management allocated to nearest function). Shared helpers charged once; compiler changes will alter actual savings. Rounded budgets appropriate for decisions.

| subsystem | main attribution B | named symbols B | approximate total B |
|---|---:|---:|---:|
| UART incl commands/lease, initialization |298|736|1034|
| FB map, startup qualification, PWM correction/cadence |786|138|924|
| ADC/current/NTC sampling and VOUT calculation |64|484|548|
| charge profile incl start, RTC, state encoding |170|298|468|
| CC/CP arithmetic, limiting and mode selection |268|0|268|
| fault handling, voltage protection, LED/status |282|0|282|
| common init/boot/control state |292|0|292|
| remaining runtime/libgcc/data |0|276|276|
| total |2160|1932|4092|

Ranges:
- common: 6e4–770, 7ca–862.
- UART: 770–7b8, 9d8–a36, a90–ab0, b24–b2a, dd2–e12, f0c–f2a (includes local button and shared stop paths).
- profile: 7b8–7ca, a36–a90, ab0–ac8, dce–dd2, eea–f0c.
- ADC: 88c–8a4, da6–dce.
- fault/UI: 862–88c, 8ea–95e, 9c0–9d8, d4c–d8a, da0–da6, eca–eea.
- CC/CP: 8a4–8ea, 95e–9c0, cb2–cd4, ce4–d10, d8a–da0.
- FB: ac8–b24, b2a–cb2, cd4–ce4, d10–d4c, e12–eca, f2a–f54. Several boundaries include shared scheduling/limit code.

## Remaining functionality: planning estimates, not builds
Grounded in ADR-0015/0019/0021/0022/0023/0025/0044/0049, charge-state-machine-proposal.md, rev.2/roadmap.md. Bench and production pin maps differ. OLED excluded. Existing CC/CV/CP and timed Float should be reused, not budgeted a second time. Actual production hardware, safe operating settings and startup/autonomy policies remain open.

| minimum remaining | incremental Flash B before removal of bench-specific code |
|---|---:|
| second ADC channel V_BAT, per-channel calibration, reuse ADC/VDD |100–180|
| separate V_PSU ceiling and V_BAT feedback/validity interaction |80–160|
| NTC raw threshold/invalid sensor, thermal inhibit and recovery |80–160|
| production start/permission/loss of supply/recovery, independence from host lease |120–240|
| watchdog, reset cause handling, BOD policy (fuse config itself needs no code) |30–80|
| V_BAT and new reasons in telemetry, reusing protocol |40–100|
| subtotal |450–920|

Optional/deferred/needs approval, not minimal first assembly: EN/HW_FAULT for external safety stage40–100B; bounded I2C master/timeout150–300B plus fan control50–120B; thermal power derating beyond simple thresholds80–180B; persistent configuration/CRC100–250B. Additional hardware costs and physical qualification are separate from Flash. Fan could be independent hardware instead of using MCU/I2C; pin availability ADR0021. Do not treat a hardware safety reservation as physically installed. Do not assume NTC is battery temperature. Direct power path cannot assure isolation or detect mains loss reliably; do not promise autonomous recovery.

Unoptimized estimate minimum4542–5012B, over capacity446–916B. With desired engineering reserve300–500B, reclaim746–1416B relative to present build, or choose a larger MCU after approval. These are estimates, not acceptance requirements. Optional functions add further headroom demand.

## Optimization order proposed (not implemented)
1. UART + commands (~1KB): design lean production frame for raw V_PSU/V_BAT/current/NTC/ref and essential state, sequence/integrity/fault/STOP; host derives labels, plots, min/max only if adequate sampling or equivalent protection/diagnostic evidence retained. No removal of local fault/independent protection, no unsafe dependence on host. Replace bench-only lease/SET/PROFILE scaffolding with agreed production command/permission policy, keep necessary bench diagnostics separately outside production path if approved. Potential250–450B, contingent on exact feature retention. 
2. Reorganize integrated FB/CC/CP around one actuator update; eliminate duplicated qualification/timing branches only with measured/synthetic regression. Potential100–250B; no loss of startup guard or protections by default.
3. Shared ADC/channel and integer helpers, code-generation/ABI experiments against exact ADC regressions. Potential30–100B. Do not sacrifice calibration for minor savings.
4. Review boot/state/telemetry duplication; potential50–150B, overlapping estimates above; don't add independently as guaranteed savings. 
No guaranteed fit on ATtiny404. Prioritize full minimum functionality and safety over forced 4KiB fit. An 8KiB-class MCU is a reasonable alternative if compact refactor cannot provide reserve; no specific part or pin compatibility approved. User asked audit, not code changes.

Source: [current CI](https://github.com/naked-singularity/charge-05/actions/runs/49192586506), [integrated bench candidate](s72-charge-profile-bench.md), [roadmap](roadmap.md), [profile proposal](charge-state-machine-proposal.md).
