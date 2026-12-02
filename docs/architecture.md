# Архитектура Rev.1

```text
Рабочая станция: Git + PlatformIO + тесты → HEX
                     │ SSH/SCP
Orange Pi One:       │ avrdude / monitor.py / systemd
                     ├─ UART3 TX/RX (9600 T1, bootloader отдельно)
                     └─ PA6 → C945 → RESET Arduino
Arduino Pro Mini:    ADC A2/A3 → регулятор → X9C103 → LRS-100-12
                     └─ T1 + LED; автономен от OPI
Mean Well и инвертор ── общая шина батареи, отдельные ветви тока
```

ACS712 измеряет только ветвь Charge-05, low-side между PSU− (GND логики) и BAT−. Orange Pi — временное внешнее отладочное устройство, не участвует в контуре зарядки. Питание от отдельного Buck 5 V с входом VIN+/PSU− до ACS712; не объединять выход с 7805. Подключение ещё не подтверждено измерениями. UART — общий физический ресурс: logger/manual monitor держат uart.lock, flash coordinator останавливает собственную службу и получает блокировку; operation.lock сериализует flash jobs. При отсутствии Orange Pi регулятор продолжает работу. При RESET Arduino управление выходом отсутствует, X9C может удерживать старую позицию.

Контракты: hardware.md — пины и электрические соединения; calibration.md — преобразования; firmware.md — регулятор; telemetry.md — T1 и файлы; flashing.md — взаимодействие компонентов. Git — единый источник истины. История прежних решений хранится отдельно.
