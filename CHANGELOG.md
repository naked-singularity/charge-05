# Changelog

## Rev.1 — интеграция 2026-12-02 (кандидат)
- Maintenance firmware: X9C volatile, ADC, автомат режимов, диагностический LED и логи; прежние уставки.
- T1 и read-only GPIO UART3 logger, systemd.
- GPIO UART flash/backup через SSH, PA6/C945, блокировки и восстановление monitor.
- EasyEDA JSON/netlist, тесты, правила агентов, ADR, исходные handoff.
- Проверка HEX до RESET и при бэкапе, настройка знака ACS712 в systemd, отбрасывание повреждённых длинных строк T1 и PTY-тест.
- Не проверены аппаратная установка, импорт EasyEDA и фактическая стабильность.

## Legacy
Исторический baseline a62b067704e9a4d862cabfaaa14f388d5c331b47; сохранён в main и истории rev-1.
