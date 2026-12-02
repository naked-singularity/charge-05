# Статус Rev.1

- Целевая ветка rev-1, main остаётся на историческом baseline a62b067704e9a4d862cabfaaa14f388d5c331b47.
- В Git импортированы последняя T1 firmware и GPIO monitor, схема EasyEDA JSON/netlist, GPIO reset/flash/backup/monitor workflow, tests и три исторических handoff.
- Firmware/monitor — исходные версии, подтверждено совпадение Git blob hash с проверенными SHA-256 копиями; алгоритм при импорте не менялся. Скрипты обвязки интегрированы: единая конфигурация, staging, flock и systemd. Аппаратно не проверены.
- C++ host simulation и 2 Python tests повторно пройдены в локальной среде. AVR build/CI, UART, загрузчик, реальная установка и EasyEDA import не подтверждены.
- Оригинальные SVG/PNG, фото и байты исходных ZIP недоступны при текущей интеграции; не заменены синтетическими исходниками.
- Открытые риски и последовательность испытаний: validation.md, roadmap.md. Точный GPIO/baud, знак ACS712, FB, обратный ток, защита БП и фактически установленная firmware неизвестны.
- Push в rev-1 разрешён пользователем; без force. Не изменять main.
