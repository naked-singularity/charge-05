# 2026-12-13 — Adaptive v3, первые два полных автотеста

Источник: s72-20261213-090711-237588-test-20261213-090714-286633.jsonl (первый, без нагрузки) и s72-20261213-091137-309671-test-20261213-091230-393942.jsonl (второй, под нагрузкой) по сообщению пользователя. Ток во втором тесте отдельно не указан; прежний контекст 450mA@12V, не считать ток во всём диапазоне измеренным. Flashed SHA не указан; 4 settled samples, 15-loop cadence и TEST_START/END согласуются с Adaptive v3, ceiling 13500. Стенд R0=10k/Rlim=2.2k, current capacitors по предыдущей записи; изменений пользователь не сообщил. Raw logs не коммитятся.

| Parameter | No load | Load |
|---|---:|---:|
| UTC start | 07:07:14.244978 | 07:12:30.352416 |
| Duration s | 234.405436 | 254.157247 |
| Frames | 3997 | 4333 |
| Median frame spacing ms | 58.670 | 58.676 |
| VDD mV | 5091–5098 | 5087–5096 |
| FAULT/gap/boot | 0/0/0 | 0/0/0 |
| HOLD frames | 2808 | 2808 |
| First/final events | TOUCH_SHORT + TEST_START / TEST_END | TOUCH_LONG + TEST_START / TEST_END |
| Final state | DONE, target=0, PWM=0, OUT=9962mV | DONE, target=0, PWM=0, OUT=9942mV |

Both reports contain exactly one TEST_START/END, 3 ramps to 12V, 15 incremental target transitions, 3 IDLE stages. Every stage reaches HOLD, 156 HOLD frames per stage (~9.09s from first to last received HOLD, ~9.15s to next target), no REHOLD. Separate JSONL capture and repeat via long press physically confirmed; summary JSON/hold sidecar not supplied, no direct check of those files. ADC_CALIBRATED true throughout, settled=4 in all HOLD frames. Source timestamps, not hardware timestamp.

| Target V | Time to first HOLD, no load s | Load s | HOLD median duty no load / load |
|---:|---:|---:|---:|
|12.0 ramp 1|9.475|9.310|2680/2684|
|12.0 ramp 2|8.981|8.980|2680/2684|
|12.0 ramp 3|8.805|8.982|2680/2684|
|12.1|1.761|1.761|2686/2690|
|12.2|1.760|1.585|2693/2696|
|12.3|1.585|1.761|2699/2703|
|12.4|1.761|1.761|2706/2709|
|12.5|1.761|1.585|2712/2715|
|12.6|1.761|1.761|2718/2722|
|12.7|1.760|1.761|2724/2728|
|12.8|1.761|1.761|2730/2734|
|12.9|1.761|1.761|2736/2741|
|13.0|1.760|2.465|2743/2750|
|13.1|2.465|2.465|2752/2761|
|13.2|2.112|3.169|2761/2775|
|13.3|3.874|4.754|2779/2809|
|13.4|5.105|4.050|2811/2885|
|13.5|4.049|22.364|2891/3485|

12V median 8.981/8.982s vs v2 11.764/11.058s (v2 load single ramp, manual; v3 automatic). Reduction 23.7%/18.8%. 12V aggregate HOLD interval extrema 11980–12018 /11983–12013mV. No-load max target-stage 12V peak 12018, load 12013. 13.5V HOLD mean 13475.94/13464.74mV, extrema 13471–13484 /13455–13491mV. Loaded duty 3485/4096=85.08%, no LIMIT; v2 125.253s, v3 22.364s (5.60x speed, different runs); no load 9.171→4.049s. Still near lower hysteresis boundary, not exact 13.5V; independent DMM not supplied. No evidence of hard full-duty ceiling in these tests. Peak overshoot relative to active target from sampled intervals 22mV in both (12.6/12.7 no load;12.7 loaded), exclude target=0/reset. No qualification of transient ripple, load step/removal, temperature, heavy load, independent protection.

Decision: user wants 13.5V default on future tests, with ability to reduce to 12V on load change. Update config and CI default artifact, not controller, limits or hardware. Existing v3 timings remain; variable 10–20-loop interval remains proposal. Further testing with confirmed rated load and scope/DMM. No battery/inverter.