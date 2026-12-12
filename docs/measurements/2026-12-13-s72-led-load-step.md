# 2026-12-13 — S72: переход нагрузки при TARGET=12V

**ОТОЗВАНО / INVALID:** пользователь подтвердил ошибочное подключение возврата нагрузки через общий минус MCU и неправильное измерение тока. Все численные выводы данного эксперимента (включая VDD coupling и расчёт PWM compensation) исключены из оснований для адаптивного FB. Сохранено только как исторический журнал ошибки. Актуальный [повторный замер](2026-12-13-s72-led-load-step-corrected.md).

Источник: пользовательский JSONL s72-20261213-011811-703341.jsonl, 430 валидных кадров, 25.218s (23:18:11.775–23:18:36.992 UTC 12.12). Все FAULT NONE, seq_gap=0, target=12000, ADC_CALIBRATED=true, median frame interval 58.782ms. Лог обработан локально, в Git не сохраняется. По контексту s72-uart Auto v4, R0=10k, Rlim=2.2k, ADC 6.8k/2.2k; точный SHA HEX не подтверждён. LED 12V, тип/мощность неизвестны; пользователь сообщил 4.6–4.7 на диапазоне DMM 200m, предполагаем mA (0.055–0.056W@12V), схема включения амперметра и точное время переключения нагрузки не подтверждены. Это тест HOLD/load step, не idle→target. События нагрузки inferred by VOUT/VDD transitions, не непосредственно записанные.

| t от начала, s | OUT, mV | PWM counts | VDD, mV | Событие |
|---:|---:|---:|---:|---|
|0|11997|2688|5080|HOLD|
|4.172|11997|2688|5080|последний кадр до просадки|
|4.231|11670|2692|5040|ADJUST|
|4.348|11554|2692|5040|минимум|
|8.230|11979|2726|5030–5040 (диапазон HOLD)|первый HOLD|
|13.874|12003|2729|5030–5040|повторный HOLD|
|16.342|11959|2729|5030|до подъёма|
|16.401|12024|2729|5036|interval max=12215|
|16.460|12499|2725|5079|ADJUST|
|16.695|12611|2721|5080|максимум|
|20.694|12018|2688|5075–5080 (диапазон фазы)|HOLD|
|25.218|11997|2688|5080|финал|

Исходный HOLD OUT 11986–11997mV, PWM 2688 (65.625%), VDD 5075–5080mV. В фазе предполагаемой нагрузки HOLD/коррекции VDD 5030–5040mV, mean 5036.91mV; PWM до 2729 (66.626%), VGS до 1641mV. После перехода VDD 5074–5080mV, PWM 2688, OUT 11984–12018mV. Минимум/максимум ADC interval 11554/12611mV, −446/+611mV относительно цели. Первый HOLD через 3.9996s после первого ADJUST, после подъёма через 4.234s. Эти ADC extrema не осциллограф.

VDD change ~43mV коррелирует с нагрузкой. При фиксированном PWM ideal gate average scales with VDD; normalize duty: 2688*5080/5037≈2711 counts, ~23 из наблюдаемых 41 counts could be explained by supply compensation under ideal assumptions. Остальное не идентифицировано; ADC INTREF estimate itself may contain measurement noise/ground error, VGS/ADJ alternate and lag. При 4.7mA столь значительное изменение VDD/OUT требует проверки питания/RET/амперметра и поведения LRS в очень лёгком режиме. Не считать причинность или ток доказанными. Не менять ADC coefficients, thresholds, PWM law, hardware без согласования.

Следующий тест: 470R/5W как известная резистивная нагрузка (25.5mA, 0.306W at 12V); при наличии 8×1k/0.25W параллельно (125R, 96mA, 0.144W each at 12V, проверить derating/spacing), предпочтительнее известная 0.25–1A нагрузка для последующей квалификации. Подключать/перекоммутировать при отключённом питании, либо безопасный низковольтный выключатель для load steps; отдельный предохранитель/защита проводов; без АКБ, инвертора, открытого сетевого БП. DMM current in series, correct jack and DC range; never across VOUT. Измерить DMM VDD непосредственно pin1–14, LM7805 IN–RET, OUT at PSU terminals and MCU RET reference при одинаковом wiring unloaded/loaded. Записать actual current, timestamps and JSONL. Не пытаться повторить step с LED, если допустимое напряжение неизвестно или менее observed 12.611V. Сначала проверить причину VDD correlation, затем согласовать VDD-normalized adaptive FB и раздельные ограничения rising/falling response. Existing software fault remains independent, PWM=0 не отключает БП. Full load, temperature, transient/scope qualification pending.
