# Проверки Rev.2

До миграции: [история проверок](https://github.com/naked-singularity/charge-05/tree/0eaacf4365ff0bde73ea36ea7477c1a54eff1cde/docs/validation.md). CI 48928107082 прошёл S72 host/AVR и UART/PTY/TCP tests. После миграции эти результаты не являются проверкой нового HEAD. Результаты актуальных запусков ниже.

Физическая проверка обязательна: VDD/F_CPU, ADC против DMM, UART pull-up/ODME, отсутствие подпитки, безопасный старт/RESET, выбросы и динамика под нагрузкой, температурная устойчивость, 100 W бюджет, runtime stack, проверка схемы/монтажа. Не подключать АКБ на стенде. См. [roadmap](rev.2/roadmap.md) и [измерения](measurements/README.md).

Миграция `13f4e3b` — CI [48930908897](https://github.com/naked-singularity/charge-05/actions/runs/48930908897) PASS. Host tests теперь test/host, отдельно проверяется C UART encoder.

## Рефакторинг 276bb7e

[CI 48931166058](https://github.com/naked-singularity/charge-05/actions/runs/48931166058) — полностью PASS. Пять прогонов C (10/15/47k при 5000mV, 10k при 4500/5500mV), UART encoder, пять Python tests, Bash syntax, все четыре AVR сборки и загрузка HEX artifact PASS.

| Environment | Flash / 4096 B | Static SRAM / 256 B |
|---|---:|---:|
| s72-v4 | 1546 | 0 |
| s72-manual | 1078 | 0 |
| s72-uart | 2684 | 61 |
| s72-uart-manual | 2102 | 59 |

Не включает стек. Предупреждения host UART stub о неиспользуемых переменных/функции устранены последующим разделением состояния приложения/encoder и проверкой DRE-not-ready; добавлен -Werror для host. Новый CI дополнительно проверяет локальные inline Markdown пути, не внешние URL или anchors.

## Финальная проверка рабочего кода

[CI 48931707178](https://github.com/naked-singularity/charge-05/actions/runs/48931707178) на `6d7bb47` — PASS: пять C-конфигураций и UART encoder с -Werror без предупреждений, пять Python tests, Bash syntax, локальные Markdown пути, четыре AVR profiles и HEX artifacts. Размеры Flash/static SRAM совпадают с таблицей 276bb7e. Стек, UART/OPI и физические испытания остаются открытыми. Последующий коммит фиксирует только этот результат, без изменения проверенного кода/конфигурации/тестов.

## Кнопка / ADC — этап 1

Новые button профили сохраняют Auto v4, измерение и пороги. В CI добавлены host-проверки нормализации входа, bounce, удержания при старте и длинного нажатия; две AVR сборки. Результат нового CI пока не подтверждён. Аппаратная проверка и калибровка ADC открыты. [Порядок испытаний](rev.2/fb-button-adc-stage.md).

[CI 48942566354](https://github.com/naked-singularity/charge-05/actions/runs/48942566354) (`b7a140b`) завершён успешно. В следующем коммите по указанию пользователя два временных профиля удалены, основной s72-uart получает тот же BENCH_BUTTON=1. Шесть C-конфигураций и четыре AVR профиля в новом CI; его результат ещё не подтверждён. Фактический ADC делитель подтверждён сообщением пользователя, точность и аппаратная кнопка не проверены.

[CI 48943777229](https://github.com/naked-singularity/charge-05/actions/runs/48943777229) (`bb907f7`) PASS. Этап 2: новый делитель, host regression сравнивает все 16369 возможных сумм 16 ADC с эталонной 64-bit арифметикой при VREF 4500/5000/5500mV, монотонность и пороги; старые пять конфигураций сохранены. Новый CI пока не подтверждён, аппаратная точность открыта.

- 2026-12-12: пользователь диагностирует UART0 на OPI. Подтверждены EACCES root:tty 0600, запуск после ручного root:dialout 0660 и последующий UART disconnected/возврат прав. Вероятный конфликт serial-getty независимо от console=tty1; предложены постоянное mask обеих getty-инстанций на ttyS0 и целевое udev-правило после остановки моста. [Инструкция](rev.2/fb-bench-platformio-monitor.md#uart0-отладочный-разъём-конфликт-getty-и-права). Проверка гипотезы, стабильности после reboot и фактических UART кадров открыта. Изменения только документации.

- 2026-12-12: UART0/OPI/SSH/PIO Monitor заработали после устранения прав и перезапуска Monitor (сообщение пользователя). 45 кадров с seq_gap=0, HOLD/NONE; 18.4 кадров/s. Добавлен локальный PIO s72_summary: периодические сводки 1 s и немедленные события при сохранении полного входного JSONL через log2file. Прошивка, протокол, UPDI и OPI неизменны. Тесты добавлены, фактическое отображение нового фильтра открыто. [Инструкция](rev.2/fb-bench-platformio-monitor.md#читаемый-monitor-s72_summary).

- 2026-12-12: добавлен отдельный read-only curses TUI (`experiments/rev2-fb-bench/uart_tui.py`) поверх существующего TCP/SSH, без зависимостей и изменений OPI/MCU/PIO. Текущие показатели, 5s min/max, live/stale, события с прокруткой, полная JSONL запись, reconnect. [Инструкция](rev.2/fb-bench-platformio-monitor.md#отдельный-tui-на-рабочей-станции). Добавлены host-тесты; фактическая работа терминала и SSH открыта. CI 48955147699 предыдущего фильтра s72_summary PASS.

- [CI 48956271802](https://github.com/naked-singularity/charge-05/actions/runs/48956271802) (5fc3652): PASS, включая новые четыре TUI host-теста (фрагментация, raw, rolling stats, stale, события, пауза, malformed), прежний UART decoder/bridge/filter, S72 host regression и четыре AVR сборки. Реальный интерактивный терминал и reconnect через SSH на OPI не проверены. Коммит отчёта не меняет код.

- 2026-12-12: пользователь сообщил, что PA4/PA5 пока не подключены, прежний разброс VGS/VADJ — плавающие ADC входы, не измерение схемы. Уточнены PA4 pin2 → FB_GATE, PA5 pin3 → ADJ до Rlim; 1k последовательные допустимы для измерений после проверки 0..VDD, не защита от перенапряжения. Добавлены отдельный JSONL→VictoriaMetrics collector с raw spool/replay, импортируемый Grafana dashboard и опциональный локальный compose. Прошивка/OPI/UPDI неизменны; тесты добавлены, реальная VM/Grafana открыта. [Инструкция](rev.2/fb-bench-platformio-monitor.md).

- 2026-12-12 23:21: физическая проверка пользователем выявила ошибку VOUT −0.40V при 12.41V. [Разбор измерений](measurements/2026-12-12-s72-adc-divider-error.md). Статическое ревью текущих ADC scaling, profile и UART decoder/summary — формула соответствует номиналам. Не считать ADC откалиброванным; VDD, фактический K, ground и raw предстоит проверить. Изменения только документации.

## INTREF

Добавлены host тесты VDD compensation, invalid/rail, v1/v2 encoder/decoder, CI сборка calibrated variant и default. Результат CI ещё не подтверждён. Номинальная сборка блокирует PWM до калибровки. Реальные VDD/INTREF, точность, timing/stack и OPI обновление открыты.


- CI [49029800594](https://github.com/naked-singularity/charge-05/actions/runs/49029800594) на f33b21e: PASS, host C regression включая INTREF, UART v1/v2, 18 Python tests, Markdown links, calibrated variant и все 4 AVR profiles. s72-uart calibration lock: 2388/4096 B Flash, 70/256 B static SRAM; calibrated variant: 3022/4096 B, 70/256 B. Первый CI 49029669073 на 12ff5fa выявил несовместимость collector со старыми JSONL (KeyError vdd_mv), устранено в f33b21e. Стек/timing, реальные измерения, OPI decoder deployment и калибровка остаются открыты. Firmware не менялась в коммите отчёта.

- Проверка пользователем INTREF: +4mV относительно DMM в одной точке, VOUT −172mV. Добавлен тест отрисовки TUI при 60×20 (старый и новый JSONL); CI ожидается. Аппаратная точность во всём диапазоне не установлена.

- Added mock TUI run regression: display pause suppresses redraw while all four received records continue to raw log; CI pending. Real terminal selection behavior not yet tested by user.

- 6.8k/2.2k: тест всех 16369 сумм при 4500/5000/5500mV с 64-bit reference, INTREF compensation regression с 2498mV; CI ожидается. Аппаратные проверки после замены делителя открыты.

- [CI 49033054440](https://github.com/naked-singularity/charge-05/actions/runs/49033054440) (`99f0190`) PASS. Пользователь подтвердил мониторинг нового делителя при PWM=0; error +110mV, rolling PP=21mV, 3410 кадров без зарегистрированных gaps/invalid. [Первая точка](measurements/2026-12-13-s72-6k8-2k2-calibration.md). Калибровка диапазона/аппаратная квалификация не завершены.

- Двухточечная калибровка: добавлена host regression для реальных raw, signed offset, saturation, monotonicity и порогов по всем кодам; CI ожидается. R0=10k/9.92V подтверждено одним статическим замером, не испытание запуска/нагрузки/динамики. CAL LOCK до независимой точки.

- [CI 49035742231](https://github.com/naked-singularity/charge-05/actions/runs/49035742231) (`4288fca`) PASS. Независимая точка 11.05V DMM/11.065V MCU, расхождение +15mV, VDD 5.08V совпало. Добавлен raw replay третьей точки, CI теперь проверяет locked variant и основной разблокированный профиль. Новый CI ожидается; аппаратное регулирование после разблокировки ещё не проверено.

- [CI 49036493094](https://github.com/naked-singularity/charge-05/actions/runs/49036493094) (`687b0cd`) PASS. Пользовательский [первый Auto v4 переход](measurements/2026-12-13-s72-r0-10k-auto-rise.md) достиг HOLD ~34s и повторного HOLD ~42s, FAULT NONE в логе; не подтверждены DMM в HOLD, long reset, повторяемость, нагрузка/температура/выбросы. Алгоритм не изменён.

- Repeat and long reset verified in user log, DMM difference +10mV at HOLD; [results](measurements/2026-12-13-s72-r0-10k-auto-rise.md). Load/temperature/scope tests open; no firmware changes.

- Первый [LED load-step](measurements/2026-12-13-s72-led-load-step.md) INVALID, отозван пользователем. [Повторный тест](measurements/2026-12-13-s72-led-load-step-corrected.md): 466 frames, no gaps/faults, all HOLD, PWM fixed, ADC interval extrema 11.964/12.038V, VDD stable. Ток 370/450mA по разным приборам, точность неизвестна. Не квалификация полной нагрузки, температуры или быстрых выбросов.

- [Two LED-loaded ramps](measurements/2026-12-13-s72-led-loaded-ramp.md): 2295 frames, HOLD 34.785/35.028s, PWM fixed during HOLD, no faults/seq_gap/boots; sampled max 12.008V, reset min 9.807/9.795V. Working estimate 450mA@12V, not calibrated current. Scope/temp/full load and higher targets remain open. Documentation-only.

- 2026-12-13: добавлены host Python regression для таймера TO HOLD/REHOLD (повторная уставка, LIMIT, игнорированный click, clock/gap/boot/fault/disconnect/long, wrap, attach). Локальный запуск и физическая проверка не проводились; CI ожидается.

- 2026-12-13: CI [49043484782](https://github.com/naked-singularity/charge-05/actions/runs/49043484782) на 1079fa5d PASS (TUI timer regression). CI обновлён для единственного s72-uart, host regression текущего делителя/INTREF/кнопки/Auto v4, UART v2 encoder и decoder v1/v2, bridge/TUI, calibration-lock build и основная AVR сборка. Локальный AVR toolchain/физический стенд недоступны; результат CI refactor отдельно. Удаление профилей не является аппаратным тестом.

- CI [49044037575](https://github.com/naked-singularity/charge-05/actions/runs/49044037575) на 94d3a51 — полностью PASS; также CI 49043867505 на 3d364df PASS. Host C: Auto v4/ADC при 4500/5000/5500mV, UART v2 encoder, INTREF nominal/calibrated tests; 15 Python tests, Bash syntax, Markdown links. AVR: CAL LOCK 2414/4096 B Flash, 70/256 B static SRAM; основной s72-uart 3048/4096 B Flash, 70/256 B static SRAM (запас 1048 B Flash, 186 B SRAM до стека). [HEX artifact](https://github.com/naked-singularity/charge-05/actions/runs/49044037575/artifacts/16645399350). Обе пары размеров совпадают с дорефакторинговым CI 49043484782. Статическое сопоставление активных ветвей src/s72.c и s72_uart.h после разрешения прежних BENCH guards (и эквивалентных констант), тел sample_fault/measured_mv_at/intref_vdd/compensated_out/voltage_error/auto_next/touch_update/auto_led_mode/led_on и расчёта stage limits 1889/2160/2430: совпадение. Побайтное сравнение HEX не проводилось, runtime stack/timing и работа физического стенда после рефакторинга не проверены. UART bridge/decoder неизменны.

- 13.12: добавлены тесты Adaptive FB v1, включая synthetic model vs host-only frozen baseline; CI ожидается. Модель не физический замер. Никаких аппаратных действий.

- CI [49044909923](https://github.com/naked-singularity/charge-05/actions/runs/49044909923) на c3d16da: основной host regression PASS, synthetic comparator FAILED compile из-за signedness warning в host-only baseline; исправлено в 72747d9, firmware неизменна. CI [49044999983](https://github.com/naked-singularity/charge-05/actions/runs/49044999983) на 72747d9 полностью PASS: C regressions при 4500/5000/5500mV, calibrated/nominal ADC, UART, 24 synthetic model scenarios с UBSan, 15 Python tests, shell syntax, local links, AVR locked/normal. CAL LOCK 2414/4096 B Flash, 70/256 B static SRAM; normal 3516/4096 B Flash (85.8%, +468 B vs 3048 B baseline), 70/256 B static SRAM. 580 B Flash free, 186 B static SRAM headroom before stack; Control вырос с 1 до 8 B, early_mv +2 B, фактический stack high-water и timing не измерены. [HEX artifact](https://github.com/naked-singularity/charge-05/actions/runs/49044999983/artifacts/16646741745). Никакой прошивки/reset/аппаратного теста здесь не выполнялось.
- 24 synthetic cases: adaptive 10.340–13.630s vs baseline 22.795–47.000s; при tau=50ms, shift=0, noise=0: 10.810 vs 34.545s (~3.20x), оба model peak=11975mV. Максимальный adaptive model peak 12059.8mV (+59.8mV), baseline max 12006.2mV (+6.2mV). Все cases удовлетворяют test cap 12100mV, но на медленной модели tau=500ms adaptive overshoot хуже baseline; критерий «без ухудшения» не установлен. Модель проверяет до первого HOLD, не длительную устойчивость, dynamic load removal, фактический upper range или независимую защиту. Не трактовать 10–14s как физический прогноз или допуск. Нужны реальные 12V traces и сравнение peaks/REHOLD прежде дальнейшего расширения, при необходимости сделать late-window/step policy консервативнее.

- 13.12: [Adaptive v1 — два стендовых прогона](measurements/2026-12-13-s72-adaptive-v1-bench.md): partial physical 12V acquisition/HOLD and resets; 7/8 ramps 11–12s, one 24.93s, no sampled fault/gaps. 13.5V loaded not acquired (LIMIT at 13.449V). Actual load current/DMM/scope/temperature open. No new code or AVR build; no autonomy qualification.

- 13.12: Adaptive v2 host regressions расширены: observed reverse -27mV, gain recovery, upper cumulative probe reset and saturation, synthetic upper reachable/limit. CI ожидается, v2 bench не проводился.

- CI [49077183450](https://github.com/naked-singularity/charge-05/actions/runs/49077183450) на 8a62eff — PASS: C regressions при 4500/5000/5500mV, ADC/UART, UBSan synthetic models, 15 Python tests, shell syntax, local links, AVR locked/normal. 24 прежних 12V synthetic cases без изменений времени/peak относительно v1 (10.340–13.630s, max peak 12059.8mV). Дополнительный upper model (старт 2949 counts/13375mV, tau=100ms) с потолком 13449mV достигает duty4096 за 35.485s без HOLD; с достижимой целью (slope=0.5mV/count, ceiling=13530mV) достигает HOLD за 16.450s при duty3149/13475mV. Это отдельные синтетические сценарии, не прогноз времени реального стенда; сравнение с измеренным v1 262.130s до LIMIT лишь ориентир, не прямой model-to-model benchmark. Noise recovery и withdrawal of boost regression PASS. AVR normal 3750/4096 B Flash (91.6%, +234B vs v1, free 346B); static SRAM 70/256B, CAL LOCK 2414B/70B unchanged. Control +1B vs v1; stack/timing не измерены. [HEX artifact](https://github.com/naked-singularity/charge-05/actions/runs/49077183450/artifacts/16660229266). Физическая проверка v2 не проводилась.

- 13.12: host automatic sequence 12/13.5V, TUI per-run reports, AVR manual/auto builds added; CI pending. No hardware tests.

- CI [49078511486](https://github.com/naked-singularity/charge-05/actions/runs/49078511486) on 60ed75b PASS, all host C incl autotest 12/13.5, UART flags, 24+2 models, 17 Python tests, shell/link checks, AVR. Main 3622/4096 Flash (−128 vs v2 3750), 70/256 static SRAM; CAL LOCK 2394/70; auto12 3982/71, auto13.5 4000/71, default auto12 rebuilt before artifact [16660917029](https://github.com/naked-singularity/charge-05/actions/runs/49078511486/artifacts/16660917029). First CI 49078361444 failed only upper size (4126B); 49078471335 failed stale test assertion on CAL byte incl new state flags, fixed 60ed75b; final pass. Arithmetic exact for ADC domain, no algorithm change. Runtime stack/actual auto sequence and report integration with OPI not physically verified.
- 13.12: [Adaptive v2 — физические прогоны и анализ интервала PWM](measurements/2026-12-13-s72-adaptive-v2-bench.md); partial manual Adaptive v2 qualification only, exact HEX not established; no TEST_START/END in logs. Interval proposal only, no new build.

- Adaptive v3: host timing/upper gap and 15-loop models updated; CI pending. No physical validation.

- CI [49079860595](https://github.com/naked-singularity/charge-05/actions/runs/49079860595) on 31054f7 PASS: C regressions, 24+3 synthetic cases, 17 Python tests, links/shell, AVR. 12V synthetic 7.931–11.809s, max peak12093.1mV (v2 12059.8, larger overshoot in slow model). Upper limit 26.614s, reachable 7.050s, acquisition gap 16.744s. Main 3656B Flash/70B static SRAM, CAL LOCK 2394/70, auto12 4000/71, auto13.5 4018/71. [Artifact](https://github.com/naked-singularity/charge-05/actions/runs/49079860595/artifacts/16661582443) default auto12 at that historical commit. Initial CI 49079790826 failed host-only unsigned exponent, fixed without changing firmware. Stack not measured.
- [v3 physical autotest](measurements/2026-12-13-s72-adaptive-v3-autotest.md) partial physical validation: both DONE; 18 targets each, no sampled faults/gaps. New default config only, CI pending; summary/sidecars, transient and high-load qualification open.

- CI 49081427115 PASS for default ceiling. Adaptive v4: CI [49082210338](https://github.com/naked-singularity/charge-05/actions/runs/49082210338) on 00fe69d PASS: host C, scheduler/elapsed-time tests both ceilings, ADC/calibration/CRC, 24 ramp cases for each of variable/fixed15/Auto v4, 3 upper scenarios each for variable/fixed15, 17 Python tests, links/shell, AVR locked/manual/auto13.5/auto12. Variable 12V 7.167–9.929s versus fixed15 7.931–11.456s in the same revised model/noise schedule; every scenario faster. Max simulated peak 12051.8mV vs 12070.2mV. Upper saturation 18.036 vs 26.614s; reachable 5.346 vs 7.050s; gap 11.926 vs 16.744s. Not measured physical times. Main 3906/4096B Flash, 70B static SRAM; CAL LOCK 2484/70; auto13.5 and auto12 both 4060/4096B, 71B static SRAM. Free auto Flash 36B, +42B vs v3 auto13.5; main +250B vs v3. Test transition optimization reduced auto from 4132 to 4060B, no net reduction vs v3. Runtime stack and actual cadence not measured. [Default13.5 artifact](https://github.com/naked-singularity/charge-05/actions/runs/49082210338/artifacts/16662568492). Initial branch trials: 49081946406 signedness compile error; 49081984579 slow model overshoot 131.5mV (above retained 100mV test limit); 49082055225 passed model but auto size 4132B; 49082312145 noinline trial main 4174B, rejected. Final firmware files identical to verified 00fe69d; rejected noinline reverted by using its tree as base. No actual upload or bench test.

- [Adaptive v4 physical reports](measurements/2026-12-13-s72-adaptive-v4-autotest.md) two DONE, 18/18 stages both, sampled FAULT/gap=0, one loaded REHOLD; partial hardware validation. TUI-only update tests palette fallback, layout, graph window/continuity and report names. No firmware changes.

- TUI CI [49086043436](https://github.com/naked-singularity/charge-05/actions/runs/49086043436) on 352d72e PASS, 21 Python tests (4 added), mock 8/256-color and layouts, graph timestamp window/continuity, naming, all prior host regressions/AVR builds. Flash unchanged 3906/4060B, static SRAM unchanged. Real terminal/GPU rendering at user's font sizes not verified. No firmware or OPI updates required.

- [Physical v4 load steps / normal shutdown](measurements/2026-12-13-s72-adaptive-v4-load-steps.md), partial qualification only. TUI session directory isolation/--log/--no-log tests added, CI 49090882469 PASS. No firmware changes.

- ACS712 extension and Qt graphs [CI 49093053686](https://github.com/naked-singularity/charge-05/actions/runs/49093053686) PASS, 25 Python tests including wire flag/legacy decode, raw/EMA continuity/partial lines/child process, all C host and AVR builds. 3896/4046B Flash, SRAM70/71; Qt rendering itself not exercised, no physical sensor tests or stack/timing validation.

- 13.12: ACS712 bench moved to PB0/pin9/AIN11; host UART initialization assertion updated, CI 49095198220 PASS, manual3898B and auto4048B. No changes to control, wire format or calibration.

- Unified Qt monitor: offscreen smoke test for 1000×600, real loopback TCP, current/power values, pause still records, HOLD/autotest summary, disconnect, invalid-record graph gap. Initial CI 49098027712 failed on missing libEGL.so.1, stdlib tests PASS; added headless Qt system libraries. Retest [49098151545](https://github.com/naked-singularity/charge-05/actions/runs/49098151545) PASS, all 25 regression + 2 Qt smoke tests and all AVR builds. Native Wayland appearance and physical bench pending.

- Monitor CLI migration and new-session rotation: test coverage for old/new files, partial JSONL boundary, interrupted autotest, no-log; CI 49098966324 PASS (25 Python regression + 4 Qt smoke tests; all AVR builds). No MCU/bridge changes. Actual SSH setup on user's host and native Wayland not tested.

- ACS712 decoder-only two-point calibration: independent physical reference checks at 0.45/0.23A errors +26/+11mA in offline recalculation. New host tests cover zero, signed current, representative values, legacy, rails/sentinel, fault and boot. CI 49106637862 PASS (25 regression + 4 Qt tests, all AVR builds). Actual updated decoder on axon not yet verified.

- Single-strip dynamic 12V run, user log: [measurements](measurements/2026-12-13-s72-adaptive-v4-heating-strip.md); actual calibrated decoder id present, zero plausible, no external reference on this run. Partial physical v4 qualification, not safety or full thermal validation.

- Adaptive v5 + NTC: CI49110435364 PASS, 26 Python +4 Qt, all AVR builds 2434/3918/4076/4076B; [details](rev.2/adaptive-fb-v5.md). B4050 host-only correction after CI, follow-up CI pending. No physical test.

- Integrated v5 CI49110637505 PASS. [Physical thermal/12V/13V logs](measurements/2026-12-13-s72-adaptive-v5-thermal-load.md) no faults, NTC telemetry functional; not full qualification, no firmware change in measurement commit.

- Feature simplification stage 1: exact v5 header snapshot and new differential tests added; AVR section/symbol/disassembly output requested. CI not yet observed; no claim of passing tests, reduction, or physical qualification.

- [Stage 1 CI 49116234983](https://github.com/naked-singularity/charge-05/actions/runs/49116234983) on 8ca862b: host C/UBSan/exact 100k trace/ramp/upper/144 load cases, Python/Qt/links, all four AVR builds PASS; 2442/3898/4052/4052 B Flash, static 70/70/71/71 B. Overall FAIL in new resource audit (missing manual ELF after PIO config change). Fix retains both build artifacts immediately after build; follow-up CI pending. No runtime or physical verification.

- [Stage 1 repeat CI49116384943](https://github.com/naked-singularity/charge-05/actions/runs/49116384943) PASS incl both AVR audit artifacts and all host comparisons. Stage 2 intentionally changes gain response; matched model gates replace exact comparison for this candidate. CI pending.

- CI49116953626 all tests PASS; stage2 Flash3948/4096, SRAM70/71; rejected versus stage1, exact stage1 restored. Trial sweep pending.

- CI49117139432 PASS for stage1; isolated candidate results in simplification note, three probe variants compile-failed (signedness), no physical tests. Expanded matched sequence tests pending. Stage1 disassembly reviewed, estimated normal call chain 46/50 B stack, not measured.

- CI49117415951 PASS stage1; trial failures reported (not silently accepted), see simplification note. Frozen v5 78/96 synthetic full staircases; no model faults. Fixed/discrete gains and scheduler rejected; preserve gain and cadence. Exact-state trials pending.

- CI49117688343 PASS, isolated variants recorded in simplification note. Selected shared evidence + common dv (trial3876/4046 B), final exact trace/model comparison and AVR builds pending; frozen original v5 unit tests preserved. No physical qualification.

- [Final CI49117956890](https://github.com/naked-singularity/charge-05/actions/runs/49117956890) cb07a50 PASS all host/UBSan/100k trace exact/347 matched cases (24 ramp+3 upper+144 load+80 repeated local+96 sequence), original v5 unit tests, Python/Qt/links and four AVR profiles. All matched files byte-identical; 78/96 full sequence both, zero model faults. Locked2440/main3876/auto4046/4046 B Flash; static SRAM70/70/71/71. Disassembly reviewed: stack estimate46/50 B normal call chain, not measured. Artifacts and physical gate in [simplification note](rev.2/fb-simplification.md). No hardware verification/upload; documentation-only follow-up.

- [Physical regression simplified FB](measurements/2026-12-13-s72-fb-simplified-regression.md): all candidate functional bench tests PASS (partial physical qualification), 60425 unique frames, no operating fault/LIMIT/gap, 18/18 autotest, six load cycles, manual loaded/unloaded start/reset, 308s stable 13V HOLD. Comparison not controlled A/B; dedicated v5 long baseline absent, no independent flash readback or scope. No firmware changes after cb07a50.

- 13.12: extended bench range [ADR-0046](decisions/0046-s72-upper-range-145.md). Host/AVR CI pending; new boundary ADC/HOLD/LIMIT tests, autotest12/13.5/14.5, frozen v5 comparison with historical limits. Physical test pending; no upload performed.

- CI [49129074256](https://github.com/naked-singularity/charge-05/actions/runs/49129074256) PASS on b49e60e; [manual unloaded 14.5V trial](measurements/2026-12-13-s72-470r-145v-unloaded.md) achieved HOLD with no fault/LIMIT/gaps, 29.805s stable. No independent DMM reference or loaded upper-range qualification.

- 13.12: [ADR-0047](decisions/0047-s72-host-autotest.md) candidate. Test CRC/parser, command ownership/lease conditions, host sequence and ZIP; AVR size/cadence/physical checks pending. [Prior 14.5V full auto](measurements/2026-12-13-s72-470r-145v-autotest.md) passed on old firmware.

UART size trials: 4166/4180/4116B rejected (CI49131883205/49132179022/49132408977). Host C and Python/Qt tests passed through AVR gate; next trial trims only cosmetic LED click and phase restart and UART low-byte age. Add PTY end-to-end command/ACK/STOP/disconnect regression. Await verified AVR resource size.

13.12: CI [49132740505](https://github.com/naked-singularity/charge-05/actions/runs/49132740505) PASS on 5046b42. AVR manual/remote 3920/4096 B Flash (176 B free), static SRAM 73/256 B; calibration-locked 2448 B/73 B. Exact historical v5 control trace/model comparisons PASS; 32 Python tests including PTY end-to-end command ACK/STOP/disconnect, 4 Qt smoke tests, shell/docs links and C tests PASS. No hardware validation of new PWM/RX/timing/lease. Old manual 3876 B, old auto4046 B; new remote costs 44 B vs manual, saves126 B vs auto. Cosmetic click acknowledgment removed and LED phase runs continuously, state/fault patterns retained. No changes to regulator/ADC/voltage safety limits. Final software candidate accepted for supervised unloaded bench verification; no battery/inverter.

Concurrent implementation bea9a3d (4088B CI49132200354) and feature 2c5485d (3920B CI49132740505) reconciled without force. Final candidate adds explicit-ARM protocol marker, partial RX timeout, prompt fault phase, stricter host acknowledgment/HOLD; final CI needed before flash.

**Final reconciled build**: a01eaa44, [CI49133201916](https://github.com/naked-singularity/charge-05/actions/runs/49133201916) PASS; 3886/4096 B Flash (210 B free), 74/256 B static SRAM, calibration lock2440B/74B. +10B vs old manual3876, −160B vs old auto4046. C/32 Python including PTY/4 Qt/links/shell and exact v5 trace+models passed. Both histories retained, no force. Firmware and OPI/GUI must be upgraded together; prior parallel protocol incompatible. Actual UART RX, stack/cadence and hardware lease still pending. Do not run load/battery tests before the physical gate.

13.12: [First UART control feedback](measurements/2026-12-13-s72-uart-first-control.md): 2939 frames, no FAULT/LIMIT/seq gaps; 5 ARM timeouts, one lease expiry, later manual and remote HOLD successful. Confirmed Qt ZIP gating bug. RX service moved into ADC conversion path as well as wait (possible overrun mitigation, not established electrical cause). Added RX error flag and host TX counters, STOP confirmation, clear disabled UI, asynchronous ZIP snapshot and SET warning checkbox per session. No regulator/protection/threshold changes. RX-only CI49137531285 PASS 3916B/75B; final CI and physical retest pending.

Final recovery candidate e542f10: [CI49137843513](https://github.com/naked-singularity/charge-05/actions/runs/49137843513) PASS, 3916/4096 B Flash, 75/256 B static SRAM, locked2470B. 35 Python and 5 Qt tests (including live ZIP/confirmation reset and repeat SET/STOP), C parser/ADC/control tests, exact historical v5 comparison, AVR builds, links PASS. Actual RX improvement and hardware retest pending. No regulator/threshold changes.

13.12: [UART recovery physical trial](measurements/2026-12-13-s72-uart-recovery-host-autotest.md): 5429 unique frames, 804 TX attempts, zero reported UART RX errors/TX write errors/gaps/FAULT/LIMIT, manual13→13.5V and STOP/rearm and ZIP work. Host auto13.5 ceiling FAILED at12.9V (13/21 stages completed, 11 REHOLD, 65s stage timeout, PWM0 confirmed); longest qualifying HOLD4.46s vs required9.2s. Transport partially verified, regulation near12.9V open. No changes to code, test thresholds or hardware. Separate disconnect/loaded checks pending.

13.12: [Second host autotest](measurements/2026-12-13-s72-host-autotest-second-failure.md): 5987 unique session frames, 943 TX attempts, no reported RX/TX errors, gaps or fault/LIMIT. Auto FAILED stage19 (13.4V), 18/21 completed, 12.9V passed in1.456s. PWM after first HOLD13.4V 2781→2747, opposite direction from first failure. User reports manual physical button works, not recorded in supplied archive; suspected C945 emitter connection near ADJ ground, intends relocate to digital return. No circuit change confirmed. Keep same firmware and test criteria for comparison.

13.12: [Manual control and reverse UART loss](measurements/2026-12-13-s72-rx-loss-ground-trial.md): manual13.5V HOLD13490–13503mV, PWM2699 fixed, 528 frames; subsequent ground-investigation session828 frames,11 RX-error intervals (also with no host commands),6 ARM attempts unacknowledged,3 STOP attempts on active local target ineffective. Telemetry intact, local12V HOLD7.80s. Electrical verification of C945 and common ground first; no code change. Do not rely on remote STOP until restored.

13.12: [Further 12V host autotests](measurements/2026-12-13-s72-host-autotest-12v-transients.md): first FAILED at initial12V (sampled peak12.522V), second DONE to12.1V (7/7) despite transient sampled fall to10.546V after first HOLD. Both PWM0 confirmed; 3329 unique session frames without reported UART errors, gaps within sessions, FAULT or LIMIT. Instability no longer confined to upper range; physical wiring/ADC/FB disturbance not isolated. No code or threshold change.

13.12: [Clean full host autotest 13.5V after contact check](measurements/2026-12-13-s72-host-autotest-135v-recovered.md): user confirms C945 emitter to common GND bus and UART restored after checking contacts/reconnecting. DONE21/21, 3881 new auto frames, 2844 HOLD, no REHOLD, no UART errors/gaps/FAULT/LIMIT, constant PWM within every HOLD, signed mean−22.1mV, all HOLD within±45mV. Full extended archive includes previously analyzed 12.1V test, do not double count. ACS residual excursions−191..179mA persist. Exact contact fault not isolated; no code/threshold changes.

13.12: [Clean host autotest to14.5V](measurements/2026-12-13-s72-host-autotest-145v-recovered.md): DONE31/31 (28 active+3 passive), 6109 new auto frames/357.862s, 4424 HOLD all within±45mV, no REHOLD, constant PWM per HOLD, no reported UART errors/gaps/FAULT/LIMIT, final PWM0 confirmed. Final14.5V HOLD14468–14486mV mean14473.4, PWM3036, first HOLD9.149s. Second consecutive clean full auto after contact check; ACS ±179mA spikes persist. No new code changes; independent voltage/current, disconnect and loaded qualification open.

Load autotest software: [CI49148948257](https://github.com/naked-singularity/charge-05/actions/runs/49148948257) PASS on be4363f (39 Python, 5 Qt, C, exact v5 traces/models, AVR 3916/4096 B Flash and 75/256 B SRAM, unchanged firmware). Expanded four-voltage one/two-strip full-sequence test 8156796 [CI49149120185](https://github.com/naked-singularity/charge-05/actions/runs/49149120185): Python regression step PASS, remaining CI pending at documentation time. No physical load-test verification. Update OPI bridge and GUI together; no MCU reflash. Rpar220k installation and post-change auto14.5V still pending.

13.12: [Rpar220k installed and clean 14.5V autotest](measurements/2026-12-13-s72-220k-145v-autotest.md): user confirms replacement, stage1+2 CLOSED per ADR-0048. DONE31/31,5958 auto frames/349.054s,4424 HOLD, no REHOLD/UART errors/gaps/FAULT/LIMIT; final14.5V HOLD14473–14480mV, PWM2725 vs3036, step1.809s vs9.149s. Passive10182mV. 12V initial ramp slower median12.325s vs7.978. ACS residual ±179mA; no actual full-on ceiling/DMM/scope data. Next stage3 fail-safe before guided heating-strip tests. Firmware unchanged.

13.12: [Stage3 fail-safe acceptance](measurements/2026-12-13-s72-220k-failsafe.md): user confirms checks good and requests closure. Archive1729 frames shows STOP/local takeover, LOW at7.924V with effective PWM0, clean reboot at passive10.182V, no automatic rearm, subsequent manual start/STOP. Clean UART lease timeout and isolated MCU power loss not independently quantified; user acceptance closes stage3 only for supervised bench. Next guided one-strip then two-strip load tests. No firmware changes.

13.12: [One-strip guided load test](measurements/2026-12-13-s72-220k-one-strip-load.md): first attempt guarded premature load connection (BASELINE), second DONE12/12 cycles,9697 frames/569.076s, 4.155A/58.498W estimated peak, worst interval sag−126/overshoot+93mV, longest REHOLD1.937s, no FAULT/LIMIT/UART errors/gaps. Stage4 one-strip accepted; two-strip/thermal pending, cold pair may exceed6A guard; no changes.

13.12: [ADR-0049](decisions/0049-rev2-105w-10a-envelope.md): user sets project Imax10A, V_PSU target ceiling14.5V, Pmax105W, future V_BAT target14.2V unchanged. Supersedes 100W project budget and 6A diagnostic host guard. [Two-strip attempt](measurements/2026-12-13-s72-two-strip-6a-stop.md) stopped on prior6A guard at6.878A/81.958W, no MCU fault; PWM0 confirmed. Host load test now checks measured U*I>105W or I>10A and reports exact cause; loaded staircase still ends14.2V, hardware OVP and MCU trip14.8V/algorithm unchanged. Software CI/physical retest pending. No claim of qualified continuous105W or independent protection.

Software checks for372b080: [CI49158178719](https://github.com/naked-singularity/charge-05/actions/runs/49158178719) PASS. Physical two-strip retest pending. Update local GUI and axon bridge together; no AVR upload.

13.12: [Two-strip 13V interruption](measurements/2026-12-13-s72-two-strip-premature-connect.md): three12V cycles complete; 13V load detected before CONNECT (0.3s baseline countdown remaining immediately before disturbance), Unexpected load change at6.949A/89.955W, no MCU fault or power/current guard. STOP confirmed. User requested prominent error visibility; local monitor candidate4c373a0 latches result and terminal sample, journal and summary, no firmware/bridge change. Stage4/5 pending.

Monitor result visibility 4c373a0: [CI49159481148](https://github.com/naked-singularity/charge-05/actions/runs/49159481148) PASS. No host bridge or MCU changes, no physical GUI retest. Local client update only.

13.12: [Two-strip load qualification](measurements/2026-12-13-s72-220k-two-strip-power-limit.md): user accepts stage4 CLOSED within tested range; 9/9 cycles through13.5V, 3072 loaded HOLD frames within±45mV, peak99.563W estimated at13.5V, worst sag−144mV/overshoot+128mV, max REHOLD2.642s. At14.2V old voltage-only test correctly stopped on host power guard106.353W (7.546A,14.094V), no MCU fault, PWM0 confirmed next frame. Full14.2V two-strip cycle not passed. Stage5 thermal dwell pending; recommend13V for additional margin. No code/threshold changes.

13.12: **FB intermediate checkpoint accepted (all six milestone gates closed within recorded scope).** [Thermal dwell](measurements/2026-12-13-s72-220k-thermal-dwell.md): manual13V two-strip HOLD1270.927s/21664 frames,12963–13033mV, PWM2661 fixed, mean79.726W, no errors/fault/LIMIT. STOP under load confirmed; hot load release at fixed target and actual temperature not measured, no independent scope/current data. User accepts enough; further tuning in separate session. [Baseline](rev.2/fb-intermediate-baseline.md); production and CC/CP qualification remain open. No implementation changes.

13.12: [FB follow-up resource audit](rev.2/fb-followup-resource-audit.md): inspected existing CI49159481148 artifact16695510558 (sections, nm, disassembly), compared checkpoint source history, calculated R0 candidates. Flash3916B, SRAM75B static; inline attribution indicative; no new AVR build, stack measurement or hardware test. No implementation changes.

Isolated experiment (explicit user permission required to merge): [stop-only UI](rev.2/fb-stop-only-ui.md) on feature/uart-lean-v3, atop lean UART a733737 (3836B Flash,69B SRAM, CI49168523302 PASS). PA2 steady healthy, off boot/LIMIT/fault; PA3 immediate STOP, inhibits ARM until qualified release; no voltage selection or automatic fault reset. Source/test85ed20c, CI49169285784 host and frozen-v5 comparison PASS, full AVR result pending. No upload or rev-2 change.

Final software result: [CI49169285784](https://github.com/naked-singularity/charge-05/actions/runs/49169285784) PASS on 85ed20c. Flash3524/4096B (572 free), −312B from lean UART alone (3836), −392B from working rev-2 (3916); static SRAM69/256B unchanged from lean UART (−6B vs rev-2); locked2148B. C tests, ADC, UART, exact frozen v5 trace/models, Python, Qt, links, AVR builds and resource artifact all pass. No physical test, upload or merge; verify actual timing and local STOP/ARM/LED before acceptance. rev-2 remains 462b140.

[ADC exact optimization](rev.2/fb-adc-exact-optimization.md): isolated candidate on feature/uart-lean-v3. No measurement precision loss; exhaustive comparison across full valid raw/VDD domain.

Final result: [CI49170230776](https://github.com/naked-singularity/charge-05/actions/runs/49170230776) PASS at 6b4e46c, full C/Python/Qt/links/AVR and frozen-v5 regression. Flash3482/4096B (614B free), −42B vs previous candidate3524 and −434B vs working rev-2 3916; SRAM69/256B unchanged, calibration-locked2106B. Inspected static artifact16699657890: .text3464 .data18 .bss51, adc_div58B, read_mv248B; generic __udivmodsi4 removed, __udivmodhi4 remains. Physical ADC loop timing and unloaded regression still open; previous UI autotest result not reported. No UART contract/calibration/threshold changes, no upload or merge. rev-2 unchanged at462b140. Next proposed stage: expand bench target range and test low-voltage characteristic before map design.

14.12: [Lean UI unloaded auto PASS](measurements/2026-12-14-s72-lean-ui-145v-autotest.md), 5490 frames/321.436s, 28 first HOLD, no REHOLD/fault/gaps, peak14.480V, passive8.938V. Exact ADC hardware run pending; user permits continuing on assumed success, not a measured PASS.

[Lower target UART v4](rev.2/fb-lower-range-v4.md), 9869273, [CI49170932930](https://github.com/naked-singularity/charge-05/actions/runs/49170932930) PASS: 3504/4096B Flash (592B free; +22 vs exact ADC, −412 vs rev-2), static SRAM69B, locked2118B. C/ADC/control, frozen v5, mixed parser, remote + PTY/GUI and AVR verified. SET/AUTO10..14.5V, step100mV, new A7 command/absolute decivolt protocol; A5 5D telemetry 30B. New axon bridge supports older v2/v3 and new v4. Update bridge/client BEFORE uploading new firmware; no load autotest range change; physical 10V and full lower-range test pending. No regulator or safety limits changed. No merge/upload; feature only.

14.12: [Exact ADC physical PASS / UART v4 host timeout](measurements/2026-12-14-s72-adc-pass-v4-timeout.md). ADC v3 5475 auto frames/319.704s, 28 HOLD, no REHOLD/fault/gaps, peak14.483V. V4 first10V test aborted1.733s, PWM297->0, no sampled MCU/UART fault, ARM and target ACK successful; host timeout, likely client PING (continuous telemetry <=59.469ms), exact origin unknown. Host-only candidate2da23a1 separates timeout diagnostics, 0.30s flushed heartbeat before/after drain; original safety deadlines unchanged. CI49171699493 host and v5 checks passed, Qt/full CI pending. Repeat unloaded test after bridge/client update; no reflash. No merge.
