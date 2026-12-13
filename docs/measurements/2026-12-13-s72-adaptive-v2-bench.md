# 2026-12-13 — Adaptive v2: стенд, интервалы PWM и верхняя зона

Источник: s72-20261213-084423-988497.jsonl и s72-20261213-084902-425391.jsonl, оба -hold.jsonl. Первый без нагрузки, второй прежняя нагрузка 450mA при 12V по сообщению пользователя. Ток при других напряжениях, рейтинг нагрузки, DMM и температура не подтверждены. По контексту Adaptive v2, текущие конденсаторы LM7805 IN 22uF electrolytic, OUT 10uF low ESR polymer, ATtiny VDD 330nF ceramic. Точный SHA прошитого HEX не указан. В логах ручные TOUCH_SHORT/TOUCH_LONG, нет TEST_START/END/test_state; не считать аппаратной проверкой автоматического режима. Raw JSONL не коммитится.

| Параметр | Без нагрузки | 450mA@12V |
|---|---:|---:|
| Frames | 4022 | 4261 |
| Длительность, s | 235.840 | 250.186 |
| UTC start | 06:44:24.045567 | 06:49:02.488753 |
| Median frame interval, ms | 58.845 | 58.858 |
| VDD, mV | 5089–5095 | 5089–5096 |
| Interval VOUT min/max, mV | 9767–13500 | 9693–13489 |
| FAULT/gap/boot | 0/0/0 | 0/0/0 |
| HOLD frames | 1923 | 1070 |
| Long reset events | 5 | 1 |

12V: five no-load first HOLD 11.764034/11.740815/12.235388/11.751377/11.764782s, median 11.764034s; one loaded 11.058406s. No slow 24.93s case in these five. 12V HOLD mean 11978.66/11982.87mV; interval extrema 11963–11998/11979–11989mV; median PWM 2678.5/2682 counts. Full target interval peak 12003/11997mV. Compare v1 no-load/loaded HOLD PP 78/43mV vs 35/10mV here, different sample counts and conditions; VDD total range 7mV vs 14mV v1. Cannot attribute improvements solely to capacitors, or infer high-frequency ripple. UART samples not scope.

| Target V | No load HOLD s | Load HOLD s |
|---:|---:|---:|
|12.1|2.096|1.872|
|12.2|1.849|2.107|
|12.3|2.096|1.860|
|12.4|1.849|1.861|
|12.5|1.849|1.872|
|12.6|1.872|1.873|
|12.7|1.872|1.873|
|12.8|1.872|2.084|
|12.9|1.872|2.108|
|13.0|2.108|2.555|
|13.1|2.579|3.050|
|13.2|3.273|3.509|
|13.3|4.228|7.052|
|13.4|7.288|9.877|
|13.5|9.171|125.253|

13.5V no-load HOLD mean 13475.96mV, PWM2891, interval extrema 13472–13485mV; target segment peak13500mV. Loaded HOLD mean13473.90mV, PWM3555 (~86.79%), interval extrema13458–13479mV; target segment peak13489mV. v2 reached lower edge of HOLD, not nominal 13.500V (hysteresis allows retention below entry); hardware max not reached, so no new evidence about full-duty ceiling. Earlier v1 13.449V@4096 is different run and not contradicted as a measurement.

Loaded target 13.5: t0 13376mV/2882; t5s 13417/2994; t10s 13458/3148; t60s 13458/3360; t80s 13468/3445; t120s 13477/3546; t125s 13479/3555 (still ADJUST), then HOLD. Steps +1 count 409 times, +2 8 times, +4 2, +8 30. Inferred cause: upper probe requires error>EXIT_MV (45mV); at 13458 error=42mV, but acquisition requires <=ENTER_MV (25mV). Thus boost resets and cap=1, most remaining time spent in 26–45mV gap. Actual internal state not transmitted. Propose separate bounded low-response recovery within acquisition band gap, only if not HOLD and positive error, use small cap (2–4) after qualified accumulated response, cancel on response/instability; preserve HOLD hysteresis and fault thresholds. Do not automatically reuse boost on load change or force near saturation.

## Reanalysis of settled response timing

Parse raw records in order; select positive PWM changes with unchanged target and exact loop delta 5,10,15,20 (modulo 65536), same commanded duty at 5/10/15, same target at 20. At 20 may already report next duty, VOUT sampled before next command. Compare absolute VOUT differences at +5/+10/+15 relative to +20; first event frame is pre-command measured voltage. 378 no-load +632 loaded =1010 selected steps; excludes unmatched samples, non-positive changes, target changes. This is comparison to late sample, not true equilibrium, not time-domain identification. Typical loop ~11.77ms from 5-loop frame cadence, actual events/ADC timestamps imperfect. No scope.

| Region by pre-command VOUT | n no-load / loaded | Median abs residual at +5 / +10 / +15, mV no-load | Loaded | Max at +10 / +15 combined, mV | >30mV at +10 / +15 combined |
|---|---:|---|---|---|---|
| <10V |141/29|7/7/5|3/2/2|20/19|0/0|
|10–11.7V|48/9|74.5/34/4.5|71/25/6|73/27|30/0|
|11.7–13V|97/61|14/0/4|11/0/5|19/21|0/0|
|>=13V|92/533|0/0/1|0/0/0|23/21|0/0|

Median duty step 82/48/1/1 counts for these regions. At 10–11.7V 30/57 exceed 30mV at +10 vs +20; none exceed 30mV at +15 vs +20 across all 1010 selected. Quiet windows do not establish true settling, and low residual on small steps does not prove response to larger steps. RC nominal tau=50ms: 10 loops~118ms (~90.5% ideal gate step), 15~176ms (~97.0%), 20~235ms (~99.1%). Actual PSU dynamics, temperature/load variation and overshoot open.

Proposal (not implemented): first test 15-loop (~176ms) control interval, retain 5-loop late comparison, ADC/fault every fast loop. Preserve minimum physical HOLD acquisition/automatic dwell/timeouts by independent fast-loop counters or equivalent scaling; do not accelerate qualification automatically. Estimate 25% shorter interval or 1.33x command cadence, not guaranteed 25% shorter HOLD. Then consider adaptive wait 10–20 loops only using observed quiet history, previous command size/response, and conservative fallback in steep region (20 loops); avoid 10 loops globally. Test first on 12V, cold/warm and load, then qualified higher targets. Preserve exact duty cap/ADC/fault; compare overshoot/peak/REHOLD and failure, not only speed. Correct upper 26–45mV gap separately for attribution. No hardware/code change in measurement commit.
