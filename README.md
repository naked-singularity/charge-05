# Charge-05 · Rev.2

Контроллер зарядного устройства на ATtiny404 и Mean Well LRS-100-12. Активная разработка — `rev-2`. Rev.1.1 прекращена без merge; её материалы доступны в [историческом снимке](https://github.com/naked-singularity/charge-05/tree/0eaacf4365ff0bde73ea36ea7477c1a54eff1cde).

**В корне пока только испытательная прошивка FB S72, не полноценный зарядный контроллер.** Не использовать с АКБ/инвертором; программные ограничения не заменяют физические защиты.

## PlatformIO

Открыть корень репозитория в VS Code + PlatformIO или использовать CLI:

    pio run

Единственный профиль `s72-uart` ([двусторонний UART](docs/decisions/0047-s72-host-autotest.md)): упрощённый Adaptive FB v5, частично проверенный на стенде ([сравнение и испытания](docs/rev.2/fb-simplification.md); [v5 baseline](docs/rev.2/adaptive-fb-v5.md)), active-low кнопка PA3–RET, ADC 6.8k/2.2k/100nF с INTREF, Open Drain UART v2. Остальные варианты удалены из активного дерева, сохранены в [Git](https://github.com/naked-singularity/charge-05/tree/c0af0b8a8f60d388541efcd4274d300f3202e3d8). [Кнопка и ADC](docs/rev.2/fb-button-adc-stage.md).

SerialUPDI: /dev/ttyUSB0, 57600; проверить порт, F_CPU, VDD и gate RC. Не менять fuse. При штатном Upload текущего s72-uart на уже проверенной разводке PB1 PWM/PB2 OD TX/PB3 RX через C945 UART можно оставить подключённым, если оба устройства стабильно запитаны; завершить удалённое управление. При первой смене разводки, неизвестном коде или обесточивании отсоединить сигналы. [Подключение и мониторинг](docs/rev.2/fb-bench-uart.md), [UART TUI](docs/rev.2/fb-bench-platformio-monitor.md).

## Навигация

- [Статус](docs/status.md) · [Продолжение стенда](docs/rev.2/bench-handoff.md) · [Roadmap](docs/roadmap.md) · [ADR](docs/decisions/README.md) · [Проверки](docs/validation.md)
- [Архитектура](docs/architecture.md) · [Аппаратная часть](docs/hardware.md) · [Калибровка](docs/calibration.md)
- [Прошивка](docs/firmware.md) · [Загрузка](docs/flashing.md) · [Телеметрия](docs/telemetry.md)
- [Измерения](docs/measurements/README.md) · [Проектирование Rev.2](docs/rev.2/README.md) · [Аудит](docs/audit-2026-12-12.md)

`src/` — стендовый код; `include/` — чистые функции управления и UART; `test/host/` — тесты C; `monitor/` — единый Qt monitor, CLI, OPI bridge/decoder, скрипты и Python-тесты; `docs/rev.2/` — электрический проект, монтаж и обсуждения. Производные схемы могут отставать от ADR-0028; проверить перед сборкой.

Основной s72-uart использует INTREF и двухточечную калибровку, проверенную в независимой третьей точке; ADC_CALIBRATED=1 разрешает контролируемые испытания FB без АКБ/инвертора. Для повторной калибровки установить ADC_CALIBRATED=0. UART v2 требует обновить декодер на OPI. [Калибровка](docs/calibration.md).

## Мониторинг

Запуск из корня (Qt, локальная .venv и SSH к axon автоматически):

    ./monitor/run

UART bridge/SSH обязательны; PlatformIO используется только для сборки и UPDI. TUI создаёт отдельную папку `monitor/charge05-data/s72-<timestamp>/` для каждого запуска и сохраняет raw JSONL, HOLD и все автотесты внутри. [Инструкция](docs/rev.2/fb-bench-platformio-monitor.md).

Автотесты выполняются на axon из Qt-монитора: Set voltage, Run autotest, STOP / PWM 0, Export ZIP. Обновить OPI bridge и проверить RX после прошивки. По умолчанию 10.0V для UART v4 (12.0V для старых версий); верхний диапазон только без нагрузки. [ADR-0047](docs/decisions/0047-s72-host-autotest.md).

Единое Qt-окно: значения, графики 2×2, управление отображением и журнал. `--terminal` — текстовый запасной режим без графиков, `*-auto.jsonl` + `*-auto.summary.json` — отдельные отчёты каждого автотеста. [Подробности](docs/rev.2/fb-bench-platformio-monitor.md).

ACS712-20A diagnostic: PB0/pin9 (AIN11), bench-specific current calibration and raw ADC, requires decoder update on axon; [подключение, калибровка и графики](docs/rev.2/acs712-bench-monitor.md).

`./monitor/run --help`, `./monitor/run init`, `./monitor/run --no-tunnel` (существующий туннель), `./monitor/run --terminal` (без Qt). Кнопка **New session** завершает предыдущие отчёты и начинает новую запись без перезапуска/сброса MCU. [CLI и структура](monitor/README.md). Старые логи и venv остаются на прежних местах.

NTC TTC05103 on PA5/pin3 (AIN5), 10k/0.1uF divider, EST temperature replaces VGS in new UART records. Update axon decoder and local monitor before upload. [v5/NTC](docs/rev.2/adaptive-fb-v5.md).

Промежуточный проверенный стенд FB: [базовая версия и результаты](docs/rev.2/fb-intermediate-baseline.md), 13.12.2026. Не финальная зарядная прошивка.

## reticul-A1 (пилот независимой диагностики)

[Актуальная схема, карта подключения и порядок прошивки](docs/rev.2/analog-cc-cv/reticul-A1-pilot.md). Основной ATtiny404 остаётся на 5 В.
