# UART bridge и TUI через Orange Pi — стенд FB S72

> **13.12 — superseded for current setup:** [UART RX and host autotest](uart-remote-control.md), [ADR-0047](../decisions/0047-s72-host-autotest-uart.md). PB1 PWM, PB3 RX, only s72-uart. Prior wiring/profiles below are historical; use current instructions.

Только стенд. Upload — SerialUPDI/CH340G (PA0, /dev/ttyUSB0, 57600); TUI получает JSONL через PB2→RX Orange Pi (9600 8N1)→uart_bridge.py→SSH→127.0.0.1:8765. TCP слушает только loopback на обоих хостах; входящие байты клиентов отбрасываются, UART открыт только на чтение. Сервис не накапливает историю; медленный клиент отключается вместо блокировки. CRC/JSONL и seq_gap прежние. Не защита зарядки.

## 1. Установка с рабочей станции

Из корня репозитория на актуальной rev-2 (скрипты остаются в каталоге инструментов):

    cd monitor/scripts
    bash monitor-install.sh user@axon

Заменить user@axon на действительный SSH destination (можно axon, если настроен SSH config). Требуются SSH/scp, на OPI python3, systemd и dialout; sudo запрашивается на OPI. Git на OPI не нужен. Скрипт копирует только необходимые файлы, устанавливает systemd unit и программу, не запускает сервис автоматически; при обновлении останавливает активный сервис. При необходимости sudo apt install python3 openssh-server на OPI.

Если RX-only overlay ещё не установлен, при обесточенном/отсоединённом стенде:

    bash monitor-install.sh user@axon --install-overlay
    ssh -t user@axon sudo reboot

Опция использует uart3-rx-pullup.dts и armbian-add-overlay. Если штатный uart3 указан в overlays=, скрипт откажется; убрать только uart3 вручную, остальные сохранить. Не применять повторно без необходимости. Без опции DT не меняется.

## 2. Проверка OPI перед соединением

В SSH на OPI:

    ls -l /dev/ttyS*
    sudo mount -t debugfs debugfs /sys/kernel/debug  # если ещё не смонтирован
    sudo grep -H PA14 /sys/kernel/debug/pinctrl/*/pinmux-pins /sys/kernel/debug/pinctrl/*/pinconf-pins
    sudo systemctl stop serial-getty@ttyS3.service
    sudo fuser -v /dev/ttyS3

Остановить старые читатели (в том числе uart_decode.py); не отключать чужие сервисы наугад. Если getty возвращается после reboot и UART3 выделен исключительно под стенд, отключить/mask именно этот getty. Сервис не делит UART с другим читателем; TIOCEXCL не исключает уже открытый дескриптор. Проверить UART3 и bias-pull-up; DMM PA14 pin10 к GND pin6 около 3.3V без MCU. При несовпадении не подключать. Полная электробезопасность/распиновка: [fb-bench-uart.md](fb-bench-uart.md). Если UART иной, создать /etc/default/charge05-fb-monitor с UART_DEVICE=/dev/ttySx и проверить группу устройства (обычно dialout). Сервис DynamicUser с supplementary dialout; не запускать старый T1 monitor.

    sudo systemctl enable --now charge05-fb-monitor.service
    systemctl status charge05-fb-monitor.service --no-pager
    sudo journalctl -u charge05-fb-monitor.service -n 30 --no-pager
    ss -ltn | grep ':8765'

Ожидается 127.0.0.1:8765, не 0.0.0.0. Если устройство занято, исправить владельца; permission denied — проверить группу/права UART, не ослаблять глобальные права. Соединять PB2 с OPI только для проверенного Open Drain профиля, при снятом питании и безопасной общей земле; перед Upload отключить прямой сигнальный провод. Для постоянного соединения при произвольной прошивке нужен согласованный интерфейс уровней. Не подключать 5V/3.3V и TX OPI.

## 3. Ежедневная работа на рабочей станции

В отдельном терминале из каталога стенда:

    bash monitor-tunnel.sh user@axon

Оставить терминал открытым. Из корня репозитория запустить:

    ./monitor/run --no-tunnel

PlatformIO Monitor не нужен: UART читает OPI bridge, TUI сохраняет полученный JSONL локально. При закрытии TUI данные не сохраняются на OPI. Upload остаётся отдельным /dev/ttyUSB0, перед ним отключить прямой провод PB2→OPI; после безопасного подключения TUI переподключится при необходимости. При обрыве SSH заново запустить туннель. Connection refused: проверить сервис, SSH LocalForward и TCP 8765. Не использовать Set Fuses/Burn Bootloader.

Остановить сервис: sudo systemctl disable --now charge05-fb-monitor.service. Для обновления снова запустить monitor-install.sh без overlay, затем sudo systemctl start charge05-fb-monitor.service. Удаление: отключить сервис, удалить /etc/systemd/system/charge05-fb-monitor.service и /usr/local/lib/charge05-fb-monitor, systemctl daemon-reload; overlay не удаляется автоматически. Не хранить SSH ключи/пароли в Git.

## UART0 (отладочный разъём): конфликт getty и права

2026-12-12 пользователь выбрал UART0 /dev/ttyS0. Это альтернативный физический интерфейс, не новая утверждённая электрическая схема. Проверить ревизию платы, RX/GND, безопасные уровни и Open Drain; перед перезагрузкой OPI отсоединить сигнал, чтобы не прервать U-Boot. Для UART0 не нужен UART3 overlay. В /etc/default/charge05-fb-monitor указать UART_DEVICE=/dev/ttyS0. У пользователя /proc/consoles и /proc/cmdline уже показывают только tty1 (console=display в Armbian); отсутствие kernel console НЕ гарантирует отсутствие getty. Armbian может включать serial-getty явно при сборке образа.

Наблюдение: root:tty 0600 → после ручного chown/chmod мост запустился → после udev события 10:46:02 UART disconnected, затем снова EACCES и root:tty 0600. Вероятная причина — конкурирующий getty/vhangup, пока не подтверждено журналом getty. Оператор := в udev не препятствует последующему chmod/chown другим процессом. Не запускать мост от root, не использовать 0666 или периодический chmod.

При выделении UART0 исключительно под стенд (доступ по SSH/HDMI сохранён):

    sudo systemctl stop charge05-fb-monitor.service
    systemctl status serial-getty@ttyS0.service --no-pager
    sudo journalctl -b -u serial-getty@ttyS0.service -n 30 --no-pager
    sudo systemctl disable --now serial-getty@ttyS0.service
    sudo systemctl mask serial-getty@ttyS0.service
    sudo systemctl mask --now getty@ttyS0.service
    sudo fuser -v /dev/ttyS0

Ожидается masked/inactive; других владельцев порта быть не должно. Затем:

    echo 'SUBSYSTEM=="tty", KERNEL=="ttyS0", GROUP:="dialout", MODE:="0660"' | sudo tee /etc/udev/rules.d/99-charge05-uart.rules
    sudo udevadm control --reload-rules
    sudo udevadm trigger --action=change --sysname-match=ttyS0
    sudo udevadm settle
    ls -l /dev/ttyS0
    sudo systemctl restart charge05-fb-monitor
    sleep 10
    systemctl show charge05-fb-monitor -p ActiveState -p SubState -p NRestarts
    ls -l /dev/ttyS0
    ss -ltn | grep ':8765'

Ожидается root:dialout 0660, active/running, счётчик рестартов не растёт, 127.0.0.1:8765. Проверить после перезагрузки с отсоединённым PB2. Если права снова меняются, проверить журнал обеих getty, владельцев порта, udevadm test; при необходимости auditd для установления процесса, меняющего права. Не считать гипотезу подтверждённой без проверки. После стабильного запуска отдельно проверить поток JSONL и сырые байты. Firmware/bridge/systemd unit не менялись.

## Проверенный поток UART0 (история)

12.12 пользователь подтвердил UART0: 45 последовательных кадров за 2.391366s, 18.40 кадров/s, без seq_gap, HOLD/NONE. OUT=12333mV, SET=12300mV, PWM=2632/4096; gate/ADJ ADC не являются независимой проверкой точности. Проверка после reboot не подтверждена.

## TUI на рабочей станции

Из корня rev-2 при уже работающем SSH-туннеле:

    ./monitor/run --no-tunnel

Не требует pip, использует curses/stdlib, рекомендуемый размер >= 100x30 (минимум 60x23, при узком окне длинные поля обрезаются). Единственный штатный клиент мониторинга; Upload отдельно, с прежними правилами безопасного физического соединения. Ничего не отправляет MCU. OPI service и протокол не меняются.

Верх: CURRENT VALUES (OUT/TARGET, ERROR/PWM, MODE/FAULT, TO HOLD/REHOLD), затем CONTROL VALUES (VGS/ADJ, ADC/INTREF, VDD/CAL, effective PWM, sequence/settled/boot/frozen). Приглушённая палитра xterm-256 на штатном фоне терминала, 8-color/mono fallback. OUT нейтральный в IDLE, оранжевый при регулировании, зелёный в HOLD; ERROR синий при <=25mV (<=45mV в HOLD), оранжевый вне окна; активный TARGET синий, fault красный, stale значения серые. Цвет не заменяет режим и не является защитой. Средняя часть: rolling 5s min/max/PP из всех пришедших кадров (OUT учитывает interval_min/max; это не осциллограф), частота приёма, возраст последнего кадра, счётчики. Низ: события (смена режима, fault, target, PWM, boot, frozen, seq gap/reset, разрыв/возврат связи), при желании секундные снимки. Gap counter считает сообщения о gap/reset, не число потерянных пакетов. Старые значения помечаются как неактуальные через 2s без кадров; при разрыве очистка rolling окна, reconnect раз в 2s. Сводки и UI не являются защитой. Не делать вывод о безопасности по HOLD.

Клавиши: P пауза/возврат отрисовки (приём, таймер и запись продолжаются); Q/Esc выход; Space пауза/возврат автопрокрутки нижней области (приём и запись продолжаются); стрелки/PgUp/PgDn прокрутка, End к текущим событиям; S включить/выключить секундные снимки; G включить/выключить графики. Журнал в памяти ограничен 1000 строк, полные входящие JSONL записи по умолчанию сохраняются в monitor/charge05-data/s72-<timestamp>/s72-<timestamp>.jsonl (игнорируется Git), отдельная папка каждого запуска, без накопления между сессиями. Неполные/слишком большие записи отбрасываются с предупреждением. При необходимости:

    ./monitor/run --no-tunnel
    ./monitor/run --no-tunnel --log monitor/charge05-data/experiment.jsonl
    ./monitor/run --no-tunnel --no-log

При отсутствии туннеля запустить в другом терминале:

    ./monitor/run tunnel axon

Тесты: test_uart_tui.py в существующем discovery test_uart*.py; покрытие фрагментации TCP, JSONL, окна, null, stale, reconnect state, событий и паузы. Реальный терминал/SSH/OPI ещё требуют проверки.

## Время до HOLD

TO HOLD — время от наблюдаемого принятия новой уставки (short event на отпускании после debounce; либо наблюдаемый переход target) до первого кадра HOLD для этой уставки. При включении MCU target=0, поэтому отсчёт не включает boot/IDLE до начала регулирования. Повторная смена target отменяет прежний интервал и запускает новый. Игнорированное нажатие на максимальной уставке не перезапускает таймер. LIMIT входит во время регулирования. Если после HOLD регулятор снова вошёл в ADJUST/LIMIT, REHOLD измеряется отдельно, первичный результат сохраняется.

Используются UTC timestamps кадров на OPI, не время получения SSH/отрисовки. Это наблюдаемое время, не аппаратное измерение момента кнопки: события могут объединяться в кадре, UART и буферизация дают погрешность. Скачок часов назад, разрыв, пропуск seq/loop, пауза источника >=2s, невалидная строка, fault, reset/idle или boot прерывают незавершённый интервал. Обычный uint16 wrap не является reset. При подключении посреди регулирования без известного старта результат unknown. Пауза дисплея не останавливает таймер. После завершения результат остаётся на экране до новой уставки/reset/потери непрерывности; событие добавляется в журнал.

При включённом логировании рядом с исходным .jsonl автоматически пишется *-hold.jsonl: start_ts/end_ts, target_mv, reason (button/start/reacquire), status, duration_s (null при незавершённом интервале). Raw JSONL не меняется; --no-log отключает оба файла. Данные сохраняются только при подключённом клиенте.

## Снятые инструменты

Отдельные PIO Monitor/filter и внешний dashboard/collector удалены по указанию пользователя 13.12. Исторические версии доступны в [Git](https://github.com/naked-singularity/charge-05/tree/c0af0b8a8f60d388541efcd4274d300f3202e3d8). Если старый collector или отдельный контейнер запущен вне репозитория, остановить его на соответствующем хосте; не удалять общие сервисы или volumes. Уже настроенный UART0/bridge/tunnel не переустанавливать ради TUI.

## Автоматические отчёты

[Автотест](fb-autotest.md): обновить decoder на OPI штатным monitor-install.sh без overlay, запустить сервис. TUI автоматически создаёт отдельные raw/HOLD/summary при наблюдаемом TEST_START; закрывает при TEST_END/FAULT/разрыве. Общий лог продолжается, Q не обязателен между прогонами.

### Графики и имена отчётов

ASCII графики удалены по просьбе пользователя. G / --graphs запускают отдельное Qt окно, четыре графика OUT/TARGET/ADC extrema, I, P, PWM с 30s follow, pan/zoom и EMA аналоговых величин поверх raw. Штатный TUI без зависимостей; графики требуют optional venv и запись JSONL. [Установка и ACS712](acs712-bench-monitor.md).

Каждый отдельный прогон: `s72-<session>-<run>-auto.jsonl` (все принятые валидные кадры), `...-auto.summary.json` (статус и ссылки), `...-auto-hold.jsonl` (интервалы TO HOLD/REHOLD). Footer AUTO показывает последний/текущий файл. Для анализа присылать `*-auto.jsonl` и `*-auto.summary.json` каждого прогона с указанием нагрузки; HOLD sidecar необязателен, вычисляется из raw. Общий session JSONL нужен при проблеме до/после теста. Старые `*-test-*` отчёты совместимы. Файлы не переименовываются задним числом. Только клиент TUI изменён, `axon`/firmware обновлять не нужно.

CI 49086043436 PASS: 21 Python tests; mock terminal layout and colors, graphs and report names. Actual terminal appearance pending user check.

### Папка сессии (13.12)

Каждый запуск TUI при включённой записи создаёт уникальную папку `monitor/charge05-data/s72-<timestamp>/` (при совпадении имени добавляется номер). Общий raw/HOLD и все `*-auto.*` данного запуска остаются в ней, в том числе при нескольких автотестах или переподключении. `--log monitor/charge05-data/experiment.jsonl` теперь задаёт родительский каталог и имя raw внутри новой папки; не дописывает старый файл. `--no-log` не создаёт папку. Старые файлы не перемещаются. Footer и вывод после выхода показывают папку. Ручные тесты: присылать полный raw без `-hold`; авто: raw `*-auto.jsonl` и `*-auto.summary.json`; можно прислать папку архивом.

13.12: ACS712 monitoring update requires decoder on axon, no overlay or service reconfiguration. Current/power EST, ACS_SUM replaces ADJ for new packets. CI 49093053686 PASS; GUI actual display not tested.

## Единый Qt-монитор (актуально)

По запросу пользователя отдельное окно графиков и curses live display объединены. Запуск из корня: `~/.local/share/charge05-graphs/bin/python experiments/rev2-fb-bench/uart_tui.py --snapshots`. Предыдущий флаг `--graphs` оставлен совместимым, не открывает второго окна. Для терминала без Qt: `./monitor/run --terminal`. G в текстовом режиме удалён; отдельный `uart_graphs.py <log>` предназначен только для просмотра логов. Старые инструкции выше про отдельные графики, G и --no-log несовместимость с графиками исторические.

В Qt окно 1320×740, минимальный размер 940×560 (с учётом window manager). Разделители регулируются мышью. Слева текущие OUT/TARGET/I/P, ERROR/PWM/MODE/FAULT, TO HOLD/REHOLD, VGS/ACS/ADC/VDD/effective PWM, seq/loop/flags, rolling5s; справа 2×2 графики с raw, extrema, EMA; снизу журнал, состояние отчёта и папка. Follow/EMA/15–300s, pause P (только дисплей), S snapshots, Q выход с завершением отчётов. Один read-only QTcpSocket, 2s retry, State/Lines/отчёты те же. `--no-log` сохраняет графики в памяти, не создаёт файлов. Настройку OPI и прошивку не менять. 

[CI 49098151545](https://github.com/naked-singularity/charge-05/actions/runs/49098151545) PASS: 25 regression tests, 2 Qt offscreen tests, all AVR builds. Native Wayland appearance not tested.

## CLI и сброс сессии (актуально)

Из корня `./monitor/run` автоматически создаёт локальную `.venv` при первом запуске, открывает собственный SSH-туннель к axon (локальный 8765), запускает одно Qt окно; закрывает только свой туннель при выходе. Для существующего туннеля `./monitor/run --no-tunnel`. `./monitor/run init`, `./monitor/run install-opi axon`, `./monitor/run view FILE`, `./monitor/run --help`. Установка OPI не нужна при обновлении только клиента. Старые логи/venv остаются на месте. Скрипты и OPI файлы в monitor/scripts и monitor/opi. [CLI](../../monitor/README.md).

New session в нижней панели: завершение старых файлов, отдельный новый каталог, обнуление отображения, графиков, счётчиков, rolling и HOLD. TCP остаётся открытым; полная строка относится к сессии в которой завершена. При активном автотесте подтверждение, старый отчёт status=session reset, MCU продолжает работу; для нового полноценного автоотчёта нужен наблюдаемый TEST_START. --no-log сбрасывает только RAM. Не удаляет старые данные.

CI 49098966324 PASS (25 Python regression + 4 Qt smoke tests; all AVR builds). CLI shell syntax and --help checked; actual SSH host connection and local venv installation not exercised by CI.
