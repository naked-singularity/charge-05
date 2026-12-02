# Проверки Rev.1.1

Проверки ниже относятся к модернизированной прошивке и отладочным инструментам, которые до ADR-0011 ошибочно назывались Rev.1. Исходная Rev.1 проверяется отдельно; не переносить её результаты на Rev.1.1 и наоборот.

При импорте исходники T1 firmware и monitor сверены с историческими SHA-256/Git blob hashes. C++11 host simulation и Python parser/logger проверены в GitHub Actions (см. ниже). Это тесты точного импортированного firmware/monitor с Arduino заглушками, не AVR и не железо. EasyEDA JSON прочитан, 103 shape, netlist перенесён; не ERC и не проверка редактором. 
## CI

[Успешный запуск 46865932222](https://github.com/naked-singularity/charge-05/actions/runs/46865932222), commit 3f60e8036edbfc4692b9149924f2f74a200ab600. C++ simulation, 2 теста monitor и 6 tests/scripts (калибровка, JSON/netlist, профиль, синтаксис, имитация SSH/SCP и ошибки) — PASS. AVR: Atmel AVR 5.3.0, ATmega328P 8 MHz; Flash 9182/30720 B (29.9%), статическая RAM 298/2048 B (14.6%, не измерение стека). SVG восстановлен с оригинальным SHA-256 `17ccc7d64c38d4391a6f638fba3fbc0dbce2b9578079713e38bdc7c531c565d7`. Это не проверка EasyEDA/ERC и не аппаратные испытания.

## До физических операций (P0)

1. Отключить сеть и АКБ для монтажа/прозвонки, разрядить конденсаторы. Не работать на открытой сетевой части БП. Проверить предохранитель АКБ, надёжность FB и отсутствие обхода ACS712 через землю OPI/питания/периферии. При обходе не подключать напрямую, нужна развязка.
2. Перед подключением OPI проверить отдельный Buck: IN+/IN− на VIN+/PSU−, выход 5 V и стабильность при загрузке; выходы Buck и 7805 не объединять. Проверить 3.3 V TX/RX, VCC и частоту Pro Mini, C945 pinout, PA6/offset, UART overlay/tty, отсутствие getty/console. Не соединять шины питания.
3. Для проверки загрузчика обеспечить безопасное питание логики без силовой АКБ; исключить паразитную подпитку. RESET/bootloader оставляет БП без управления; проверить старую NVM X9C, напряжение при RESET и направление регулирования на безопасной нагрузке.
4. make check — программная диагностика, не аппаратное подтверждение. Принятый лог TX не проверяет RX и reset. После явного разрешения/безопасной конфигурации make probe (сброс), make backup, проверка HEX, make upload. avrdude verify включён; bootloader может ограничить чтение flash.
5. Сверить V/I мультиметром, знак ACS712, tap, режимы, LED, T1; проверить восстановление logger после успеха/ошибки. Не подключать батарею до удовлетворительной проверки. 8 A и ADC_RAIL/limited не являются независимым аппаратным отключением.

В docs/measurements фиксировать дату, оборудование, условия, точки, результаты и фотографии. Отдельно software-tested и hardware-verified.

### CI 46866514590

[Успешный запуск](https://github.com/naked-singularity/charge-05/actions/runs/46866514590), commit `2a16f19`: C++ simulation и 9 Python tests (включая освобождение UART и восстановление logger при ошибке с fake systemctl/avrdude и реальным flock), AVR build — Flash 9182 B, RAM 298 B, SVG→PNG и [артефакт](https://github.com/naked-singularity/charge-05/actions/runs/46866514590/artifacts/15597060697). PTY не эквивалентен физическому UART3.

### CI 46872711571

[Успешный запуск](https://github.com/naked-singularity/charge-05/actions/runs/46872711571), commit `8cc83c5`: C++ simulation, 3 теста monitor, 9 тестов scripts/contract; AVR build (9182 B Flash, 298 B RAM), PNG export — PASS. Новый тест Linux PTY запускает реальный monitor.py с pyserial, проверяет фрагментацию, silence/resume, отбрасывание суффикса длинной строки, пропуск seq, знак и завершение SIGTERM. HEX-тесты проверяют структуру и отсутствие SSH при невалидном входе. Системные команды flash координации остаются имитированными. Реальный UART/bootloader/плата не проверялись. MCU-код не изменён (blob 90eb3bf7969e671d3317adfdfedb323ed5df04a6).

При реорганизации рабочее содержимое firmware, monitor, scripts, config, тестов и исходной схемы перенесено без изменений из d255aad305520ab7ff8f123dbcd79476eb17f3b4. Новый CI запускается на rev-1.1; аппаратные проверки и сбор реальных данных остаются обязательными перед merge в main.
