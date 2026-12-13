# S72 — автоматические испытания

13.12.2026. Отдельная сборка по указанию пользователя, общий Adaptive v2. Никаких изменений уставок, fault/ADC, пинов или RC. Не зарядная прошивка; без АКБ/инвертора, закрытый БП, физически ограниченный стенд и присутствие оператора.

## Сборка и запуск

- Обычная `pio run -e s72-uart`, автоматическая `pio run -e s72-autotest`. Default env остаётся s72-uart. Перед UPDI отсоединить прямой UART; не менять fuse. По указанию пользователя default `S72_TEST_MAX_MV=13500U` в platformio.ini. При нагрузке на 12V заменить на `12000U` до сборки; верхний диапазон лишь без нагрузки или с подтверждённым рейтингом нагрузки. Не использовать LED неизвестного рейтинга выше 12V.
- После boot/grace ждёт короткого нажатия (на отпускании) с duty=0/target=0. LED прежний IDLE. Три перехода 0→12V, каждый выдержка HOLD 40 control ticks (~9.4s) подряд, между ними IDLE 10 ticks (~2.35s). Если выбран расширенный диапазон, после третьей выдержки последовательные +100mV до S72_TEST_MAX_MV, каждый HOLD 40 ticks. На любой стадии acquisition+hold timeout 260 ticks (~61s, зависит от loop timing), без HOLD не повышает target, завершает FAILED. После нормального завершения сброс PWM/target=0 и выдержка IDLE 10 ticks, TEST_END, LED постоянный. Во время теста LED ~100ms on/off независимо от режима; в телеметрии обычные HOLD/ADJUST/LIMIT сохранены. FAILED — два коротких импульса, fault сохраняет прежний код LED. Длинное нажатие во время теста прекращает тест, после DONE/FAILED начинает новый автоматически; fault остаётся latched, кнопкой не снимается. CAL LOCK не стартует. Нет автономной квалификации.
- Дополнение UART v2 без изменения длины/CRC: event bits 6/7 TEST_START/TEST_END, byte30 bit7=autotest, bits1–2 state READY/RUNNING/DONE/FAILED, bit0 ADC_CALIBRATED прежний. Обновить decoder на OPI штатным monitor-install.sh **без overlay**, затем start service, сохранить UART_DEVICE=/dev/ttyS0. Старый decoder игнорирует дополнительные bits, поэтому необходим update для отчётов. Старые firmware остаются совместимы. TUI сохраняет общий raw/HOLD и автоматически отдельный `*-auto.jsonl`, `*-auto-hold.jsonl`, `*-auto.summary.json` на каждый наблюдаемый TEST_START. Разрыв/потеря/ошибка/boot прекращают отдельный отчёт как incomplete, без выдуманного старта при attach mid-run; TEST_END + DONE означает завершение последовательности, не независимая аппаратная верификация. FAILED включает timeout/ручное прекращение; fault отдельно. TUI не останавливается автоматически, Q по желанию. --no-log отключает все отчёты.
- Запуск TUI прежний: `./monitor/run`. Отдельные файлы создаются при включённом логировании. Сравнивать TO HOLD, REHOLD, OUT interval extrema, fault, gaps, load/DMM; не считать host timestamps или ADC заменой осциллографу.

## Питание

Пользователь уточнил установленный комплект: LM7805 IN 22uF electrolytic, OUT 10uF low ESR polymer, ATtiny VDD/GND 330nF ceramic. Номинальное напряжение/ESR входного C и осциллограмма не сообщены. Не менять компоненты в этом раунде; короткая локальная входная керамика при подтверждённой потребности (L78 datasheet), проверить рейтинг входного электролита, не объявлять отсутствие ripple.

## Оптимизация

Общий helper adc_sum для 16/4 преобразований, сохранены mux/discard/restore/timeout/fault/calibration; точное вычисление ADC ratio через один uint32 divide (вместо двух), общие noinline voltage_error/control_reset/test_target; оценивать фактическую Flash по CI. Первый CI 49078361444: 3752B main, 4072B auto12, 4126B auto13.5; вариант -mcall-prologues отклонён, не уменьшил Flash и upper build не поместился. No float, no changes to control logic. Runtime stack/loop timing и physical validation открыты. CI PASS.

## Результат сборки

CI [49078511486](https://github.com/naked-singularity/charge-05/actions/runs/49078511486) on 60ed75b PASS, all host C incl autotest 12/13.5, UART flags, 24+2 models, 17 Python tests, shell/link checks, AVR. Main 3622/4096 Flash (−128 vs v2 3750), 70/256 static SRAM; CAL LOCK 2394/70; auto12 3982/71, auto13.5 4000/71, default auto12 rebuilt before artifact [16660917029](https://github.com/naked-singularity/charge-05/actions/runs/49078511486/artifacts/16660917029). First CI 49078361444 failed only upper size (4126B); 49078471335 failed stale test assertion on CAL byte incl new state flags, fixed 60ed75b; final pass. Arithmetic exact for ADC domain, no algorithm change. Runtime stack/actual auto sequence and report integration with OPI not physically verified.

## Adaptive v3 timing

[ADR-0039](../decisions/0039-s72-adaptive-fb-v3.md): 15-loop control tick, 4 HOLD acquisition samples, IDLE 14 ticks, HOLD 53 samples, timeout 347 ticks. Durations retained in fast loops, earlier v2 counts above historical. No decoder or bridge update required after v2 autotest-capable decoder installed.

Два физических автотеста v3 успешно завершены: [результаты](../measurements/2026-12-13-s72-adaptive-v3-autotest.md). Default 13.5V по ADR-0040, CI проверяет оба потолка, artifact содержит default13.5.

## Adaptive v4 timing

[ADR-0041](../decisions/0041-s72-adaptive-fb-v4.md): elapsed five-loop groups, idle42 groups, HOLD156 groups from first HOLD, timeout1041 groups. Default13.5, same reports and buttons. Prior fixed-tick counts historical. CI 49082210338 PASS, both ceilings 4060B; physical v4 pending. No bridge update.

13.12: формат имён новых отчётов `*-auto.*`; присылать raw `*-auto.jsonl` + `*-auto.summary.json` на каждый тест, sidecar `*-auto-hold.jsonl` опционален. [TUI](fb-bench-platformio-monitor.md). Старые `*-test-*` не переименовываются.

Все отчёты одного запуска клиента теперь внутри отдельной папки `monitor/charge05-data/s72-<timestamp>/`; несколько TEST_START создают отдельные файлы в той же папке. Прежние имена `*-auto.*` сохранены. Старые файлы не перемещаются.

ACS712 diagnostics shared with manual (ADR-0042), update decoder before flash; raw current in JSONL, no current feedback. CI 49093053686 PASS 4046B both ceilings. [Setup](acs712-bench-monitor.md).

Единое Qt окно по умолчанию; `--graphs` совместим, `--terminal` запасной режим. Имена и форматы отчётов без изменений. См. [монитор](fb-bench-platformio-monitor.md).

New session during RUNNING requires confirmation; old report finalized as session reset, no MCU abort; a complete new report needs next TEST_START.

## Current ceiling — ADR-0046

Default `S72_TEST_MAX_MV=14500U`, 28 nonzero stages, supervised no-load trial only after manual verification. Prior 13.5V defaults above historical. Software trip14.8V; reduce ceiling to12/13.5V for appropriate rated load, no loaded upper-range qualification. [ADR-0046](../decisions/0046-s72-upper-range-145.md).

## Superseding migration

[ADR-0047](../decisions/0047-s72-host-autotest.md): host sequence on axon, no second AVR profile in candidate. This document records the historical on-MCU profile. Last successful full auto14.5V [report](../measurements/2026-12-13-s72-470r-145v-autotest.md). GUI report format compatible, host TEST_START/END annotated test_source=opi.
