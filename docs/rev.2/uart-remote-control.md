# S72 — двустороннее управление и автотест на Orange Pi One

13.12.2026. [ADR-0047](../decisions/0047-s72-host-autotest-uart.md). Только наблюдаемый стенд, не charger. Без АКБ/инвертора; выше 13.5V только ранее согласованный тест без нагрузки с DMM. Аппаратная OVP неизменна. Новая коммутация и надежность RX требуют физической проверки.

## Проводка

ATtiny404 SOIC-14, стенд (не production ADR-0021):
- PWM **PB1 (ножка 8)**, TCA0 WO1 default route, 12bit, прежний F_CPU/частота и RC 10k/10k/10uF. При выключенном стенде перенести PWM провод с PB3 (6) на PB1; PB3 теперь RX, не оставлять на нем RC.
- TX PB2 (7) open drain → OPI PA14 (header pin10), подтяжка только к 3.3V OPI. Не подавать 5V push-pull на OPI.
- RX PB3 (6), внутренние pull-up к VDD и INVEN. OPI PA13 (header pin8) → 10k → база C945; эмиттер → общий RET/GND; коллектор → PB3. Проверить выводы конкретного C945. Инверсия C945 компенсируется аппаратно. GND OPI header pin6 → ATtiny GND (14), RET; не соединять +5V и +3.3V. При включенном OPI idle TX около3.3V, коллектор LOW. При плохих фронтах внешний 4.7–10k от коллектора к +5V ATtiny; опционально 100k B-E для Hi-Z. Не подавать 5V на PA13.
- PA0 (10) UPDI, PA1 (11) VOUT ADC, PA2 (12) LED, PA3 (13) кнопка, PB0 (9/AIN11) ACS712, PA5 (3/AIN5) NTC pullup (датчик отключен); PA4 (2), PA6 (4), PA7 (5) свободны. R0=10k, Rlim=470Ω, Rpar1030k, OVP unchanged.
- Перед UPDI отключить обе UART линии, выключить питание для переноса проводов. Не соединять C945 collector с PB3 старой firmware (PWM). Не менять fuse. Сначала проверить PWM и OD TX при отключенном UART, закрытый PSU, без нагрузки. При отклонениях остановить.

Sources: [ATtiny204/404 datasheet](https://docs.rs-online.com/481c/A700000006494118.pdf), multiplexing table, default WO1 PB1; [OPI One pinout](https://deepbluembedded.com/orange-pi-one-pinout-datasheet-schematic/). USART erratum DS80000956 remains applicable.

## Установка

Из корня проверенной ветки:
    git pull --ff-only
    ./monitor/run install-opi axon --install-overlay

Старый uart3-rx-pullup.dts теперь включает PA13 TX и PA14 RX (pull-up сохранен). Явно обновить overlay при отключенном стенде. До установки проверить резервную копию /boot/armbianEnv.txt и отсутствие SPI1/stock uart3, после — user_overlays=uart3-rx-pullup ровно один раз; не удалять другие overlays. UART_DEVICE=/dev/ttyS3 в /etc/default/charge05-fb-monitor сохраняется; фактический номер проверить. Reboot axon, затем:
    ssh axon 'sudo grep -H -E "PA13|PA14" /sys/kernel/debug/pinctrl/*/pinmux-pins /sys/kernel/debug/pinctrl/*/pinconf-pins'
    ssh axon 'sudo systemctl enable --now charge05-fb-monitor.service'

Если debugfs не смонтирован, см. [UART setup](fb-bench-uart.md). Проверить PA13 TX idle ~3.3V, PA14 RX подтянут к 3.3V, исключить getty. Старый overlay использовал только PA14, обновление без --install-overlay недостаточно для TX. Далее Python обновлять без overlay/reboot.

    pio run -e s72-uart
    pio run -e s72-uart -t upload
    ./monitor/run

Upload только после успешной сборки/CI с отключенными UART, безопасным стендом; затем подключить по схеме при снятом питании. Rollback 132f08b требует вернуть PWM на PB3 и отключить C945 collector.

## Qt и OPI сценарий

Set target 12.0–14.5V шаг 0.1, STOP / IDLE, Run autotest (потолок — выбранное напряжение, default12V, старт только с IDLE). Верхняя уставка >13.5V и автотест требуют подтверждения. STOP сбрасывает target/PWM, не снимает latch и не отключает PSU. Ручная кнопка сохранена; принятое короткое/длинное нажатие отзывает remote ownership, отдельная декоративная вспышка квитанции удалена ради Flash, режимные/fault LED сохранены.

OPI выполняет 3 ramp до12V, IDLE между ними, далее +100mV до потолка, финальный IDLE. HOLD непрерывно9.2s (mode HOLD и error<=45mV), IDLE2.45s, timeout61s на стадию; при недостижении/потере данных/LIMIT/fault — остановка. Без перепрошивки для другого потолка. На 12V нагрузке только до12V; верхний тест без нагрузки. s72-autotest удален из активной сборки, сохранен в Git 132f08b. Terminal fallback read-only. New session не вращает активный host test. Существующий клиент записывает *-auto.jsonl, *-auto-hold.jsonl, *-auto.summary.json после наблюдаемого TEST_START; OPI добавляет test_source=opi (не сырые MCU test bits). Закрытие/разрыв Qt прерывает сценарий, reconnect не возобновляет его. Не unattended.

## Протокол и ограничения

UART 9600 8N1, TX v2 32B/CRC8. Flags byte30 bit5 RX capable, bit6 remote lease; CAL/ACS/NTC без изменений; legacy bit7/1–2 autotest только для чтения старых кадров. RX три байта A6, code, 255-code: 0 IDLE, 1..26 12.0..14.5V, 127 heartbeat. Остальные коды, неполные кадры, complement mismatch, UART frame/parity/overflow errors игнорируются. Partial timeout ~10–20ms. RX/TX poll в прежних 500us delay intervals; sync/complement не аутентификация. Boot commands отброшены. Только готовый калиброванный MCU без fault. Heartbeat не стартует и не меняет уставку. Remote lease 150 fast loops (~1.75s по старому cadence; измерить), при истечении target/PWM0. Fault checks 8/14.8V, latch, ADC, v5 regulator unchanged. Не независимая защита.

Bridge /dev/ttyS3, localhost:8765 over SSH. Строго SET mV, AUTO mV, STOP, PING (newline), один owner, не raw UART pass-through. Qt PING и UART heartbeat ~0.4s; client/fresh telemetry timeout2s, ack2s; no auto retry SET. На fault/reset/local button/disconnect/stale/gap/LIMIT terminate, STOP where appropriate or release and lease expiry. Не открывать порт наружу. Нет remote fault clear, raw PWM, прошивки или изменения порогов. STOP unconfirmed не означает отключение. MCU регулирует автономно.

## Проверки

f8f6d9b [CI49132200354](https://github.com/naked-singularity/charge-05/actions/runs/49132200354) PASS: 4088/4096 B Flash, 75/256 B static SRAM; locked2626B, 30 Python, 4 Qt smoke, C/legacy exact v5 comparison. Initial AVR trials4162/4100 B rejected. New RX costs212B vs main3876 / +42B vs auto4046; **no net Flash saving**, 8B free, scenarios no longer cost incremental MCU memory. Decorative ack removed; regulator unchanged. Runtime timing/stack and actual hardware not tested. Last verified unloaded14.5V at 132f08b. New autotest data mentioned but not available in attachments.

Physical gate, no batteries/no load:
1. PWM0 passive, manual 12V, long reset, UART telemetry, DMM with RX disconnected.
2. Power off, connect C945, Set12V, HOLD, STOP and confirmed IDLE. Local button takeover; disconnect Qt/network at12V, verify PWM0; separate RX-loss check at12V, measure lease time. No target on boot/reconnect. Stop at abnormal voltage/LIMIT/fault; no deliberate OVP. 
3. After pass, auto12V, then unloaded auto14.5V under observation and DMM. Send raw + HOLD + summary. If missed commands, inspect wiring/fronts/pullup, no automatic retries. No threshold changes or battery. 
