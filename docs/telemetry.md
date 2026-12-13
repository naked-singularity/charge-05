# Телеметрия Rev.2

S72 UART v2 (32 B, A5 5B, CRC-8/ATM), 9600 8N1, Open Drain TX PB2, только RX Orange Pi. [Контракт](rev.2/fb-bench-uart.md); [UART bridge, SSH и TUI](rev.2/fb-bench-platformio-monitor.md). Декодер сохраняет совместимость со старыми v1 кадрами для анализа истории, новых v1 сборок нет. Старый T1 относится к Rev.1.1 и несовместим.

Штатный клиент — uart_tui.py --snapshots. Raw JSONL без изменения формата; *-hold.jsonl фиксирует завершённые/прерванные наблюдаемые интервалы. Нет команд MCU, мониторинг не является защитой.
