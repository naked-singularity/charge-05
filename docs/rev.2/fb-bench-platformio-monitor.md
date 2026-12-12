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
