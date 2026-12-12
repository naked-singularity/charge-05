# OLED + VGS/VADJ — стенд S72, 2026-12-12

Только тестовый стенд: пользователь явно согласовал измерения PA4/PA5, отдельную тактовую кнопку, ручное и событийное переключение без автопрокрутки. Все будущие дополнения считаются стендовыми, пока пользователь явно не укажет их включение в основную плату. ADR-0028, production GPIO, BOM и алгоритм Auto v4 не меняются.

## Монтаж

- ATtiny404 SOIC14: pin2 PA4/AIN4 через 10k к FB_GATE после RC; pin3 PA5/AIN5 через 10k к доступному ADJ до Rlim, не к D. RET = PSU− = pin14. Не добавлять ёмкость непосредственно к ADJ. Резисторы не обеспечивают полную защиту и изоляцию. Проверить напряжения DMM и не подавать их на обесточенный MCU. Сравнить DMM/VOUT до/после подключения (leakage/sampling могут влиять на высокоомный FB).
- Pin4 PA6 — нормально разомкнутая тактовая кнопка на GND, внутренний pull-up, debounce 3 цикла. Pin5 PA7 свободен.
- OLED SSD1306 128x32 I2C: SDA pin8 PB1, SCL pin9 PB0, GND pin14, VCC по рейтингу модуля (5V только если совместим с 5V питанием/логикой). Подтяжки 4.7k если отсутствуют; 3.3V-only требует согласования уровней. Адрес 0x3C (или OLED_ADDR=0x3D). Проверить фактический контроллер/распиновку.
- PB3 pin6 PWM, PA1 pin11 ADC VOUT, PA2 pin12 LED, PA3 pin13 TTP223, PA0 pin10 UPDI прежние. Без АКБ/инвертора; закрытый LRS, силовой ток вне breadboard.

## Сборка

Из experiments/rev2-fb-bench, VREF_MV = измеренное VDD, F_CPU = фактический fuse:
    avr-gcc -mmcu=attiny404 -DF_CPU=20000000UL -DVREF_MV=5000UL -DBENCH_AUTO=1 -DGATE_PULLDOWN_KOHM=10 -DBENCH_OLED=1 -Os -flto -mrelax -mcall-prologues -fno-inline-small-functions -fno-inline-functions-called-once -Wall -Wextra s72.c -o s72-oled.elf
    avr-size -C --mcu=attiny404 s72-oled.elf
    avr-objcopy -O ihex -R .eeprom s72-oled.elf s72-oled.hex

Проверить Flash <=4096 и SRAM + stack <=256. Не прошивать при превышении. Альтернатива: pio run -e s72-oled (PlatformIO, номинальные 20MHz/VDD=5000). Сохранить рабочий HEX, UPDI ping и write --erase --verify прежними командами с рабочей скоростью. Без LRS сначала проверить OLED (после grace ожидается LOW); затем на безопасном стенде. BENCH_OLED=0/omit — v4. BENCH_AUTO=0 — manual. Не менять fuse. Драйвер oled.h должен лежать рядом с s72.c.

## Экран

Четыре строки, две колонки, напряжения в mV, PWM raw 0..4096/целый %, ADC сумма 16 отсчётов, STEP последняя коррекция со знаком, MIN/MAX и P-P, CORR количество изменений PWM (до 65535), REC/LIM приблизительные секунды с одной десятичной цифрой, состояние IDLE/ADJUST/HOLD/LIMIT/MANUAL. Страница 1: OUT/SET, ERR/PWM%, GATE/ADJ, ADC/state. 2: GATE/ADJ, PWM/PWM%, STEP/ERR, ADC/OUT. 3: MIN/MAX, P-P/CORR, OUT/SET, ADC/state. 4: MIN/MAX, ERR/PWM, REC/LIM, P-P/ACTIVE или DONE. Для экономии Flash исключены CALC/FREE и отдельные счётчики HOLD/N/OUT вне окна. MIN/MAX общие для страницы стабильности и перехода, сбрасываются при смене target или новом переходе после HOLD. REC от смены target или потери HOLD/входа LIMIT до возврата HOLD. LIM — суммарное время LIMIT с момента target. REC/LIM — нижние оценки по числу циклов с >=10ms задержкой, не точное wall clock, насыщение ~655.3s. GATE/ADJ ----- если ещё не измерено или ошибка ADC. При fault: last valid/triggering OUT, target, duty перед защитой; ADC перестаёт читаться по исходному алгоритму; FAULT OVERV/ADC/LOW, PWM0 NO CUTOFF. Ноль PWM не отключает LRS. Не считать OLED независимой защитой.

Кнопка 1→2→3→4→1; новая уставка открывает 1, выход контроллера из HOLD или вход LIMIT открывает 4, fault блокирует листание. Никакой автопрокрутки. TTP223 по-прежнему short→target или manual duty, long→reset PWM/target. OLED build не перезапускает фазу LED при смене режима и не показывает краткое подтверждение касания; основные LED patterns сохранены, v4 без OLED неизменна. События по состоянию контроллера, не мгновенной выборке.

## Реализация и тесты

SSD1306 аппаратный TWI ~100kHz, packed 3x5 glyph в flash (5 колонок после горизонтального расширения), без framebuffer/heap/printf. 3 символа за цикл (28 chunks/экран); bounded ACK/STOP, отключение UI при NACK/ошибке/timeout. TCB0 без ISR, два аппаратных 5ms периода включают передачу; ADC/контроль/защита до UI. PA4/5: по 4 отсчёта, один канал за 5 циклов попеременно, dummy после MUX и восстановления AIN1. Только VOUT регулирует и проверяет пороги. VDDREF и VOUT 16 отсчётов/47k/10k прежние. ADC approx 4.89mV/LSB на GATE/ADJ при 5V. OLED и добавочные ADC меняют фактический timing, проверить реальный период, память/stack и сравнить стабильность OLED off/on. Отказ OLED должен не мешать регулированию. Без АКБ, первые тесты 0↔3.5A, затем 3.5↔7A в рамках 100W, DMM на клеммах/нагрузке/VGS/ADJ. Быстрые выбросы измеряет осциллограф, не OLED. Аппаратные тесты и flash здесь не проводились. История сборок в docs/validation.md и CI fb-bench.

## Фактический результат CI

CI [48915620696](https://github.com/naked-singularity/charge-05/actions/runs/48915620696), commit 2509543: validate и fb-bench PASS; полный HOST_TEST S72 (10/15/47 kΩ) PASS, AVR auto OLED 3956/4096 B Flash, 69/256 B static SRAM, manual OLED 3512/4096 B, 69/256 B, v4 1546/4096 B и 0 B static SRAM, альтернативный OLED 16MHz/VDD=5050mV/0x3D 3956 B/69 B. [HEX artifact](https://github.com/naked-singularity/charge-05/actions/runs/48915620696/artifacts/16590698533). Запас auto 140 B Flash и 187 B SRAM до учёта стека; runtime stack, физический I2C/ADC, timing/устойчивость и flash не проверены. Для фактического VDD/F_CPU/адреса пересобрать и проверить размер; не прошивать чужую конфигурацию.

## Upload через PlatformIO / VS Code

Для всех стендовых профилей задан SerialUPDI, 57600 бод, `/dev/ttyUSB0`. Открыть `experiments/rev2-fb-bench`, выбрать нужный профиль → General → Upload. Проверка порта, альтернативный порт и условия безопасной прошивки: [инструкция Upload](fb-bench-uart.md#upload-через-platformio--vs-code). При смене UART/OLED профиля отключить прямой провод PB2→OPI. Fuse не менять. Аппаратная проверка Upload открыта.
