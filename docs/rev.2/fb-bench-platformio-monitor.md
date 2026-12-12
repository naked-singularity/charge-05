# PlatformIO Monitor через Orange Pi — стенд FB S72

Только стенд. Upload остаётся SerialUPDI/CH340G (PA0, /dev/ttyUSB0, 57600); Monitor получает декодированный JSONL по отдельному пути PB2→PA14 UART3 (9600 8N1)→uart_bridge.py→SSH→socket://127.0.0.1:8765. Прошивка, GPIO, fuse и уставки не изменены. TCP слушает только loopback на обоих хостах; входящие байты клиентов отбрасываются, UART открыт только на чтение. Сервис читает UART без Monitor, без накопления истории; медленный клиент отключается вместо блокировки. log2file пишет локальный файл (*.log исключены Git). До 8 клиентов; CRC/JSONL и seq_gap прежние. Не защита зарядки.

## 1. Установка с рабочей станции

Из корня репозитория на актуальной rev-2 (скрипты остаются в каталоге инструментов):

    cd experiments/rev2-fb-bench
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

Оставить терминал открытым. VS Code → PlatformIO → Project Tasks → s72-uart (или s72-uart-manual) → General → Monitor. Альтернатива: pio device monitor -e s72-uart из корня репозитория. PIO использует socket://127.0.0.1:8765; скорость физического UART задана сервисом. Ожидаются строки JSONL, поля описаны в fb-bench-uart.md. log2file сохраняет platformio-device-monitor-*.log локально; не коммитить. Сервис не записывает файлы на OPI; при отключённом Monitor строки не сохраняются.

Upload через General → Upload использует прежний /dev/ttyUSB0 и не конкурирует с Monitor. VS Code может остановить Monitor во время Upload; открыть снова после безопасного подключения. SSH-туннель оставлять открытым; Ctrl-C останавливает только туннель. При обрыве SSH заново запустить скрипт, затем Monitor. Не использовать Set Fuses/Burn Bootloader. После прошивки проверить ODME/уровни согласно UART инструкции. Если Monitor пуст, проверить профиль (только UART передают логи), питание, PA14/pull-up, соединение, журнал сервиса. Connection refused: проверить сервис, SSH-туннель, свободный TCP 8765 на рабочей станции и разрешённый SSH LocalForward. Порт 8765 выбран для инструмента; при конфликте согласованно менять обе стороны и platformio.ini.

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

## Читаемый Monitor (s72_summary)

Пользователь подтвердил работу UART0 и появление JSONL в PIO после перезапуска Monitor. В присланном фрагменте 45 последовательных кадров за 2.391366 s между первым и последним (18.40 кадров/s), без seq_gap, HOLD/NONE, OUT=12333 mV, SET=12300 mV, PWM=2632/4096. Gate=3598–3823 mV, ADJ=3374–3656 mV (показания ADC, не независимое подтверждение точности). Права и UART0 работали в момент опыта, проверка после reboot не подтверждена.

Для обоих существующих UART profiles включён локальный фильтр s72_summary. Сначала direct и log2file сохраняют весь входящий JSONL, затем фильтр показывает компактную строку примерно каждую секунду по timestamps OPI и диапазоны VGS/ADJ за этот интервал; PP вычислен из всех interval_min/max и out_mv, n — число полученных кадров. События MCU, смена PWM/target/mode/fault/boot и ненулевой seq_gap выводятся немедленно; seq_gap может означать reset, не только пропуск. Нет отдельного таймера: при отсутствии кадров новые сводки не появляются. Не считать отсутствие предупреждений доказательством исправности связи. Полная детализация остаётся в файле log2file (место зависит от PIO Core, см. путь в выводе старта Monitor). Сохраняются только данные, полученные клиентом во время подключения.

Обновить рабочую копию rev-2 и перезапустить Monitor. OPI, прошивку, SSH и Upload не менять. Для временного просмотра полного JSONL из корня:

    pio device monitor -e s72-uart -f direct -f log2file

Фильтр обработки расположен в experiments/rev2-fb-bench/monitor/filter_s72_summary.py. PlatformIO custom filter API: https://docs.platformio.org/en/latest/core/userguide/device/cmd_monitor.html. Тесты проверяют фрагментацию входа, интервальные min/max, события, пропуски и null. Реальное отображение PIO после обновления ещё не проверено.

## Отдельный TUI на рабочей станции

Из корня rev-2 при уже работающем SSH-туннеле:

    python3 experiments/rev2-fb-bench/uart_tui.py

Не требует pip, использует curses/stdlib, рекомендуемый размер >= 100x30 (минимум 60x19, при узком окне длинные поля обрезаются). Один дополнительный TCP-клиент; может работать одновременно с PIO Monitor и Upload (с прежними правилами безопасного физического соединения). Ничего не отправляет MCU. OPI service, прошивка, PlatformIO config не меняются.

Верх: последние OUT/SET/error/PWM, mode/fault, VGS/ADJ, ADC, effective PWM, boot/frozen/settled и sequence. Средняя часть: rolling 5s min/max/PP из всех пришедших кадров (OUT учитывает interval_min/max; это не осциллограф), частота приёма, возраст последнего кадра, счётчики. Низ: события (смена режима, fault, target, PWM, boot, frozen, seq gap/reset, разрыв/возврат связи), при желании секундные снимки. Gap counter считает сообщения о gap/reset, не число потерянных пакетов. Старые значения помечаются как неактуальные через 2s без кадров; при разрыве очистка rolling окна, reconnect раз в 2s. Сводки и UI не являются защитой. Не делать вывод о безопасности по HOLD.

Клавиши: Q/Esc выход; Space пауза/возврат автопрокрутки нижней области (приём и запись продолжаются); стрелки/PgUp/PgDn прокрутка, End к текущим событиям; S включить/выключить секундные снимки. Журнал в памяти ограничен 1000 строк, полные входящие JSONL записи по умолчанию сохраняются в charge05-data/s72-*.jsonl (игнорируется Git), без накопления между сессиями. Неполные/слишком большие записи отбрасываются с предупреждением. При необходимости:

    python3 experiments/rev2-fb-bench/uart_tui.py --snapshots
    python3 experiments/rev2-fb-bench/uart_tui.py --log charge05-data/experiment.jsonl
    python3 experiments/rev2-fb-bench/uart_tui.py --no-log

При отсутствии туннеля запустить в другом терминале:

    bash experiments/rev2-fb-bench/monitor-tunnel.sh axon

Тесты: test_uart_tui.py в существующем discovery test_uart*.py; покрытие фрагментации TCP, JSONL, окна, null, stale, reconnect state, событий и паузы. Реальный терминал/SSH/OPI ещё требуют проверки.

## Grafana: полный поток измерений через VictoriaMetrics

Существующий UART-мост остаётся единственным читателем UART. Независимый клиент uart_grafana.py подключается к TCP 8765 через уже открытый SSH-туннель (или локально на OPI); сохраняет все полученные полные JSONL строки на диск, параллельно пакетами отправляет числовые метрики с исходными UTC timestamp в миллисекундах в VictoriaMetrics single-node /api/v1/import. Без pip. Не меняет прошивку, мост, UART или PIO. При недоступности базы запись продолжается, uploader повторяет batch; после остановки/ошибки при необходимости replay исходного файла. Повторная отправка может создать дубли одинаковых timestamp; не импортировать повторно без необходимости. HTTP success не гарантирует отсутствие ошибок парсинга на стороне VM, проверять vm_rows_invalid_total и запросы. Нет сохранённого checkpoint между процессами; сырые файлы остаются источником для повторного импорта. Не писать несколько collectors с одинаковым bench на один источник. Null пропускаются; mode/fault -1 unknown. Boot/frozen и event flags 0/1. Target=0 означает выключенную уставку, не 0V на выходе. Seq_gap может быть reset. История только во время получения пакетов. Не использовать Grafana как защиту.

### Установка

Если уже есть VictoriaMetrics single-node, использовать его HTTP base URL. VictoriaLogs не является хранилищем этих Prometheus-метрик. Иначе на машине сборщика, из корня:

    docker compose -f experiments/rev2-fb-bench/grafana/compose.yaml up -d

Опциональный экземпляр хранит данные 30d в named volume и по умолчанию публикует только localhost:8428. Для существующей удалённой Grafana предпочтительно запустить compose на её сервере, задать VM_BIND_IP=<реальный LAN IP сервера> перед docker compose up -d и ограничить доступ firewall до доверенных хостов; тогда и Grafana, и collector используют http://<LAN IP сервера>:8428. VM_IMAGE позволяет выбрать актуальный поддерживаемый тег образа, по умолчанию фиксирован известный v1.123.0. Не использовать открытый LAN endpoint в недоверенной сети. Если Grafana в отдельном Docker контейнере/на другом хосте, localhost внутри Grafana не является localhost сборщика: использовать общую Docker сеть (http://victoria-metrics:8428) или существующий защищённый LAN endpoint VM; не открывать неаутентифицированный порт в интернет. При занятом 8428 использовать действующую VM либо изменить mapping.

При активном SSH-туннеле:

    python3 experiments/rev2-fb-bench/uart_grafana.py --vm-url http://127.0.0.1:8428

Если VM на другом сервере, заменить URL на реально доступный для сборщика. На OPI можно запускать этот же скрипт напрямую (без туннеля), но нужен доступ до VM и диск для логов; не требуется root. По умолчанию новый charge05-data/grafana-s72-*.jsonl, путь печатается. --log PATH задаёт новый файл. --bench LABEL отличает стенды. Восстановление исторических логов TUI/collector:

    python3 experiments/rev2-fb-bench/uart_grafana.py --vm-url http://127.0.0.1:8428 --replay charge05-data/s72-EXAMPLE.jsonl

В Grafana: Connections → Data sources → Add data source → Prometheus. URL базы, доступный именно серверу Grafana (не браузеру), Save & test. Затем Dashboards → New → Import → Upload JSON file → experiments/rev2-fb-bench/grafana/dashboard.json → выбрать datasource → Import. Bench=s72. Last 5 minutes, обновление 1s (если Grafana ограничивает минимум, выбрать 5s или изменить min_refresh_interval осознанно). Zoom 10–30s для детализации. Графики используют диапазонные min/max/avg и 100ms минимальный шаг; хранение всех кадров не означает показ всех точек при широком диапазоне. В частности OUT min/max из interval_min/max, события max_over_time. Полные данные остаются в JSONL. Если No data: проверить часы OPI и диапазон, bench, URL и query charge05_out_volts{bench="s72"} в Explore. Проверка с VM: curl -G http://127.0.0.1:8428/api/v1/query --data-urlencode 'query=charge05_out_volts{bench="s72"}'. Остановить collector Ctrl-C. Docker compose down не удаляет volume без -v.

Документация: https://docs.victoriametrics.com/victoriametrics/ , https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/ . Проверка реального Grafana/VM и OPI открыта.

INTREF TUI: минимальный размер 60×20, ADC_SUM и INTREF_SUM выведены полностью в двух колонках, VDD/CAL и EFFECTIVE PWM ниже. Для старых JSONL отсутствующие поля `--`. Firmware/OPI обновлять ради этой правки не нужно.

TUI: клавиша `P` замораживает весь экран (DISPLAY PAUSED), приём и JSONL запись продолжаются. Выделить текст средствами терминала и скопировать, затем `P` для возврата live. `Space` по-прежнему управляет только event log. Во время паузы видимые значения намеренно устаревшие; не использовать для контроля безопасности. `Q` завершает приложение. Размер окна менять после снятия паузы.
