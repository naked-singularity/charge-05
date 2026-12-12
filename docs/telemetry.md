# Телеметрия Rev.2

Бинарный S72 UART 9600 8N1, 27 B + CRC согласно [контракту](rev.2/fb-bench-uart.md); [OPI мост и SSH Monitor](rev.2/fb-bench-platformio-monitor.md). UPDI отдельно, Open Drain только проверенного профиля. Старый T1 относится к Rev.1.1 и несовместим.

Основной s72-uart теперь UART v2 (32 B, A5 5B); decoder совместим с v1. Новые поля VDD/INTREF/calibration — см. [контракт](rev.2/fb-bench-uart.md). OPI decoder требует обновления.
