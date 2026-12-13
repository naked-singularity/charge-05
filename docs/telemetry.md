# Телеметрия Rev.2

> **13.12 — current bench:** [UART RX and host autotest](rev.2/uart-remote-control.md), [ADR-0047](decisions/0047-s72-host-autotest-uart.md). PWM PB1, RX PB3, only s72-uart. Earlier pin/profile details below historical.

S72 UART v2 (32 B, A5 5B, CRC-8/ATM), 9600 8N1, Open Drain TX PB2, только RX Orange Pi. [Контракт](rev.2/fb-bench-uart.md); [UART bridge, SSH и TUI](rev.2/fb-bench-platformio-monitor.md). Декодер сохраняет совместимость со старыми v1 кадрами для анализа истории, новых v1 сборок нет. Старый T1 относится к Rev.1.1 и несовместим.

Штатный клиент — uart_tui.py --snapshots. Raw JSONL без изменения формата; *-hold.jsonl фиксирует завершённые/прерванные наблюдаемые интервалы. Нет команд MCU, мониторинг не является защитой.

13.12 extension: flags byte30 bit3 marks raw ACS712 sum4 in word16 (previous ADJ); decoder emits current_adc_sum/current_ma/power_mw/current_calibrated, old frames retain ADJ, new current is nominal EST only. [Contract and update](rev.2/acs712-bench-monitor.md).

13.12: `uart_tui.py` — штатный единый Qt monitor (без второго процесса/окна), `--terminal` запасной режим. LiveState использует общий State/Lines/отчёты; графики работают даже с `--no-log` из принятых валидных кадров. Protocol/decoder unchanged.

Штатный запуск `./monitor/run`, код клиента в `monitor/`, decoder/bridge в `monitor/opi/`. New session завершает предыдущий отчёт без сброса MCU/TCP; raw and wire contract unchanged.
