# 2026-12-13 — S72: два перехода с LED нагрузкой

Источник: s72-20261213-013626-544415.jsonl, локальный разбор 2295 JSONL кадров, 134.707521s, 12.12 23:36:26.579166–23:38:41.286687 UTC. Median frame interval 58.787ms; seq_gap sum=0, boot flags=0, all FAULT NONE, ADC_CALIBRATED=true. По контексту s72-uart Auto v4, R0=10k, исправленный RET; точный SHA HEX и температура не подтверждены. Пользователь провёл два перехода, возможен дребезг при исходном подключении нагрузки. Рабочая оценка LED 450mA по DMM при 12V (~5.4W); дешёвый амперметр 0.37/0.40A исключён из количественных расчётов по указанию пользователя. Точность DMM, ток при 9.9V и разрешение дешёвого прибора не установлены. События подключения LED отдельно не маркированы; не считать дребезг доказанным. Предыдущий ошибочный RET эксперимент остаётся INVALID.

| Параметр | Проход 1 | Проход 2 |
|---|---:|---:|
| TOUCH_SHORT t,s |25.007746|79.958525|
| First HOLD t,s |59.793010|114.986810|
| Rise duration,s |34.785264|35.028285|
| HOLD duration before long reset,s |15.781734|6.909923|
| VOUT at command,mV |9901|9901|
| First HOLD VOUT,mV |11978|11997|
| HOLD frame mean/min/max,mV |11966.08/11952/11978|11976.82/11970/11997|
| HOLD interval extrema,mV |11944/11990|11965/12000|
| PWM counts in HOLD |2689|2690|
| VGS mean in HOLD,mV |1628.89|1628.97|
| ADJ mean in HOLD,mV |572.77|570.54|
| Ramp interval max,mV |11996|12008|
| Long reset t,s |75.574744|121.896733|
| Next frame OUT,mV |9911|9910|
| Reset first-second interval min,mV |9807|9795|

First reset frame already OUT~10.74V, next frame ~9.91V after ~59ms, following ~9.90V; host timestamps and event frame cannot prove exact physical command-to-settling time. Gate diagnostics lag/alternate, not synchronous. Full record VDD 5070–5085mV; ADC interval extrema 9795–12008mV. No faults, no reported gaps or boots. No scope; short transient extrema may be missed. No independent DMM OUT in this run.

Representative ramp pairs (not settled static map): both at ~50.024% after 7.74s, 9.910/9.907V; at ~59.424% after 17.62s, 10.167V both; ~63.037% after 26.32s, 10.808/10.805V; ~65.088% after 31.26s, 11.609/11.612V. Compared with previous unloaded repeat (34.331s first HOLD, 35.977s second HOLD, 2685 counts final), loaded runs closely repeat; 0.243s duration difference, one PWM count. Current ramp timing fixed empirical steps remains bottleneck. No evidence for changing RC/ADC or hysteresis from these tests. Loaded HOLD and loaded reset established for this one light nonlinear load, not temperature/full-load/upper-target qualification.

## Next stage — proposal, not accepted

Sufficient baseline for discussion of adaptive FB. Keep existing protections, calibration, current hardware, 12–13.5V bench targets, HOLD hysteresis and 12-bit PWM. Prioritize bounded fast approach through confirmed low-response region, then local positive slope estimate only with adequate settling, noise rejection and bounded step; near-target small steps, no direct jump to observed 65.65%. Optional VDD-normalized command with filtered/bounded changes, no assumption that invalid RET data demonstrate need. RAM-only learned points initially; don't infer current or thermal drift without data. No PID/float/new env. Goal ~5–10s initial approach is hypothesis, benchmark against 34–35s; no worsened sampled peaks, fault logic independent. Before adopting verify with host model and AVR build, controlled cold/warm, known loads, DMM and upper range, reset/5V loss, independent protections; no battery/inverter. No firmware or ADR changes in this commit, raw log not committed.
