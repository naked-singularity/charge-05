# Charge-05 Rev.1.1 — модернизация

Контроллер существующей зарядки на Arduino Pro Mini, X9C103, ACS712, 7805 и Mean Well LRS-100-12. Цель — стабилизация и исследование текущего устройства без несогласованных изменений уставок и аппаратной схемы. Рабочая ветка `rev-1.1`, создана от завершённой исходной Rev.1. `main` и `rev-1` содержат оригинальную плату и оригинальную прошивку; [исходная Rev.1](https://github.com/naked-singularity/charge-05/tree/rev-1). Rev.1.1 объединяется с main только после подтверждения работы на БП и сбора/анализа данных. Следующая ревизия (вероятно Rev.2) определяется позже.

Схема `Charge-05_Rev1` описывает исходную плату без модернизации; в Rev.1.1 пока сохранена её топология, добавлена внешняя отладочная обвязка (не проверена физически).

## Документация

- [Правила для разработчиков и агентов](AGENTS.md)
- [Текущий статус](docs/status.md) · [Дорожная карта](docs/roadmap.md)
- [Архитектура](docs/architecture.md) · [Аппаратная часть](docs/hardware.md) · [Калибровка](docs/calibration.md)
- [Прошивка](docs/firmware.md) · [GPIO UART](docs/flashing.md) · [Телеметрия](docs/telemetry.md)
- [Проверки](docs/validation.md) · [Принятые решения](docs/decisions/README.md)
- [EasyEDA Standard](hardware/schematic/Charge-05_Rev1_EasyEDA.json) · [Изображение SVG](hardware/schematic/Charge-05_Rev1.svg) · [Netlist](hardware/netlist.txt) · [BOM](hardware/BOM.md)
- [Исторические handoff](docs/history/README.md) — не текущие инструкции.

## Разработка

На рабочей станции: PlatformIO, GNU Make, g++, Python 3.

```sh
python3 -m pip install -r monitor/requirements.txt
make test
make build
```

Для растрового экспорта схемы: `python3 -m pip install -r hardware/schematic/requirements.txt`, затем `make schematic-png`. PNG также публикуется как артефакт CI.

Orange Pi One собирает телеметрию T1 и прошивает готовый HEX через GPIO UART3 с PA6/C945. Установка и эксплуатация — в docs/flashing.md. USB не штатный интерфейс.

**Не прошивать автоматически.** Перед подключением UART исключить обход low-side ACS712 через внешнюю землю, проверить логические уровни и питание, состояние обратной связи и X9C при RESET. Перед первым flash выполнить резервное копирование и проверку на безопасной нагрузке. 8 A — программная уставка, а не аппаратная защита. Реальная плата и импорт EasyEDA ещё не проверены.
