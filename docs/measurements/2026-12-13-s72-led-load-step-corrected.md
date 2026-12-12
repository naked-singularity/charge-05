# 2026-12-13 — S72: повторный LED load-step с исправленным возвратом тока

Пользователь отозвал предыдущий эксперимент: нагрузка подключалась к общему минусу с MCU, ток измерялся неправильно. [Предыдущий протокол](2026-12-13-s72-led-load-step.md) недействителен для выводов о FB, VDD и расчётов адаптивного алгоритма. Предполагаемое падение на общем проводе RET правдоподобно, но не измерено напрямую.

Новый файл s72-20261213-013058-399596.jsonl: локально обработаны 466 JSONL frames, 27.318558s, median interval 58.751ms, последовательность непрерывна, seq_gap=0, все HOLD, FAULT NONE, target=12000mV, PWM=2689 counts (65.6494%). По контексту основной s72-uart, R0=10k; точный SHA HEX не подтверждён. Пользователь сообщил измеренный ток 450mA DMM, 370mA дешёвым амперметром в разрыве минусовой клеммы PSU. Точность приборов и равенство условий/путей тока неизвестны; 0.37–0.45A — диапазон показаний, не гарантированный интервал истинного тока. Мощность при 12V приблизительно 4.44–5.40W. Тип/паспорт LED не установлен. Моменты подключения/отключения inferred from VOUT, не отмечены отдельно в логах: 14.510s и 21.326–21.384s.

| Фаза (окно t) | N | OUT mean/min/max mV | VDD mean/min/max mV | VGS mean mV | ADJ mean mV |
|---|---:|---|---|---:|---:|
| Before t<14 |239|12036.56/12021/12038|5079.36/5073/5080|1628.74|576.36|
| Load t=15–21 |102|11977.14/11964/11984|5079.00/5073/5080|1628.55|570.27|
| After t>23 |74|12034.78/12021/12038|5078.59/5073/5080|1628.19|576.24|

Full log ADC interval extrema 11964–12038mV; VDD 5072–5080mV. PWM unchanged, no events. Before→load mean drop 59.42mV (~0.49%); relative to target extrema −36/+38mV, inside existing HOLD ±45mV. No sampled overshoot outside that window. VDD mean difference −0.36mV, no sustained supply sag. VOUT changed by first post-step frame, but timing from receiver and interval ADC extrema do not prove exact settling or absence of sub-sample spikes. No simultaneous independent DMM VOUT during step, temperature and true current unknown. Fixed PWM and stable output demonstrate satisfactory light-load behavior for this test, not full-load qualification.

## Implications

Retain VDD normalization as a design option for varying supply, not a demonstrated fix for the invalid experiment. No evidence here requiring faster downward regulation or tighter HOLD hysteresis. Main observed remaining performance problem is slow startup/ramp from valid earlier repeat experiment. Keep power current out of sensor return: connect load return directly to PSU V− separately from MCU/FB RET; preserve common reference at designated star point. If current meter is in common negative, ensure it does not introduce shared voltage drop or bypass via another grounded connection (UART/USB); compare both meters under same conditions in load branch, suitable DC current range/fused input, not across output. Do not assume DMM more accurate without specification/check; 450mA vs 370mA difference 80mA. No need to repeat invalid setup.

Suitable light-load evidence for discussing next adaptive FB stage; still need loaded idle→12V and reset/repeat, known load/temp and higher-voltage/full-load tests before qualification. For LED use only within documented rating; no battery/inverter. No changes to firmware, thresholds, calibration, hardware contract or ADR. Raw logs not committed.

Уточнение пользователя после двух loaded ramp: принимать 450mA при 12V как рабочую оценку по мультиметру; дешёвый амперметр 0.37/0.40A не использовать. Его разрешение и точность не установлены. [Два перехода](2026-12-13-s72-led-loaded-ramp.md).
