# FB follow-up: lower limit, acquisition and Flash audit (13.12.2026)

Review only; no hardware, firmware or accepted thresholds changed. Baseline rev-2 c66f295f98156bbb69812b52686e562642e972e3, checkpoint/fb-v5-20261213 preserved. Compared 4c373a0..c66f295: documentation only; CI49159481148 applies to unchanged AVR source.

## R0 proposal
Rpar220k, internal Rlow=15.4k||220k=14.392523k, Rupper75k, Vref2.495V, Rlim470R. Ideal passive V=2.495*(1+75/(14.392523+R0[k])); ideal full-on replaces R0 with R0||0.470k (RDS ignored). Common82 not confirmed, tolerances/reference current not modeled. R0 for 9V=14.37381k.

| R0 k | passive V | ideal on V |
|---:|---:|---:|
|10|10.166|15.103|
|12|9.585|15.100|
|13|9.326|15.099|
|14|9.086|15.098|
|14.3|9.017|15.098|
|15|8.861|15.098|

Prefer 14k or 14.3k proposal, not installed. LRS rated adjustment min10.2V; below rating requires supervised unloaded then validated load tests, check controller supply, ripple/stability and margin to LOW8V. Unplug and verify discharge before changing external resistor; no battery/inverter, no forced full duty or OVP changes. Recheck passive startup/STOP and representative 12/13/14.5V tests within existing scope. Ideal upper value not safety guarantee.

## Acquisition
220k auto evidence: passive9.946->10.182V, initial12V median7.978->12.325s; 14.4->14.5V9.149->1.809s. Current control_due() ADAPT_DEAD_MV=10000 disables lower-zone 10-loop decision and lower 15-loop condition at new idle; auto_next() still allows earned fast step82 independent of this threshold when error>=1600 and quiet evidence/gain qualify. This is a concrete contributing mechanism; not proven sole cause, changed duty/voltage plant also matters. Preserve HOLD25/45mV, fault checks and caps. Proposal: estimate passive voltage from quiet duty0 and combine relative boundary with demonstrated low response, or use evidence directly; evaluate separately from hardware change and map. Do not simply increase duty/cadence without physical response evidence.

## Resource evidence
Downloaded CI49159481148 artifact16695510558 and inspected sections, nm and disassembly. Flash3916/4096 (180 free,95.6%), .text3898 .data18 .bss57, SRAM75/256 static. Calibration-locked build2470B, delta1446B is compiled marginal difference, not a precise standalone regulator size (LTO changes other code). main 0x57c..0xe92 =2326B, UART capture630, RX poll90, wait84, ADC read66/sum48/mux64/read_mv280=458, control_reset12 and voltage_error22=34, remaining .text276 incl vector/startup/shared runtime, .data18. Manual disassembly attribution of inline control: 0x8f2..0xca2 (944B), 0xda0..0xe44 (164B), plus helpers34 =1142B; indicative not isolated marginal cost. UART capture/RX/wait804B plus inline init ~72B; ADC group458B plus inline ACS/NTC scheduling ~72B; other inlined main1074B includes startup, GPIO, fault, button, LED, target and remote lease. Arithmetic/runtime shared. No new compilation or hardware tests; current stack high-water unknown. Previous fixed gain and simpler cadence trials rejected due regression; do not remove proven protections. Next audit with controlled compile-time feature toggles (same env, temporary builds) and size deltas; preserve regression. Investigate compact telemetry, LED patterns, ADC integer math with exact/ bounded equivalence, common sensing and current-first control. Keep bench diagnostics as needed; consider ATtiny804 only after agreement if 4KiB inadequate.

## Map (proposal, not implemented)
Existing Control stores only previous duty/mv, gain/evidence/settled; reset on target change. No persistent or multi-point map, interpolation, EEPROM. Prior proposal adaptive-fb-next-proposal.md and adaptive-fb-adc-esp-discussion.md: 4–6 conservative RAM points, no EEPROM initially. 220k unloaded 12V duty2593–2594, 14.2V2708, 14.5V2725; 13V two-strip2661 not a matched no-load point. Need new map after R0 change. Use fixed target voltage knots (e.g. 12,12.5,13,13.5,14,14.5V), duty uint16, validity bitmap, optional normalized gate command from VDD; fixed knots 12B+validity, variable pairs 24B + metadata; not measured Flash. Only update on stable HOLD after dwell, qualified current/load/temperature, never when fault/saturated/transient/CC/CP. Map estimate is feed-forward to bounded conservative approach from below, not blind jump or hard limit; retain independent fast ADC fault checks and feedback. Different load/VDD/thermal/history and nonlinear knees, RC delayed response and changed component values can invalidate map. No extrapolation across lower dead zone, no automatic high-duty restore after reset/load removal, no blind jump with battery. Start from PWM0 if unknown; persistent calibration/CRC/version only if necessary, no writes every HOLD. Current limit 10A, 105W budget, battery target14.2V and PSU14.5V remain project limits; CC/CP on MCU not implemented; qualify ACS spikes/high range first. Compare simple map-assisted acquisition against frozen v5 and current/voltage extrema, delay and recovery. Map may replace some search complexity but no guarantee it saves Flash. Do not implement behavior changes until agreed.
