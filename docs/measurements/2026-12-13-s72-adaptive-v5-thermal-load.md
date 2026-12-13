# 13.12.2026 — Adaptive v5: нагрев S72 и нагрузочные переходы

User confirms v5 installed, NTC connected, tests in order thermal / 12V ~2.45A / 13V same load. User requests use ACS712 current going forward, earlier DMM values 2.25/2.8A preserved as historical, not retroactively corrected. Exact flashed SHA not independently read; v5 inferred from user confirmation and NTC fields. Source JSONL + matching -hold.jsonl: s72-20261213-150059-955545, s72-20261213-151440-643987, s72-20261213-151517-875833. No raw logs in Git. Source timestamps UTC, times relative first frame. Calibrated ACS712 estimates above 2.10A extrapolated, no DMM reference supplied for these tests; NTC estimated case temperature B4050, not junction or calibrated thermometer. Heating start/stop times and exact spatial heating not marked. Regulator active throughout; not fixed-duty characterization.

| Run | Frames | duration s | median frame ms | VDD mV | faults/gaps after first frame | temp EST °C |
|---|---:|---:|---:|---|---|---|
| thermal |12963|758.491446|58.519|5070–5087|0/0|27.644–54.594|
| 12V |636|37.177706|58.546|5080–5083|0/0|29.860–30.017|
| 13V |1057|61.417071|58.5685|5080–5083|0/0|29.323–29.950|

Thermal starts at seq0 loop1 boot (40 boot frames; first seq_gap62377 is pre-session counter discontinuity, not loss during test); 41 null temp, no later boot. Other runs no boot. Total14656 frames, no LIMIT. No changes to firmware or calibration. Sampled interval extrema, not scope peaks.

## Thermal

12V button at t8.179, first HOLD after8.261728s. Load first observed t44.354117, remains connected through end (warm zero NOT captured). For loaded samples t>47s, I>1A (12160 frames): HOLD81.39%, interval OUT11735–12131mV, 4.33% sampled OUT outside ±45mV and 0.288% outside ±100mV. Earliest load sag outside selected window excluded. 96 REHOLD reports across session (incl load connection), median1.286791s, max5.158683s. Peak T54.594 at t353.459198, OUT11993mV, PWM2643, I2436mA. Baseline loaded PWM2692, minimum2606 (-86 counts, -2.10 percentage points duty), end2686. Temp/PWM nonmonotonic with lag and heating/cooling conditions, no unique slope or fixed-duty voltage coefficient can be inferred.

| Window s | mean T °C | mean I mA | mean OUT mV | interval min/max mV | mean PWM | HOLD % | REHOLD starts |
|---|---:|---:|---:|---|---:|---:|---:|
|50–60|27.81|2436|11976.6|11961/11977|2692.0|100|0|
|135–175|29.33|2429|11961.4|11942/12002|2682.6|94.7|2|
|240–270|41.59|2447|11983.5|11937/12057|2628.2|63.9|5|
|270–300|44.91|2458|12002.0|11937/12060|2615.4|68.6|6|
|340–360|53.30|2451|12000.3|11934/12057|2643.5|70.8|5|
|360–420|52.13|2453|12002.3|11911/12098|2628.6|42.5|23|
|420–450|48.66|2456|12005.6|11894/12078|2619.7|85.0|3|
|480–510|39.79|2435|11973.3|11895/12018|2633.9|79.6|6|
|600–630|32.78|2434|11965.8|11939/12002|2665.7|84.6|4|
|730–end|30.74|2434|11965.5|11937/12002|2685.3|95.3|1|

Strong temperature-correlated actuator drift, feedback corrects. At hot window 360–420s many reacquisitions (23 in 60s) with almost unchanged measured current and mean OUT near target. Possible thermal gradients/lag, variable air flow, PSU/ADC drift; cannot isolate S72 coefficient. No explicit temperature feedforward or HOLD hysteresis change recommended from one run. No temperature limit validation. Need no repeat immediately; if isolating actuator later use controlled independent temp/reference voltage, fixed load, gentle equilibrium approach and safe bounded diagnostic design only after approval.

## Load steps

Extrema over three frames before ADJUST through first following HOLD, consistent v4 method; REHOLD ADJUST→HOLD, not actual switch-to-HOLD. Current lag vs OUT, brief irregular contacts possible, not established. 12V file starts loaded, missing first connect. Five current transitions above/below1A. Loaded segment medians 2436mA; 13V three loaded medians2985/2997/3003mA. 12V first remove at6.731s, first HOLD8.020, extra REHOLD8.898–10.303 (final recovery3.572s since first observed disconnect). First next connect starts ADJUST10.654 before current threshold10.830; extra pre-removal correction32.258–33.020. Short dwell times (not proposed20s) and not strict matched A/B.

| V | cycle | connect min mV | connect REHOLD s | remove max mV | remove REHOLD s | PWM before connect → loaded → unloaded at first HOLD |
|---|---|---|---|---|---|---|
|12|1|not recorded|—|12304|1.288188*|—→2690→2674|
|12|2|11715|2.517557|12312|1.814894|2670→2689→2669|
|12|3|11756|3.455310|12239|2.050043|2669→2686→2671|
|13|1|12602|5.740766|13429|4.158835|2732→2850→2735|
|13|2|12622|4.978888|13438|3.807877|2735→2853→2736|
|13|3|12622|4.569657|13429|3.748945|2736→2849→2737|

*Final first-removal recovery3.572s (see above). 12V two connect median2.986s vs v4 2.933s; first-HOLD remove median1.815s vs2.288s but accounting repeated recovery median2.050s, not claim general gain. Worst sampled sag−285 vs−240mV, overshoot+312 vs+225mV. 13V median connect4.978888 vs8.684s (−42.66%), remove3.807877 vs4.224s (−9.85%); worst sag−398 vs−330mV, overshoot+438 vs+377mV. 13V loaded duty increment 113–118 vs previous 67–68 counts; different initial actuator/load/temperature conditions and unobserved v4 current waveform, not strict controlled A/B. First 13V HOLD after final button2.847116s, not full ramp from zero. User requested ACS values as reference henceforth; maintain old reported DMM as such. Near 13.5V max command, further loaded tests require rated load and margin; scope and higher current/thermal safety qualification still open.

## Conclusions

v5 partial physical qualification, temperature telemetry functional, regulation at 12V under thermal disturbance and 12/13V load steps demonstrated. No FAULT/LIMIT; no guarantee of safe fast peaks. Improved 13V load recovery but larger observed excursions, no evidence to justify temperature compensation, tighter hysteresis or global faster cadence. Recommend retain v5, next minimal test 13V stable rated load 5–10min at natural temperature, then review controller/Flash before charging algorithm, high current tests separate after safe setup. Further design changes require agreement. CI 49110637505 PASS (final integrated host beta correction). No firmware changes in this measurement commit.

## Уточнение пользователя после тестов

S72 heating is abnormal, managed whole-device fan intended; do not treat measured 54.6°C EST as normal operation or approved limit. User agrees simplification without significant performance loss and prioritizes current regulation. No additional measurements or changed coefficients. [Plan](../rev.2/bench-handoff.md).
