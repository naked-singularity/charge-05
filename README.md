# Charge-05 Rev.1 — исходное устройство

Зафиксированная без изменений первоначальная плата: Arduino Pro Mini, X9C103, ACS712, 7805 и Mean Well LRS-100-12. Rev.1 завершает обратный инжиниринг и документирование. `src/main.cpp`, библиотека `DigiPotX9Cxxx` и `platformio.ini` совпадают с исходным Git-коммитом `a62b067704e9a4d862cabfaaa14f388d5c331b47`. Функциональных изменений нет.

**main — завершённая Rev.1.** Дальнейшая разработка: [rev-1.1](https://github.com/naked-singularity/charge-05/tree/rev-1.1). Не применять её инструкции к исходному firmware: в Rev.1 нет T1, нового драйвера X9C, Orange Pi workflow и новой индикации.

## Документация

- [Правила](AGENTS.md) · [Статус](docs/status.md) · [Дорожная карта](docs/roadmap.md) · [Решения](docs/decisions/README.md)
- [Архитектура](docs/architecture.md) · [Аппаратная часть](docs/hardware.md) · [Оригинальная прошивка](docs/firmware.md) · [Калибровка](docs/calibration.md)
- [EasyEDA](hardware/schematic/Charge-05_Rev1_EasyEDA.json) · [SVG](hardware/schematic/Charge-05_Rev1.svg) · [Netlist](hardware/netlist.txt) · [BOM](hardware/BOM.md)
- [Проверки](docs/validation.md) · [История](docs/history/README.md)

Сборка оригинального кода: `pio run -e pro8MHzatmega328` (или `make build`). Экспорт изображения: `python3 -m pip install -r hardware/schematic/requirements.txt`, `make schematic-png`. Исходная прошивка описана, но не исправлена; не воспринимать сборку как подтверждение безопасности или разрешение прошивать устройство. Неизвестные соединения/параметры отмечены в документации.
