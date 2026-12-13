# 2026-12-13 — Adaptive v4, два автотеста

Источник — два raw JSONL + summary.json, старый формат имен: s72-20261213-094212-354086-test-20261213-094215-964048 и s72-20261213-095104-215723-test-20261213-095106-361606. Предполагается по прежнему порядку: первый no-load, второй loaded (ранее 450mA@12V; ток в этих логах не измерен, рейтинг/фактическая нагрузка не подтверждены заново). Flashed SHA не указан; интервалы команд согласуются с Adaptive v4. Стендовые условия ранее R0=10k, Rlim=2.2k, gate RC 10k/10k/10uF; изменений не сообщено. Raw logs не коммитятся.

| Показатель | Первый | Второй |
|---|---:|---:|
| UTC start | 07:42:15.929762 | 07:51:06.327911 |
| Duration s | 230.381205 | 255.834928 |
| Frames | 3930 | 4362 |
| Median frame spacing ms | 58.639 | 58.667 |
| VDD mV min/max | 5089–5093 | 5082–5091 |
| FAULT / seq_gap | 0 / 0 | 0 / 0 |
| TEST_START/TEST_END | present / present | present / present |
| Result | DONE | DONE |
| Completed nonzero target stages | 18/18 | 18/18 |

Both summary.json frame counts/timestamps agree. Every run starts TOUCH_SHORT + TEST_START and ends TEST_END. Both successful standalone captures. No long-button restart evidenced by these two files. First 12V median 7.564s vs 8.981s v3 (-15.8%), second 7.559 vs 8.982 (-15.8%). Timestamp-to-first-HOLD, not exact instruction time. 13.5V first 3.460 vs v3 4.049s (-14.5%), second 20.592 vs22.364s (-7.9%). Complete loaded run actually ~1.7s longer than v3 because of extra HOLD dwell after reacquisition and several slower steps.

| Target V | First time to HOLD s | Second s | Last HOLD PWM first/second |
|---:|---:|---:|---:|
|12.0 ramp1|7.376|7.559|2681/2686|
|12.0 ramp2|7.565|7.512|2681/2685|
|12.0 ramp3|7.564|7.630|2681/2685|
|12.1|2.228|1.702|2688/2691|
|12.2|1.818|1.995|2694/2698|
|12.3|1.642|2.054|2700/2705|
|12.4|2.228|1.643|2707/2710|
|12.5|1.700|2.053|2712/2717|
|12.6|2.287|2.288|2719/2723|
|12.7|1.701|3.051|2724/2729|
|12.8|1.701|1.819|2730/2735|
|12.9|1.994|1.819|2737/2742|
|13.0|2.463|2.229|2744/2751|
|13.1|1.936|2.640|2752/2762|
|13.2|2.698|3.167|2762/2777|
|13.3|3.167|3.696|2779/2809|
|13.4|4.809|3.520|2811/2893|
|13.5|3.460|20.592|2895/3670|

12V aggregate HOLD extrema 11970–12003 /11971–12008mV. 13.5V HOLD mean 13478.77/13468.74, extrema 13476–13481/13455–13479mV. Loaded first HOLD at duty3669, 102 frames; then ADJUST 13 frames, duty3670, reacquisition ~0.763s from first ADJUST to next HOLD (13 frame intervals). Final HOLD156 frames, rest stages all156. Upper duty3670/4096=89.60%; no saturation, no guarantee of full 13.5V at other loads. Sampled peak above active target from interval_max_mv (exclude IDLE): 14/11mV (vs v3 22/22mV). No-load 0 reholds, load 1; within hysteresis boundary, not exact target. Counts of intervals between observed PWM changes at same nonzero target: 10 loops 97/247, 15 loops100/90, 20 loops42/54; additional longer intervals, initial phase alignment and telemetry coalescing. These are observed command intervals, not all control decisions.

Adaptive v4 improves ramp time but not every stage; compare full sequence time/peaks, not just 12V median. VDD values are ADC estimates, not scope evidence. No new controller changes. High load, temperature, load removal, scope, independent protections and exact flashed image remain open; no battery/inverter. Keep v4 for further controlled tests.
