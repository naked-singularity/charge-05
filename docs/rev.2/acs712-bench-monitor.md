# ACS712-20A на стенде S72, мониторинг и графики

[ADR-0042](../decisions/0042-s72-acs712-diagnostic.md), пользователь подтвердил диапазон 20A. Измерительный канал только для наблюдения. Adaptive v4, электрические ограничения, RC, default 13.5V, ADC_CALIBRATED и профили не изменены. Без АКБ/инвертора.

## Подключение

ATtiny404 SOIC-14, вид сверху, нумерация от метки против часовой стрелки. PB0=pin9/AIN11 (по последнему указанию пользователя; ранее PA7), VDD pin1, GND pin14. PA7=pin5/AIN7 и PA6=pin4/AIN6 свободны; PB1=pin8/AIN10 не назначен в прошивке. PB0/PB1 остаются резервом I2C в production, ADR-0021; изменение стенда не переносится автоматически на основную плату. PA0 pin10 UPDI, PB3 pin6 PWM, PB2 pin7 UART, PA1 pin11 VOUT, PA2 pin12 LED, PA3 pin13 button, PA4 pin2 VGS; прежний PA5 pin3 ADJ не читается. [Microchip datasheet](https://ww1.microchip.com/downloads/en/DeviceDoc/50002687A.pdf).
- Общие LM7805 5V и RET для датчика и MCU, 100nF bypass у датчика, OUT → 1k → PB0 (ножка 9), 100nF PB0→RET; проверить наличие/номинал FILTER capacitor на модуле (ADR-0022). Не подавать OUT при обесточенном MCU. Установить и проверить при снятом питании.
- IP+ к PSU+, IP− к плюсу нагрузки, минус нагрузки к RET. Не проводить силовой ток через breadboard; rated wires, terminals, fuse, independent limit. 20A маркировка IC не гарантирует 20A клемм/модуля. Нагрузка только с безопасным теплоотводом.
- Не подключённый OUT плавает; номинальное показание не подтверждает наличие датчика.

## Телеметрия и калибровка

Четыре 10-bit ADC conversion sum 0..4092, чередуется с VGS каждые пять fast loops; новая выборка тока каждые десять (~117ms based on v4; actual timing open), последнее значение повторяется между кадрами. Используется общий ADC mux/discard/restore; прежняя ADJ выборка заменена, не добавляется новый цикл. Restore fault retains existing ADC fault policy. No ADC feedback from I, no OCP change.
Wire v2 A5 5B/32B: byte30 bit3 (0x08) indicates offset16 LE u16 raw ACS sum; sentinel 65535. CRC unchanged, cal bit0 still voltage, auto bits1–2/7 unchanged. Old v2/v1 interpreted as ADJ by new decoder; old decoder must be upgraded before using new firmware (would label ACS as ADJ mV).
New JSONL keys current_adc_sum, current_ma (signed nominal), power_mw (VOUT*I; estimated, not simultaneous), current_calibrated=false (null for old frames); adj_mv=null in new variant. Nominal formula I_mA=(sum4−2046)*50000/4092, 100mV/A at5V, common ratiometric reference. ADC raw rail/sentinel and boot/fault yield null current/power. Fault raw may be last retained, no live I. Offset, sensitivity, actual module, noise/temperature unknown. [Allegro ACS712](https://www.allegromicro.com/en/products/sense/current-sensor-ics/integrated-current-sensors/acs712).
First record zero-current stable 10–20s (no load, sensor powered), then known DMM 2.25A or 3.1A stable segment 10–20s; ideally additional current point. Record DMM and temperatures, compute zero as mean raw sum4 and counts/A slope from actual paired means. No auto zero unless physically known zero current. Do not tune gains by matching MAXHOME nominal correction. Until calibration display EST, cannot use for protection. No current calibration values assumed yet.

## Обновление и запуск

From root, pull rev-2. Upgrade decoder on existing axon before reconnecting the new firmware:

    scp monitor/opi/uart_decode.py axon:/tmp/charge05-uart-decode.py
    ssh -t axon 'sudo install -m 0644 /tmp/charge05-uart-decode.py /usr/local/lib/charge05-fb-monitor/uart_decode.py && sudo systemctl restart charge05-fb-monitor.service'

No overlay or UART0/service config change. Disconnect direct PB2→OPI signal before UPDI, upload s72-uart, reconnect safely. See [UART](fb-bench-uart.md). Unified Qt monitor is default, same entrypoint and session/report format. CURRENT/POWER show EST, CONTROL shows ACS_SUM instead of ADJ, rolling I. Launch (local venv and SSH auto):

    ./monitor/run

Existing --graphs invocation still works (same one window); --terminal is stdlib text fallback. Qt window: left values/control/rolling; right 2×2 OUT/TARGET+extrema, I, P, PWM; bottom scrollable event log, footer session and report/counters. Resize splitters, 15/30/60/120/300s view, Follow and EMA toggles; P pause display (recording continues), S snapshots, Q close/finalize. Open session folder button. Source timestamp/sequence gaps break plots. EMA tau0.18s, raw and extrema preserved. Graphs operate on same validated samples in memory even --no-log, no second TCP connection or file-tail process. For saved logs only, uart_graphs.py <path> remains available. GUI view not safety protection. 
CI [49093053686](https://github.com/naked-singularity/charge-05/actions/runs/49093053686) PASS (25 Python tests incl current extension, graph series/smoothing/gaps, partial writes, launch; C host and AVR builds). Flash manual3896/4096 B, auto12/13.5 4046/4096 B, CAL LOCK2488B, static SRAM70/71B. No real Qt window/GPU/Wayland smoke test in this CI; actual sensor, timing, stack and physical calibration pending.

13.12: перенос ACS712 с PA7 (5) на PB0 (9/AIN11). Если decoder уже обновлён для ACS712, повторное обновление axon или TUI не требуется: wire contract тот же. CI 49095198220 PASS (3898/4048 B Flash).

13.12: one Qt window supersedes original dual-window design; firmware and bridge unchanged. See [monitor](fb-bench-platformio-monitor.md).

Current layout: `monitor/` and CLI `./monitor/run`. New session closes reports, clears history/counters and rotates recording without disconnecting. `--no-tunnel` if existing SSH tunnel. No new decoder update needed after relocation.

13.12: [first ACS712 logs](../measurements/2026-12-13-s72-acs712-first-loads.md) quantify nominal zero offset, noise, and offline EMA. Simultaneous DMM reference pending; no accepted calibration or filter change yet.

## Минимальная квалификация (по запросу пользователя 13.12)

Цель стенда: практическая точность порядка ±0.1A, не метрологическая аттестация. Предложенные критерии, не production thresholds. Пользователь предпочитает номиналы в uF. Внешний RC: 1k от OUT, 2.2uF (225) на PB0 (SOIC14 pin9) к RET, прежние 0.1uF (104) можно оставить параллельно. Модульный FILTER не переделывать. Фактическую установку подтвердить. По фото выводы FILTER/OUT выглядят раздельными, номинал SMD неизвестен.

12V, прогрев 2–3min; одна сессия, устойчивые участки по 30s: zero (гарантированно нет IP current), ~2.25A (gain), ~0.45A (independent check), ~0.1A (optional 120ohm rated 3–5W, 1.2W nominal), zero return. DMM simultaneously in series, record actual readings and segment order; rewire power off, appropriate fused current input/leads, no battery/inverter. If power cycled, wait stable after boot/hold. Zero and gain from raw sums, compare independent points without fitting them. Suggested pass: zero drift ≤0.05A, settled independent mean error ≤0.1A (prefer ≤0.05A at ~0.1A), filtered settled variation ≤0.05A pp; if missing low point, do not claim 0.1A discrimination verified. Host filtering only if needed (EMA 0.5–1s, retain raw), no auto-zero or protection change. High-current/temperature qualification separate later before charging use. No new implementation until reference measurements.

## Результат минимальной квалификации 13.12

[Одновременные DMM измерения](../measurements/2026-12-13-s72-acs712-calibration.md) 2.10/0.45/0.23A. Z=2048, G=83.75 counts/A в decoder, текущая калибровка только установленного ACS712-20A, `current_calibration_id=s72-acs712-20261213`; старые логи не пересчитываются. Независимые точки +26/+11mA, размах ≤48mA на выбранных устойчивых участках; дополнительную цифровую фильтрацию не вводим, существующая EMA графика сохраняется. Тест 0.1A не выполнен, температура/большой ток/защиты не квалифицированы. Обновить только decoder по инструкции выше и проверить ноль и одну нагрузку. Firmware unchanged.

13.12: [dynamic strip log](../measurements/2026-12-13-s72-adaptive-v4-heating-strip.md) confirms calibrated decoder id in all frames, unloaded −12..+12mA; no independent current reference beyond 2.10A calibration. No further static diagnostic test needed before v5 design.

13.12: v5 uses NTC PA5/pin3 in VGS slot with bit4, temperature plot + EST/raw sum/resistance; ACS word16, calibration, raw unchanged. [NTC wiring](adaptive-fb-v5.md).

15.12: [PWM DMM comparison](../measurements/2026-12-15-pwm-500hz-dmm-reference.md) shows DC current agreement at100%, severe underestimation at fractional duty. Confirm actual RC, measure DC OUT/PB0 relative to zero; distinguish analog vs sampling issue. Do not change calibration, add duty correction or increase analog filter time constant without reviewing local CC/CP sample response.

15.12: [RC retest and capacitor selection](../measurements/2026-12-15-rc-filter-retest.md): no substantial fractional improvement, compare actual R/C and DC OUT/PB0. External filter candidate4.7uF or10uF with known R, leakage and step response; no accepted component change. Direct output capacitance limit10nF per ACS712 datasheet; use series R. Shared CC/CP input means filtering slows local limit detection.

15.12: user confirms 1kohm/2.2uF ceramic restored after trying electrolytic4.7uF and polymer10uF; [contact retest](../measurements/2026-12-15-rc-contact-retest.md) shows one restart and remaining fractional bias. ROLLING 5s displays min/max/PP, not mean. Retain existing RC pending fresh uninterrupted comparison; no new hardware recommendation accepted.

15.12: [PP retest](../measurements/2026-12-15-pwm-pp-retest.md): PP not usable as mean. Ideal 1kohm/2.2uF at500Hz and 50% would retain nonzero minimum ~1.09A with 2.8A on-current; observed 0..1.373A. Verify analog chain and actual RC before modifying sampling or calibration.

15.12: [DMM PB0 voltage](../measurements/2026-12-15-pwm-pb0-dmm-voltage.md) agrees approximately with earlier ADC sample means. Measure ACS OUT before series R and PB0 with common reference, confirm actual branch current; distinguish RC/wiring from sensor/current path/meter response. Keep 1kohm/2.2uF ceramic and 500Hz pending diagnosis.

15.12: ACS OUT and PB0 agree at0/50/100%; see [follow-up](../measurements/2026-12-15-pwm-pb0-dmm-voltage.md). Prioritize concurrent DMM series current and sensor supply/ground checks. Breadboard replacement is a controlled low-current diagnostic, not proven repair.

15.12: [Breadboard transfer](../measurements/2026-12-15-breadboard-transfer-retest.md) with unchanged components did not remove fractional discrepancy. Zero offset shifted to ~49mA; do not recalibrate yet. Verify actual mean current in same branch, PWM waveform and sensor supply/ground before changing other components.
