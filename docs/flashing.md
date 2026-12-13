# Сборка и загрузка

> **13.12 — current bench:** [UART RX and host autotest](rev.2/uart-remote-control.md), [ADR-0047](decisions/0047-s72-host-autotest-uart.md). PWM PB1, RX PB3, only s72-uart. Earlier pin/profile details below historical.

Корневой `platformio.ini`, ATtiny404, SerialUPDI 57600. `pio run -e s72-uart` — сборка; `pio run -e s72-uart -t upload` — только при физически безопасном стенде, без АКБ/инвертора ; при повторной загрузке проверенного s72-uart с текущей разводкой и стабильным питанием обоих устройств UART можно оставить подключённым. Перед загрузкой STOP, подтвердить PWM=0 и завершить удалённое управление. При неизвестном коде, смене разводки или обесточивании отсоединить сигналы. Проверить реальный порт, F_CPU и VDD; не менять fuse. [Полная инструкция](rev.2/fb-bench-uart.md). Orange Pi используется только для RX мониторинга, не для прошивки.
