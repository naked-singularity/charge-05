# S72 — односторонний Open Drain UART, без внешних резисторов

2026-12-12. Пользователь согласовал вариант с внутренней подтяжкой Orange Pi One. Только стенд, не основная Rev.2. Adaptive FB v1 ([описание](adaptive-fb-v1.md)), пороги 8.0/13.8 V, target 12.0–13.5 V, PWM/UPDI/ADC неизменны. OLED исключён по ADR-0030. Единственный профиль s72-uart сохраняет PA4/PA5 и VOUT, PA6 не используется.

## OPI (Armbian)

До соединения сигнала и при выключенном/отсоединённом стенде:
1. Проверить отсутствие SPI1/другого владельца PA14, остановить другие UART monitor/getty. В /boot/armbianEnv.txt убрать штатный uart3 из overlays, если он был, чтобы не было двух overlay на одни пины. Не отключать остальные нужные overlays.
2. Скопировать uart3-rx-pullup.dts из monitor/opi на OPI; sudo armbian-add-overlay uart3-rx-pullup.dts; проверить user_overlays=uart3-rx-pullup, reboot. Overlay включает UART3, только PA14 mux uart3 с bias-pull-up (3.3V), PA13 TX не используется. Требуется Armbian H3 DT с символами pio/uart3; если не компилируется/не применён, не соединять. Не пытаться менять pull через gpiod при UART mux.
3. ls -l /dev/ttyS*; sudo mount -t debugfs debugfs /sys/kernel/debug (если не смонтирован); sudo grep -H PA14 /sys/kernel/debug/pinctrl/*/pinmux-pins /sys/kernel/debug/pinctrl/*/pinconf-pins. Проверить UART3 и pull-up; на физическом pin10 относительно pin6 DMM должен показать ~3.3V без MCU. Нумерация /dev/ttyS3 предполагается, проверить. Если pull не включён или фронты слабые — не подключать 5V push-pull, решить DT либо использовать внешний 4.7k к 3.3V.
4. При необходимости sudo systemctl stop serial-getty@ttyS3.service; sudo fuser -v /dev/ttyS3. Не использовать старый T1 monitor.

## MCU и подключение

Собрать pio run -e s72-uart. HEX .pio/build/s72-uart/firmware.hex. F_CPU=20MHz, gate pull-down=10k; VDD компенсируется по INTREF. При другом fuse согласовать F_CPU, не менять fuse. Использовать прежний UPDI workflow с verify; отключить UART провод при первой прошивке/при смене на неизвестную firmware. Не менять fuse. Сначала без АКБ, инвертора и открытой сетевой стороны.
USART0 ODME, TXEN, DIR PB2=0 по errata DS80000956; PIN2CTRL=0 (без 5V pull), RXEN=0. PB2 pin7 → Orange Pi One PA14 pin10. GND pin14 → OPI pin6 (PSU−). UPDI PA0 pin10 остаётся программатору. Не соединять 5V/3.3V; OPI TX не подключать. Перед прямым соединением проверить PB2 с тестовым 10k на GND (опциональный временный резистор, без OPI): ни idle, ни передача не должны поднимать PB2 к 5V. Лучше осциллограф; DMM не доказывает отсутствие кратких выбросов. Убедиться, что оба устройства имеют безопасную общую низковольтную землю, питание стабильно, нет обхода ACS712. Соединять при снятом питании, включать OPI и MCU; не оставлять провод при длительном отключении одной стороны, возможен backfeed. Для постоянной прямой связи использовать только проверенные Open Drain builds; неверная firmware может повредить H3.

## Запись

На OPI из каталога monitor/opi:
    sudo stty -F /dev/ttyS3 9600 cs8 -cstopb -parenb -crtscts -ixon -ixoff raw -echo clocal cread
    sudo python3 -u uart_decode.py < /dev/ttyS3 | tee -a s72.jsonl
Если нет прав на redirect, использовать sudo sh -c 'python3 -u uart_decode.py < /dev/ttyS3' | tee -a s72.jsonl. Остановить Ctrl-C. Не cat бинарные кадры. Python stdlib; CRC-8, поиск sync, JSONL с UTC временем приёма, sequence gap (при reset также меняется seq). Logs не коммитить. UART 9600 8N1.

## Данные

Исторический v1 (первые 24 payload bytes сохранены в v2): 27 B кадр A5 5A + 10 LE u16: seq, loop, OUT mV, target mV, PWM counts, ADC sum, GATE mV, ADJ mV, interval min/max mV; 4 u8 mode (бит7 startup), fault (0 none/1 overvolt/2 low/3 ADC), events (bits 0 short/1 long/2 mode/3 target/4 fault/5 PWM), settled; CRC-8/ATM poly 0x07 init 0, payload only. UINT16_MAX = missing. Snapshot примерно каждые 5 циклов (~50ms + ADC), раньше при событиях; события объединяются пока передатчик занят. min/max всех валидных VOUT samples между кадрами, не осциллограф; raw/OUT last valid frozen при fault, raw null при ADC fault; target/duty pre-fault, effective PWM=0, PSU не выключается. GATE/ADJ диагностические, чередуются каждые 5 циклов, null до первого замера и при ADC timeout. loop 16-bit wraps, время не точное wall clock; timestamp host. CRC ошибки stderr, seq gaps помогают выявить пропуски, не гарантируют отсутствие потерянных событий. Никаких UART blocking waits: один байт при DRE в 500us шагах существующей ~10ms задержки; управление/OVP до diagnostics, CRC/ADC/loop timing проверить физически. Не использовать telemetry как защиту.

## Проверка

CI включает прежние HOST_TEST + AVR builds, UART profiles и decoder tests. Первая реализация 6701e73: CI 48923192498 полностью PASS, auto UART 2600/4096 B Flash и 58/256 B static SRAM, manual UART 1976 B / 56 B, все 6 AVR profiles и 3 decoder tests PASS. Увеличение частоты до ~20Hz и PWM event проверяются отдельным CI; аппаратные тесты не проводились. После сборки проверить flash <=4096 и SRAM+stack <=256. Сначала проверить ~3.3V idle и декодирование на коротком проводе, затем DMM VOUT/ADJ/VGS, 0↔3.5 A, при устойчивости 3.5↔7 A в рамках 100 W; сравнить с предыдущими замерами Auto v4. Внешняя подтяжка 4.7k к 3.3V — только запасной вариант. 
Источники: [Microchip errata](https://www.microchip.com/DS80000956), [Armbian overlays](https://docs.armbian.com/User-Guide_Allwinner_overlays/).

## Историческая сборка 12.12

- CI [48923361949](https://github.com/naked-singularity/charge-05/actions/runs/48923361949), firmware e336429: fb-bench PASS (host regression 10/15/47k, 4 decoder tests, all 6 AVR profiles); s72-uart 2652/4096 B Flash, 60/256 B static SRAM; manual 2018/4096 B, 58/256 B; OLED unchanged 3956/69 B. [HEX artifact](https://github.com/naked-singularity/charge-05/actions/runs/48923361949/artifacts/16594029068). Timing, stack, electrical pull-up, actual VDD/F_CPU and physical testing remain unverified.

## Upload через PlatformIO / VS Code

Открывать корень репозитория как проект PlatformIO. Общая секция `[env]` задаёт SerialUPDI (`serialupdi`, 57600 бод, `/dev/ttyUSB0` по умолчанию) для единственного s72-uart. Используется штатный AVRDUDE из `atmelmegaavr@1.10.0`, не UART логирования Orange Pi. Проверить фактический порт (`pio device list`, `ls -l /dev/serial/by-id/`) и права доступа; на Manjaro обычно группа `uucp`. В VS Code выбрать s72-uart → General → Upload. Из корня репозитория эквивалент: `pio run -e s72-uart -t upload`; другой порт можно задать `--upload-port /dev/ttyUSB1`. Не запускать Set Fuses / Burn Bootloader. Перед Upload отключить прямое соединение PB2→OPI и перевести стенд в безопасное состояние без АКБ/инвертора, как описано выше; не подключать PB2 к OPI с неизвестной или push-pull прошивкой. Реальное программирование и verify через PlatformIO пока не проверены.

## UART TUI

[Установка SSH-моста и ежедневная работа](fb-bench-platformio-monitor.md). Systemd-мост и ручной uart_decode.py не должны читать UART одновременно. Upload остаётся отдельным.

**Актуально:** тактовая кнопка PA3–RET без внешнего pull-down, ADC 6.8k/2.2k/100nF с INTREF и двухточечной калибровкой. Старые аппаратные варианты и firmware profiles удалены 13.12. [Этап кнопки и ADC](fb-button-adc-stage.md).

## Диагностические ADC входы

PA4/AIN4 (SOIC pin2) через последовательный 1k → FB_GATE (после PWM RC); PA5/AIN5 (pin3) через 1k → ADJ на стороне LRS до Rlim 2.2k. GND/RET pin14. 1k вместо 10k допустим после проверки напряжений 0..VDD; это не делитель/защита. Не менять RC или Rlim; подключать при снятом питании, исключить backfeed при пропадании VDD. Незадействованные входы плавают, их показания недействительны. Пользователь подтвердил, что ранее PA4/PA5 не были подключены. Сравнить DMM после подключения.

## INTREF UART v2

Основной s72-uart: A5 5B, 32 bytes. Первые 24 payload bytes идентичны v1; затем LE u16 vdd_mv, LE u16 intref_sum (16 samples), u8 flags (bit0 ADC_CALIBRATED), CRC8 over all 29 payload bytes. Sentinel 65535; v1 A5 5A/27 bytes только исторический формат. Decoder автоматически читает оба; старый OPI decoder не читает v2. Обновить только decoder на существующем OPI, не сбрасывать UART0/overlay/service config: из корня repo `scp monitor/opi/uart_decode.py axon:/tmp/charge05-uart-decode.py`, затем `ssh -t axon 'sudo install -m 0644 /tmp/charge05-uart-decode.py /usr/local/lib/charge05-fb-monitor/uart_decode.py && sudo systemctl restart charge05-fb-monitor.service'`. Использовать фактический SSH host alias. Перезапустить TUI. JSONL добавляет vdd_mv/intref_sum/adc_calibrated (null для v1); TUI показывает также adc_sum. [Калибровка](../calibration.md). UART sample rate и ADC timing требуют измерения; не менять прямое OD подключение.

Актуальный ADC s72-uart: 6.8k/2.2k (1%)/100nF, INTREF_MV=2498. UART v2 wire contract не изменён, повторно обновлять OPI decoder не нужно.

## ACS712 extension (current firmware)

[ADR-0042](../decisions/0042-s72-acs712-diagnostic.md): byte30 bit3 identifies word16 raw current ADC sum4 instead of ADJ mV. PB0/AIN11 pin9 replaces PA5 diagnostics (initial PA7/pin5 superseded), GATE retained. 32B/CRC/baud unchanged. **Update decoder on OPI before new firmware**; previous no-update statements are historical. See [setup](acs712-bench-monitor.md).

## New bidirectional trial (supersedes old pin map only after verified build)

[ADR-0047](../decisions/0047-s72-host-autotest.md): default TCA WO1 PB1 (8) PWM, PB2 (7) OD TX unchanged, PB3 (6) inverted RX via C945. UART0 on axon remains configured; no UART3 overlay. Disconnect both signals for programming or OPI reboot. See ADR for exact wiring and test sequence. Do not connect C945 collector while old PWM firmware/pin wire remains at PB3.
