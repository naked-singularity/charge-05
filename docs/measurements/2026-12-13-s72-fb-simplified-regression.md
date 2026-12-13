# 13.12.2026 — Simplified FB: physical regression against Adaptive v5

User reports all requested tests performed and supplies 19 files. Candidate attribution based on user report, automatic/manual profile fields and sequence, not readback of flashed SHA; reference v5 [2c45bc7](https://github.com/naked-singularity/charge-05/tree/2c45bc714f8e1e23d0f9059eb5e67405469009a7), software-verified candidate [cb07a50](https://github.com/naked-singularity/charge-05/commit/cb07a501c5e239d1a823ca9ec0b5b1bcd58fdb3b), CI49117956890 PASS. Raw files remain local. No reported hardware changes; no independent DMM/scope/temperature reference. ACS values above 2.10A extrapolated, NTC EST not junction. All timestamps in raw UTC; session names local UTC+2. No separate v5 13V long-HOLD file identified; the only long loaded run follows candidate auto→manual transition. Earlier v5 [physical reference](2026-12-13-s72-adaptive-v5-thermal-load.md) is the comparison, not matched A/B.

## Inventory

All names prefixed s72-20261213-; each of eight raw JSONL has corresponding -hold.jsonl. Auto subset 160544-779394-20261213-160550-205905-auto.jsonl (4057 frames) equals general session rows 93–4149; auto HOLD sidecar byte-identical to general HOLD; summary DONE agrees. Count once. No empty raw sessions.

| Session suffix | Frames | Duration s | Content |
|---|---:|---:|---|
|160544-779394|6419|375.812|no-load auto, READY→RUNNING→DONE, then idle|
|161200-620913|42987|2522.625|2484s idle DONE, reboot, manual 13V acquisition|
|165403-326589|6094|356.943|13V long loaded hold, removal|
|170000-315544|688|40.220|13V unloaded, long button reset|
|170040-567105|299|17.438|12V unloaded startup/reset|
|170058-057688|1690|98.920|12V startup + 3 load cycles|
|170237-063537|1621|94.489|rapid target clicks to 13V + 3 load cycles|
|170411-595438|627|36.642|reset, loaded start/reset 12V, unload|

Total 60425 distinct frame records (including 42415 idle DONE frames in 161200). FAULT NONE all, no LIMIT. One seq_gap16652 at seq0/loop1/boot true, 5.314s timestamp break from auto DONE seq48883 to manual boot; this is a reset counter discontinuity, not 16652 missing operating frames. No other gap, 40 boot frames, no in-test reboot. Median frame interval per session 58.563–58.593ms (prior v5 58.519–58.569ms), not direct MCU cycle measurement. VDD sampled 5074–5091mV, NTC EST25.215–26.077°C. Calibration identifiers unchanged.

## Autotest, no load

DONE 4057 frames, 237.525959s, 18/18 nonzero stages with HOLD, no REHOLD, I -12..12mA. 12V first HOLD times 8.307/7.965/7.732s (median7.965); v4 no-load historical median7.564s (+5.3%, not v5). Staircase 12.1–13.5V: 2.285,1.581,1.699,1.640,2.284,2.284,2.636,2.752,2.284,2.635,3.221,4.334,4.333,3.866,3.865s. Max sampled interval peak above active target +53mV (12.8V). 13.5V HOLD sampled extrema13472–13503mV, mean13483.436mV, duty2958 final. Prior v4 no-load 230.381s and peak+14mV, different conditions; no matched v5 auto data. No new loaded 13.5V qualification.

## Load cycles and comparison

REHOLD = ADJUST→first HOLD from sidecar, extrema from three frames before ADJUST through HOLD, same method as v5. Current threshold >1A identifies transitions; ACS lag and contact transients not isolated. Load segment medians 2436mA (12V) and 3045/3057/3033mA (13V); dwell not always requested 15–20s (some unloaded only 4–6s), but HOLD reached before next transition.

| Target | Cycle | connect min mV | connect REHOLD s | remove max mV | remove REHOLD s |
|---|---:|---:|---:|---:|---:|
|12V|1|11756|2.988339|12260|1.758166|
|12V|2|11735|4.160447|12258|2.109670|
|12V|3|11738|2.285072|12247|2.343681|
|13V|1|12622|4.628727|13429|3.573829|
|13V|2|12643|4.218973|13429|4.218956|
|13V|3|12641|4.863494|13429|3.515430|

12V connect/remove median2.988/2.110s vs v5 2.986/2.050s (latter accounts repeated first-removal recovery); v5 first-HOLD-only remove median1.815s. Worst sampled sag/overshoot -265/+260mV vs v5 -285/+312mV. 13V median4.629/3.574 vs4.979/3.808s (~7.0/6.1% shorter), worst -378/+429mV vs -398/+438mV. Individual worst connect 4.863 vs5.741s, removal4.219 vs4.159s. Do not claim improvement attributable to code: colder candidate (25.6°C EST vs v5 29–30°C), different duty and slightly different current, no controlled matched A/B. No major practical regression detected. 12V unloaded first HOLD8.193s (extra REHOLD1.055s), subsequent 8.251s. Long-button reset zeroes duty/target and returns IDLE. Loaded startup 12V first HOLD7.841s, I~1.146A at passive output and ~2.436A at 12V/reset; output remains energized at passive ~9.82V after reset, not physical disconnect. Startup from true supply power-on under load not demonstrated; manual setpoint startup under load demonstrated.

## Natural-temperature long HOLD

165403-326589: load present 318.4s (t10.428–328.825). Connect REHOLD5.274s, sampled min12607mV; remove REHOLD3.750s, max13447mV. Interior stable analysis t20–328.5, I>1A: 5266 frames over308.435s, HOLD100%, 0 samples outside ±45mV/±100mV, sampled interval12966–13006mV, mean12984.242mV, ACS median3045mA (mean3043.888), PWM exactly2898 throughout (70.752%), NTC25.559–25.667°C EST. First/last 10s window means: OUT12982.398→12985.165mV, ACS3054.333→3035.541mA, PWM2898→2898, EST25.645→25.559°C. Load removal plus three small unloaded REHOLD events in whole session (five total including connect/remove); do not confuse with stable loaded window. No dedicated v5 long baseline in supplied files; handoff explicitly allowed this as first next-revision regression. No artificial heat repeated.

## Disposition

Accept simplified FB as working diagnostic bench version in rev-2 after prior approved simplification and practical regression. v5 immutable baseline remains for comparisons. No need to repeat these tests solely to chase matched timing or exact centering. Missing dedicated v5 long run, different thermal/load conditions, scope peaks, exact flashed SHA, high-current/thermal/production and true loaded power-on remain limitations; no battery/inverter operation authorized. All electrical limits and profiles unchanged. Next task requires separate agreement: upper-range hardware analysis or current-first control design; 220B free main Flash (50B auto) remains a constraint. No new firmware changes in measurement/integration commit.
