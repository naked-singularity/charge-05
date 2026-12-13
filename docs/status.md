# Статус Rev.2 — 2026-12-13

## Актуальная рабочая конфигурация

- Один s72-uart, Adaptive FB v1 ([описание](rev.2/adaptive-fb-v1.md)), прежний Auto v4 baseline [3d364df](https://github.com/naked-singularity/charge-05/commit/3d364df40264fa5589d3c9212e32cd8813056321), ADR-0035. Старые профили и отдельные клиенты мониторинга удалены; история до очистки c0af0b8 сохранена.
- Стенд: R0=10k, Rlim=2.2k, gate RC 10k/10k/10uF, PA3 active-low кнопка, PA1 6.8k/2.2k/100nF, INTREF=2498, gain Q14=16262, offset=-20mV, CAL=1. UART v2, 9600; ADC, PWM, пороги 8/13.8V и 12–13.5V без изменения; adaptive FB вместо Auto v4.
- Мониторинг: UART bridge → SSH → uart_tui.py --snapshots, TO HOLD/REHOLD и sidecar JSONL. Действующая настройка UART0/OPI не требует переустановки.
- Baseline CI 49044037575 PASS, 3048 B Flash/70 B static SRAM. Adaptive CI ожидается; [проверки](validation.md). Аппаратная квалификация после рефакторинга не проводилась.
- Следующий этап — software и физическая проверка adaptive FB с сопоставлением относительно прежних измерений (~34–42s, лёгкая нагрузка ~450mA), не изменение зарядного алгоритма. Температура, полная нагрузка, верхний диапазон и независимые защиты остаются открыты. Стенд без АКБ и инвертора.

## Хронология (исторические записи, не текущие инструкции)

- Активная ветка rev-2, Rev.1.1 прекращена без merge (ADR-0030). История до миграции: [снимок](https://github.com/naked-singularity/charge-05/tree/0eaacf4365ff0bde73ea36ea7477c1a54eff1cde).
- Целевой БП LRS-100-12, ATtiny404, high-side ACS712, два канала напряжения, 100 W, CC/CV+Float; конкретные уставки основного устройства открыты. Действующие ADR-0014–0030.
- FB baseline ADR-0028: S72 напрямую, R0 4.7k/Rlim 2.2k, RC 10k/10k/10uF. По сообщению пользователя Auto v4 держит напряжение; при 7 A наблюдалось ограничение, после снятия нагрузки до 13.6 V. [Измерения](measurements/2026-12-11-s72-10k-validation.md). Динамика, нагрузка, температура, reset и расширенный диапазон не квалифицированы.
- Стендовые профили Auto v4 и manual с/без UART в корневом PlatformIO. OLED исключён. Это не полноценная firmware зарядки. [Аудит](audit-2026-12-12.md).
- Основные схема/BOM/netlist и perfboard сохранены; производные схемы до ADR-0028 требуют регенерации и проверки. Пины основной платы и стенда различаются.
- Последние известные проверки до миграции: CI 48928107082 (74edd2b) PASS; CI миграции 48930908897 PASS; CI рефакторинга 48931166058 (276bb7e) PASS. OPI, электрические уровни, UART, runtime stack и физическая квалификация новой сборки открыты.
- Следующие задачи: квалификация FB, согласованная актуализация производных схем и монтаж, реализация основной firmware после согласования параметров. Не подключать АКБ на стенде.

- Регулятор и host tests разделены; локально исправлены ADC discard/restore, классификация fault и фаза manual LED. Подробности в аудите; новых уставок нет.

- CI 48931166058: пять конфигураций host C, UART encoder, 5 Python tests, Bash syntax, четыре AVR profiles PASS. Auto UART 2684/4096 B Flash, 61/256 B static SRAM; manual UART 2102/4096 B, 59/256 B. Runtime stack и физические проверки открыты. Последующий 6d7bb47 устраняет host-only warnings и вводит проверку внутренних Markdown путей; CI 48931707178 полностью PASS, размеры прежние. Рабочий код проверен, аппаратная квалификация открыта.

- [Финальный CI](https://github.com/naked-singularity/charge-05/actions/runs/48931707178) (6d7bb47) PASS. Коммит отчёта меняет только документацию, не проверенные исходники/сборку.

- 2026-12-12: пользователь подтвердил направление замены TTP223 тактовой кнопкой, адаптивного FB без постоянного прохода мёртвых зон, улучшения ADC; Orange Pi только стенд, ESP-12F опционально в конечном устройстве. [Обсуждение и план проверки](rev.2/adaptive-fb-adc-esp-discussion.md). Новые алгоритм, GPIO и аппаратная реализация пока не согласованы; действующий код не менялся.

- Уточнение: voltage-only FB стенд без обязательного ACS; CC/CV и токовая адаптация только основное устройство. Реле AC предложено для обсуждения; не заменяет DC-изоляцию, обратную блокировку и F1. Подробности в [обсуждении](rev.2/adaptive-fb-adc-esp-discussion.md). Решение о реле не принято.

- Начат этап кнопка/ADC: добавлены отдельные экспериментальные UART профили с тактовой кнопкой на PA3, прежние TTP223 и ADC сохранены. [План и критерии](rev.2/fb-button-adc-stage.md). Сборка и физическая проверка новых профилей ещё не подтверждены; перенос делителя и INTREF требуют согласования физической конфигурации и калибровки.

- Пользователь подтвердил ADC 47k/10k/100nF и входной электролит LM7805 22uF/50V; предложение 16V polymer обсуждается, рекомендовано оставить 50V. По прямому указанию основной `s72-uart` переведён на кнопку, временные два профиля удалены; остальные три сохраняют TTP223. Не размножать профили на каждую правку. CI предыдущего коммита b7a140b PASS; новый CI и физическая проверка открыты. ADC коэффициент не менялся.

- Пользователь сообщил о физической замене резисторов ADC на 15k/4.7k и поручил изменить firmware. Основной s72-uart теперь BENCH_ADC_NEW=1, K=197/47; прежние три профиля не изменены. Пороги/регулятор/16 отсчётов/UART неизменны. Калибровка DMM, INTREF и аппаратное накопление открыты. CI bb907f7 PASS; новый CI ожидается.

- 2026-12-12: пользователь диагностирует UART0 на OPI. Подтверждены EACCES root:tty 0600, запуск после ручного root:dialout 0660 и последующий UART disconnected/возврат прав. Вероятный конфликт serial-getty независимо от console=tty1; предложены постоянное mask обеих getty-инстанций на ttyS0 и целевое udev-правило после остановки моста. [Инструкция](rev.2/fb-bench-platformio-monitor.md#uart0-отладочный-разъём-конфликт-getty-и-права). Проверка гипотезы, стабильности после reboot и фактических UART кадров открыта. Изменения только документации.

- 2026-12-12: UART0/OPI/SSH/PIO Monitor заработали после устранения прав и перезапуска Monitor (сообщение пользователя). 45 кадров с seq_gap=0, HOLD/NONE; 18.4 кадров/s. Добавлен локальный PIO s72_summary: периодические сводки 1 s и немедленные события при сохранении полного входного JSONL через log2file. Прошивка, протокол, UPDI и OPI неизменны. Тесты добавлены, фактическое отображение нового фильтра открыто. [Инструкция](rev.2/fb-bench-platformio-monitor.md#читаемый-monitor-s72_summary).

- 2026-12-12: добавлен отдельный read-only curses TUI (`experiments/rev2-fb-bench/uart_tui.py`) поверх существующего TCP/SSH, без зависимостей и изменений OPI/MCU/PIO. Текущие показатели, 5s min/max, live/stale, события с прокруткой, полная JSONL запись, reconnect. [Инструкция](rev.2/fb-bench-platformio-monitor.md#отдельный-tui-на-рабочей-станции). Добавлены host-тесты; фактическая работа терминала и SSH открыта. CI 48955147699 предыдущего фильтра s72_summary PASS.

- [CI 48956271802](https://github.com/naked-singularity/charge-05/actions/runs/48956271802) (5fc3652): PASS, включая новые четыре TUI host-теста (фрагментация, raw, rolling stats, stale, события, пауза, malformed), прежний UART decoder/bridge/filter, S72 host regression и четыре AVR сборки. Реальный интерактивный терминал и reconnect через SSH на OPI не проверены. Коммит отчёта не меняет код.

- 2026-12-12: пользователь сообщил, что PA4/PA5 пока не подключены, прежний разброс VGS/VADJ — плавающие ADC входы, не измерение схемы. Уточнены PA4 pin2 → FB_GATE, PA5 pin3 → ADJ до Rlim; 1k последовательные допустимы для измерений после проверки 0..VDD, не защита от перенапряжения. Добавлены отдельный JSONL→VictoriaMetrics collector с raw spool/replay, импортируемый Grafana dashboard и опциональный локальный compose. Прошивка/OPI/UPDI неизменны; тесты добавлены, реальная VM/Grafana открыта. [Инструкция](rev.2/fb-bench-platformio-monitor.md).

- 2026-12-12 23:21: пользователь сообщил о VOUT 12.01V MCU / 12.41V DMM / PA1 2.89V после замены делителя; VGS/ADJ совпадают с DMM. Статическое ревью HEAD 716c0b6 не выявило ошибки формулы или декодирования. Наблюдаемый K=4.2941 против номинальных 4.1915, дополнительная ADC/VDD разница ~0.103V на выходе. Калибровка блокирует повышение target; проверить VDD/PA1/землю/raw и реальные сопротивления при безопасном стенде. [Измерения и расчёт](measurements/2026-12-12-s72-adc-divider-error.md). Код и коэффициенты не менялись.

- Дополнение к ADC: пользователь измерил VDD 5.07–5.08V. Пересчёт объясняет около 45% ошибки VOUT, остаток 0.21–0.23V. INTREF по ADR-0022 пока отсутствует, рекомендуется индивидуальная калибровка ИОН и канала VOUT. [Измерения](measurements/2026-12-12-s72-adc-divider-error.md). Код и уставки не изменены.

- INTREF реализован в основном s72-uart, без новых profiles: VDD/PA1/GATE/ADJ compensation, calibration-only PWM lock, UART v2 и backward-compatible decoder. Коэффициенты номинальные, реальные замеры INTREF/двухточечная калибровка и физический тест открыты; CI ожидается. [Калибровка](calibration.md).


- CI [49029800594](https://github.com/naked-singularity/charge-05/actions/runs/49029800594) на f33b21e: PASS, host C regression включая INTREF, UART v1/v2, 18 Python tests, Markdown links, calibrated variant и все 4 AVR profiles. s72-uart calibration lock: 2388/4096 B Flash, 70/256 B static SRAM; calibrated variant: 3022/4096 B, 70/256 B. Первый CI 49029669073 на 12ff5fa выявил несовместимость collector со старыми JSONL (KeyError vdd_mv), устранено в f33b21e. Стек/timing, реальные измерения, OPI decoder deployment и калибровка остаются открыты. Firmware не менялась в коммите отчёта.

- Проверка INTREF пользователем: VDD 5.084V / DMM 5.080V, VOUT 11.728V / DMM 11.900V, PA1 2.77–2.78V. Остаток −172mV, калибровка ещё открыта. TUI отображает полные ADC_SUM/INTREF_SUM раздельно; VDD/CAL отдельная строка, минимум 60x20. [Измерения](measurements/2026-12-12-s72-adc-divider-error.md). Firmware не менялась, CAL LOCK сохранён.

- TUI: P freezes display for terminal selection, P resumes, logging and receive continue. Screenshot raw=9008/ref=8048 and prior DMM unchanged; 5% resistors confirmed. 1% alternative divider discussed in measurement record; no hardware/firmware change before agreement.

- Пользователь согласовал 6.8k/2.2k (1%) на стенде, измерил 6.76k/2.21k с неизвестной точностью мультиметра. Firmware s72-uart K=45/11, INTREF_MV=2498; gain/offset номинальные, CAL LOCK сохранён, остальные profiles/пороги/UART неизменны. [ADR-0033](decisions/0033-s72-divider-6k8-2k2.md). CI и новая аппаратная калибровка открыты.

- 2026-12-13 00:23: первая точка нового делителя 6.8k/2.2k: DMM OUT=11.920V / PA1=2.930V, MCU OUT=12.030V, raw=9475/ref=8048, VDD=5080mV, rolling PP=21mV, 3410 кадров без gap/reset reports и invalid. CI 49033054440 PASS. Предварительный одноточечный OUT_GAIN_Q14=16234, offset неизвестен; firmware не менялась, CAL LOCK до второй точки/проверки. [Измерение](measurements/2026-12-13-s72-6k8-2k2-calibration.md).

- Пользователь планирует отдельную сессию по снижению пассивного VOUT примерно до 10V для второй точки ADC и будущего idle. Предложение: увеличить внешний R0, не менять внутренний FB/OVP/Rlim; 9k≈10.24V, 10k≈9.94V (ниже паспортной границы). [Расчёт и ограничения](rev.2/lrs100-fb-actuator-calculation.md). CAL LOCK сохранён; код и аппаратная конфигурация не изменены.

- Пользователь физически установил R0=10k, VOUT=9.92V при PWM=0 (ниже штатной границы 10.2V), PA1=2.44V, VDD=5.08V, MCU OUT=10.015V/raw=7888/ref=8049. Двухточечная калибровка 6.8k/2.2k внесена в s72-uart: INTREF=2498, gain Q14=16262, offset=-20mV. CAL LOCK сохранён до независимой проверки, остальные уставки и UART неизменны. [Измерения](measurements/2026-12-13-s72-6k8-2k2-calibration.md), [ADR-0034](decisions/0034-s72-two-point-calibration.md). CI ожидается.

- Независимая ADC проверка: R0=10k||20k временно, DMM 11.050V, MCU 11.065V (+15mV), VDD DMM/MCU 5.080V; raw=8796/ref=8048, PP=28mV. Калибровка принята для дальнейших контролируемых FB испытаний, ADC_CALIBRATED=1; коэффициенты и пороги неизменны. Перед тестом восстановить R0=10k при отключённом питании. CI 49035742231 PASS, новый CI ожидается. [Измерения](measurements/2026-12-13-s72-6k8-2k2-calibration.md).

- Первый переход после снятия CAL LOCK: 9.920→12.001V, первый HOLD ~34s, повторный ~42s, FAULT NONE в предоставленном event log. PWM 65.60% в финале; фиксированные staged limits замедляют разгон с R0=10k. [Измерения/анализ](measurements/2026-12-13-s72-r0-10k-auto-rise.md). CI 49036493094 PASS. Следующий этап — согласование adaptive FB после DMM/HOLD/reset, cold/warm и known-load checks. Код/калибровка/пороги неизменны.

- Repeat after long reset: DMM/TUI 11.96/11.97V, 1082 frames, HOLD 34.331s/35.977s, no fault/seq_gap, reset interval min 9697mV. [Results and load plan](measurements/2026-12-13-s72-r0-10k-auto-rise.md). Known load and temperature qualification pending.

- LED load-step 13.12: первый эксперимент отозван пользователем (ошибка RET/тока), не использовать для FB выводов. [Повтор](measurements/2026-12-13-s72-led-load-step-corrected.md): ток 450mA DMM / 370mA амперметр, точность неизвестна; 466 frames, HOLD, FAULT NONE, PWM=2689 неизменный, OUT 11.964–12.038V, средняя просадка 59.4mV, VDD stable. Дальнейший adaptive FB обсуждать по валидным данным; loaded ramp/temperature/full-load qualification открыты.

- Два LED-loaded ramp/reset при рабочей оценке 450mA@12V: 2295 frames, HOLD 34.785/35.028s, 2689/2690 counts, max interval 12008mV, no faults/gaps/boots; reset ~9.9V, VDD 5070–5085mV. [Протокол](measurements/2026-12-13-s72-led-loaded-ramp.md). Базовые тесты лёгкой нагрузки пройдены, готовы к согласованию adaptive FB; full-load/temperature/upper range/independent protection open. Firmware unchanged.

- 2026-12-13: TUI вычисляет TO HOLD по timestamps OPI (принятая уставка → первый HOLD), REHOLD отдельно; незавершённые интервалы при fault/reset/потере данных не выдаются за измерение. Локальный sidecar *-hold.jsonl; raw JSONL, UART, MCU неизменны. CI ожидается.

- 2026-12-13: по указанию пользователя оставлен единственный s72-uart, удалены устаревшие ветви firmware и отдельные клиенты мониторинга. UART bridge/decoder, SSH и TUI сохранены. Auto v4 stage limits 1889/2160/2430, ADC 2498/16262/-20, CAL=1, пороги, тайминг, PWM и wire v2 не менялись. Baseline 3d364df40264fa5589d3c9212e32cd8813056321; история до очистки c0af0b8a8f60d388541efcd4274d300f3202e3d8. CI для таймера 49043484782 PASS; CI refactor ожидается. Новый adaptive FB не реализован. Измерения/схемы/ADR сохранены.

- CI [49044037575](https://github.com/naked-singularity/charge-05/actions/runs/49044037575) на 94d3a51 — полностью PASS; также CI 49043867505 на 3d364df PASS. Host C: Auto v4/ADC при 4500/5000/5500mV, UART v2 encoder, INTREF nominal/calibrated tests; 15 Python tests, Bash syntax, Markdown links. AVR: CAL LOCK 2414/4096 B Flash, 70/256 B static SRAM; основной s72-uart 3048/4096 B Flash, 70/256 B static SRAM (запас 1048 B Flash, 186 B SRAM до стека). [HEX artifact](https://github.com/naked-singularity/charge-05/actions/runs/49044037575/artifacts/16645399350). Обе пары размеров совпадают с дорефакторинговым CI 49043484782. Статическое сопоставление активных ветвей src/s72.c и s72_uart.h после разрешения прежних BENCH guards (и эквивалентных констант), тел sample_fault/measured_mv_at/intref_vdd/compensated_out/voltage_error/auto_next/touch_update/auto_led_mode/led_on и расчёта stage limits 1889/2160/2430: совпадение. Побайтное сравнение HEX не проводилось, runtime stack/timing и работа физического стенда после рефакторинга не проверены. UART bridge/decoder неизменны.

- 13.12: реализован Adaptive FB v1 в s72-uart, без новых профилей; bounded шаг по локальному gain, quiet-window, RAM-only, без feedforward map, VDD duty normalization/EEPROM/PID. ADR-0036, CI ожидается, физические испытания не проводились.
