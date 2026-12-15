# Rev.2 — рабочая дорожная карта

Активная ветка rev-2 ([ADR-0030](../decisions/0030-rev2-platformio-lifecycle.md)). [Хронология и прежние критерии](https://github.com/naked-singularity/charge-05/blob/0eaacf4365ff0bde73ea36ea7477c1a54eff1cde/docs/rev.2/roadmap.md). Проектирование не равно допуску к автономной эксплуатации.

| Этап | Статус и критерий |
|---|---|
| Силовая архитектура | Объём принят ADR-0019: прямой силовой путь ACS712/F1, общая земля, дополнительные независимые защиты отложены. Предохранители, реализация, обратный ток, отключение и квалификация открыты. |
| Измерительные цепи | ADR-0022/0023 приняты: ADC VDD+INTREF, два делителя 15k/4.7k/100nF, ACS712 с RC, NTC 10k B3950. Реальные калибровки, backfeed, размещение и проверка открыты. |
| Питание/интерфейсы | ADR-0024: OR на 1N4007, LM7805, развязка, UPDI/UART/TWI. Проверки уровня, питания и защиты тонких ветвей открыты. OLED исключён; основной GPIO ADR-0021 не переназначен. |
| FB | Прямой S72 10k/10k/10uF (ADR-0028), Упрощённый Adaptive v5 частично физически квалифицирован; UART/ADC/нагрузка до ~3A, long HOLD 13V и ручной запуск/reset под нагрузкой проверены, v5 температурное возмущение ранее проверено. Higher-current/fast peaks, true loaded power-on и верхний диапазон открыты. По ADR-0027 испытания идут параллельно проектированию. |
| Схема/BOM | Рабочий netlist/BOM обновлены; регенерировать производные схемы, проверить ERC/импорт, физический pinout/полярность/номиналы, F1/F2/F3. |
| Монтаж | A–D до ADR-0028, исторические. Регенерировать выбранный вариант по актуальному netlist, проверить связность/DRC/габариты, доступность пайки, внешнюю силовую проводку. |
| Алгоритм | 100W и CC/CV+Float приняты ADR-0025/0026; точные уставки, температуры, времена/переходы, I_cap, WDT/BOD и реакции fault открыты. Не переносить стендовые уставки. |
| Firmware | Корневой PlatformIO стенд готов к программной проверке, основная firmware отдельно после согласования контракта. Host/AVR tests, ресурсный и timing budget. |
| Сборка/квалификация | Без АКБ: питание, датчики, FB/reset, динамика, нагрузка/нагрев, безопасное отключение, независимые условия защиты; только затем согласование контролируемого теста АКБ и автономной эксплуатации. |

Следующая техническая задача — актуализация схемы/монтажа по ADR-0028, FB тесты параллельно. Не менять архитектуру и уставки без согласования. Модификация выходных конденсаторов, повышение диапазона LRS, вентилятор, дополнительные защиты и масштабирование — отдельные задачи. Не считать их автоматически принятыми; обязательные условия безопасного ввода сохраняются. [Протокол стенда](fb-breadboard-bench.md), [нагрузочные измерения](../measurements/2026-12-11-s72-10k-validation.md).

Обновление FB 13.12: основной s72-uart — кнопка, 6.8k/2.2k, INTREF и двухточечная калибровка с независимой точкой пройдены статически. R0=10k экспериментальный, первый Auto v4 переход ~34–42s; [анализ](../measurements/2026-12-13-s72-r0-10k-auto-rise.md). Adaptive FB следующий раунд обсуждения, DMM/HOLD/reset/cold-warm/нагрузка и динамика открыты; production ADR-0023 не менялся.

Дополнение FB 13.12: исправленный LED load-step и два loaded ramp/reset ~450mA@12V пройдены, [протокол](../measurements/2026-12-13-s72-led-loaded-ramp.md). Следующий этап — согласование адаптивного алгоритма, затем software/bench tests; температура, полная нагрузка, верх диапазона, transient/independent protection не квалифицированы.

13.12 — перед adaptive FB: один s72-uart, Auto v4 baseline 3d364df; TUI с TO HOLD/REHOLD, без отдельных клиентов. Сначала CI и сопоставление с baseline, затем согласование нового алгоритма.

13.12: Adaptive FB v1 реализован, [критерии software и стенда](adaptive-fb-v1.md), CI и физическая проверка открыты. Начать с 12V, не переносить на зарядную firmware.

13.12: [первые физические прогоны Adaptive v1](../measurements/2026-12-13-s72-adaptive-v1-bench.md): частично подтверждены 12V/RESET, 13.5V loaded LIMIT. Следующий раунд — согласовать v2 (устойчивость к шуму, низкая крутизна и диагностика насыщения), отдельно проверить headroom R0/Rlim, DMM и нагрузку. Без изменений firmware/hardware/thresholds.

13.12: [Adaptive FB v2](adaptive-fb-v2.md) реализован после указания пользователя, CI PASS, bench pending. Rlim и production BOM не изменены. Рекомендации по минимальной развязке LM7805/MCU там же.

13.12: [Автоматические испытания](fb-autotest.md) реализованы отдельным env, CI/bench pending. Текущие конденсаторы 22uF IN, 10uF polymer OUT, 330nF MCU зафиксированы, не менялись.

13.12: optimized manual/auto CI PASS (49078511486); [manual v2 logs and timing](../measurements/2026-12-13-s72-adaptive-v2-bench.md), next agree faster control interval and upper acquisition gap separately; autotest actual OPI integration/bench unverified.

13.12: [Adaptive v3](adaptive-fb-v3.md) fixed 15-loop interval and acquisition gap implemented; next CI and physical autotest. Variable cadence deferred.

13.12: [Adaptive v3 two successful automatic runs](../measurements/2026-12-13-s72-adaptive-v3-autotest.md); CI PASS 49079860595, default ceiling changed to 13.5V on user request. Dynamic wait not implemented; high-load/thermal/transients open.

13.12: [Adaptive v4](adaptive-fb-v4.md), CI PASS, physical autotest next. Auto Flash 36B free; no further features without space review. Default13.5 CI PASS, no hardware changes.

13.12: [v4 two physical autotests](../measurements/2026-12-13-s72-adaptive-v4-autotest.md) completed. TUI improvements host-only. Further high-load/thermal/transient tests open; retain existing firmware.

13.12: [Предложение следующего этапа Adaptive FB](adaptive-fb-next-proposal.md): приоритет load-step/recovery, температурный дрейф и размер кода, затем отдельное согласование оптимизации. Без изменений firmware/ADR.

13.12: [v4 load steps and power cycle](../measurements/2026-12-13-s72-adaptive-v4-load-steps.md) performed; prioritize faster bounded load-removal/recovery proposal, one variable heating load at12V, long HOLD and scope/thermal tests. High-load parallel strips deferred. TUI per-session directory.

13.12: [ACS712-20A diagnostic and graphics](acs712-bench-monitor.md) implemented by user request, next zero/gain calibration and variable-load log. No new regulation or charging behavior.

13.12: ACS712 bench pin changed to PB0 (9/AIN11) by user, same telemetry/algorithm. Next physical calibration.

13.12: unified Qt monitor per user request; no firmware/decoder changes, one-window values/graphs/journal, same reports. Next ACS calibration and bench tests.

13.12: monitor moved to root monitor/, self-contained CLI and session rotation; no hardware changes.

13.12 после v5: [актуальный handoff/очередь](bench-handoff.md), [ADR-0044](../decisions/0044-rev2-current-first-thermal-priorities.md). Приоритет простоты, регулирования тока и предотвращения нагрева; искусственный нагрев проверен как возмущение. Вентилятор планируется, детали не утверждены; расширение диапазона отдельно при готовности пользователя. Старые записи выше — хронология, не текущий список незакрытых тестов.

13.12: [Упрощение FB](fb-simplification.md) и [стендовая регрессия](../measurements/2026-12-13-s72-fb-simplified-regression.md) завершены в согласованном диагностическом объёме. [ADR-0045](../decisions/0045-s72-shared-evidence.md). Следующий этап — отдельное согласование верхнего диапазона либо current-first контракта; не менять уставки/пины автоматически.

13.12: user chose upper-range research, external Rlim first. [First-stage plan](lrs100-upper-range-plan.md), not authorization for operation beyond verified envelope. No changes to code or hardware confirmed.

13.12: [ADR-0047](../decisions/0047-s72-host-autotest-uart.md) host autotest and hardware RX. [Physical gate](uart-remote-control.md). Before CC/CV reassess Flash headroom without weakening protection or v5 behavior.

13.12: current FB intermediate checkpoint accepted, see [baseline](fb-intermediate-baseline.md); user wants a separate tuning session before charger logic. No mandatory repeat of accepted tests.


15.12 — [MVP power/safety candidate](mvp-power-safety.md): design review on feature/mvp-power-safety, pending user approval before schematic/netlist/ADR change. Before first real battery: reverse blocking, DC manual disconnect, independent bounded voltage/current and fault release, calibrated complete charger, thermal/wiring gates; first test on single healthy battery without inverter. Future ideal diode/back-to-back, reverse-polarity electronics, e-fuse, precision redundant OCP/OVP, UVLO/standby, auto-resume, total current/inverter integration and scaling remain backlog. 105W project ceiling, not continuous rating. No new hardware authorization.

15.12 — [ADR-0064](../decisions/0064-mvp-relay-disconnect.md): для MVP принято реле K1 NO; MOSFET-отсечка в backlog. Подбор, питание катушки, предотвращение обратной подпитки/самоподдержания и квалификация открыты; low-side отложен до прямого указания.
