# Charge-05 · Rev.2

Контроллер зарядного устройства на ATtiny404 и Mean Well LRS-100-12. Активная разработка — `rev-2`. Rev.1.1 прекращена без merge; её материалы доступны в [историческом снимке](https://github.com/naked-singularity/charge-05/tree/0eaacf4365ff0bde73ea36ea7477c1a54eff1cde).

**В корне пока только испытательная прошивка FB S72, не полноценный зарядный контроллер.** Не использовать с АКБ/инвертором; программные ограничения не заменяют физические защиты.

## PlatformIO

Открыть корень репозитория в VS Code + PlatformIO или использовать CLI:

    pio run
    pio run -e s72-uart-manual
    pio run -e s72-v4
    pio run -e s72-manual

| Профиль | Режим | UART |
|---|---|---|
| s72-uart (default) | Auto v4, тактовая кнопка | Open drain, 9600 |
| s72-uart-manual | ручной | Open drain, 9600 |
| s72-v4 | Auto v4 | нет |
| s72-manual | ручной | нет |

Основной `s72-uart` теперь только для PA3→кнопка→RET без прежнего pull-down. Другие три профиля пока сохраняют старый TTP223 и не подходят для монтажа с кнопкой. Основной ADC теперь 6.8k/2.2k (1%)/100nF (BENCH_ADC_NEW=1); остальные три профиля сохраняют старый 47k/10k и несовместимы с текущим монтажом. Новые профили на каждую правку не создаём. [Порядок проверки кнопки и ADC](docs/rev.2/fb-button-adc-stage.md).

SerialUPDI: /dev/ttyUSB0, 57600; проверить порт, F_CPU, VDD и gate RC. Не менять fuse. Перед Upload отсоединить прямой UART Orange Pi. [Подключение и мониторинг](docs/rev.2/fb-bench-uart.md), [SSH Monitor](docs/rev.2/fb-bench-platformio-monitor.md).

## Навигация

- [Статус](docs/status.md) · [Roadmap](docs/roadmap.md) · [ADR](docs/decisions/README.md) · [Проверки](docs/validation.md)
- [Архитектура](docs/architecture.md) · [Аппаратная часть](docs/hardware.md) · [Калибровка](docs/calibration.md)
- [Прошивка](docs/firmware.md) · [Загрузка](docs/flashing.md) · [Телеметрия](docs/telemetry.md)
- [Измерения](docs/measurements/README.md) · [Проектирование Rev.2](docs/rev.2/README.md) · [Аудит](docs/audit-2026-12-12.md)

`src/` — стендовый код; `include/` — чистые функции управления и UART; `test/host/` — тесты C; `experiments/rev2-fb-bench/` — инструменты OPI и Python-тесты; `docs/rev.2/` — электрический проект, монтаж и обсуждения. Производные схемы могут отставать от ADR-0028; проверить перед сборкой.

Основной s72-uart использует INTREF и двухточечную калибровку, проверенную в независимой третьей точке; ADC_CALIBRATED=1 разрешает контролируемые испытания FB без АКБ/инвертора. Для повторной калибровки установить ADC_CALIBRATED=0. UART v2 требует обновить декодер на OPI. [Калибровка](docs/calibration.md).
