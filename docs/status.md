# Статус Rev.1

- Целевая ветка rev-1, main остаётся на историческом baseline a62b067704e9a4d862cabfaaa14f388d5c331b47.
- В Git импортированы последняя T1 firmware и GPIO monitor, схема EasyEDA JSON/netlist/SVG, GPIO reset/flash/backup/monitor workflow, tests и три исторических handoff.
- Firmware/monitor — исходные версии, подтверждено совпадение Git blob hash с проверенными SHA-256 копиями; алгоритм при импорте не менялся. Скрипты обвязки интегрированы: единая конфигурация, staging, flock и systemd. Аппаратно не проверены.
- CI на коммите 3f60e8036edbfc4692b9149924f2f74a200ab600 прошёл полностью: C++ host simulation, 8 Python tests, AVR build (Flash 9182/30720 B, RAM 298/2048 B). UART, загрузчик, реальная установка и EasyEDA import не подтверждены.
- SVG восстановлен с совпадающим SHA-256. PNG генерируется из SVG как производный артефакт; исторический PNG, фото и полные ZIP недоступны побайтно.
- Открытые риски и последовательность испытаний: validation.md, roadmap.md. Точный GPIO/baud, знак ACS712, FB, обратный ток, защита БП и фактически установленная firmware неизвестны.
- Push в rev-1 разрешён пользователем; без force. Не изменять main.
