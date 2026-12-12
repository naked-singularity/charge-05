# Firmware Rev.2

Активна только стендовая прошивка [S72](../src/s72.c). Auto v4 и manual, с UART и без него, единый исходник, bare-metal C. Порог 8.0/13.8 V, цели 12.0–13.5 V, регулятор и RC профили 10/15/47k сохранены. [Описание стенда](rev.2/fb-breadboard-bench.md), [UART](rev.2/fb-bench-uart.md), [аудит](audit-2026-12-12.md). Основная firmware зарядки не реализована. Старый LM258 имеет обратную полярность и сохранён только в истории; OLED исключён.

Чистые функции регулятора: [s72_control.h](../include/s72_control.h); UART encoder: [s72_uart.h](../include/s72_uart.h); тесты: [test/host](../test/host/). Сборка AVR не включает тестовый код.

Основной `s72-uart` переведён на active-low кнопку и внутреннюю подтяжку PA3. Остальные три профиля сохраняют TTP223; не использовать их с новой кнопкой. Отдельные button environments удалены. [Проверка и следующий этап ADC](rev.2/fb-button-adc-stage.md).

ADC основного `s72-uart`: BENCH_ADC_NEW=1, 15k/4.7k/100nF, K=197/47, 16 отсчётов, VREF_MV=5000 до калибровки. Остальные профили сохраняют 47k/10k; не использовать на новом стенде.

Основной s72-uart: INTREF compensation, ADC_CALIBRATED=0 (PWM lock) до индивидуальной калибровки; остальные профили прежние. [Калибровка](calibration.md).
