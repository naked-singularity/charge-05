# Односторонний UART стенда S72 → Orange Pi One

2026-12-12. Предложение для внешнего стенда, не изменение основной платы, ADR или алгоритма. UPDI остаётся программатору.

- Стенд s72.c: PB2 (SOIC14 pin7) свободен, USART0 TXD default; PA1 занят ADC VOUT; PB3 PWM; PA0 UPDI. RXEN не включать. Production PB2 зарезервирован HW_FAULT, карта ADR-0021 неизменна.
- OPI One H3 UART3 RX PA14 (физический pin10), GND pin6. TX pin8 не подключать, шины питания не соединять. Общая сигнальная земля PSU− на безопасном изолированном стенде; исключить обход датчика тока и паразитные пути через программатор/OPI.
- Предпочтительно делитель 1k от TX до RX, 1.5k от RX до GND: 3.00 V при 5.00 V, 3.15 V при 5.25 V. 1k/1.8k даёт 3.21 V номинально; проверить VDD и допуски. H3 VIH min 0.7*VCC_IO. Отключить подтяжки при делителе, проверить уровень до подключения. Не подавать сигнал на обесточенный приёмник: делитель не гарантирует защиту от backfeed.
- Возможен USART ODME: TXD DIR=0 (errata), подтяжка MCU к 5 V выключена; на стороне OPI подтяжка к 3.3 V через 4.7k или внутреннюю PA14. Начать с 9600, подтвердить pinctrl и фронты. Смена firmware на push-pull опасна при прямом соединении; делитель предпочтительнее для частой перепрошивки.
- Armbian: добавить uart3 к overlays в /boot/armbianEnv.txt, проверить конфликт SPI1, reboot; проверить /dev/ttyS3 (нумерация может отличаться). При свободном порте: `stty -F /dev/ttyS3 9600 cs8 -cstopb -parenb -crtscts raw -echo`; `cat /dev/ttyS3 | tee bench.log`. Не запускать legacy T1 monitor одновременно. Логи не коммитить.
- UART в s72.c пока отсутствует. Реализовывать отдельно, с ограниченной частотой и без блокирования цикла регулирования; учитывать 4 KiB flash, 256 B SRAM и OLED. Не менять PWM/ADC/UPDI.

Проверена карта GPIO и исходник на HEAD 5afb000, номиналы рассчитаны. Сборка UART и аппаратные тесты не проводились, реальный tty/pinctrl и работа ОС OPI не подтверждены. Выбор и реализация открыты.

Источники: [ATtiny404](https://www.microchip.com/en-us/product/ATtiny404), [errata DS80000956](https://www.microchip.com/DS80000956), [H3 electrical characteristics](https://wiki.friendlyelec.com/wiki/images/a/a4/Allwinner_H3_Datasheet_V1.1.pdf), [Orange Pi One manual](https://device.report/m/b11dc744f83d119fc99bae37f2c99d678da0f80b5d7e5a40319b4427a2150a04), [Armbian overlays](https://github.com/armbian/sunxi-DT-overlays/blob/master/sun8i-h3/README.sun8i-h3-overlays).

2026-12-12: пользователь выбрал Open Drain с внутренней подтяжкой; реализация и ограничения в [fb-bench-uart.md](fb-bench-uart.md). Делитель остаётся альтернативой, не обязательным для выбранного стенда.
