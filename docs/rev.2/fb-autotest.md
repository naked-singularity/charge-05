# S72 — автоматические испытания

13.12.2026. Отдельная сборка по указанию пользователя, общий Adaptive v2. Никаких изменений уставок, fault/ADC, пинов или RC. Не зарядная прошивка; без АКБ/инвертора, закрытый БП, физически ограниченный стенд и присутствие оператора.

## Сборка и запуск

- Обычная `pio run -e s72-uart`, автоматическая `pio run -e s72-autotest`. Default env остаётся s72-uart. Перед UPDI отсоединить прямой UART; не менять fuse. Для автотеста до 13.5V изменить только `S72_TEST_MAX_MV=12000U` на `13500U` в строке s72-autotest в platformio.ini, собрать повторно; лишь без нагрузки или с подтверждённым рейтингом нагрузки. Не использовать LED неизвестного рейтинга выше 12V.
- После boot/grace ждёт короткого нажатия (на отпускании) с duty=0/target=0. LED прежний IDLE. Три перехода 0→12V, каждый выдержка HOLD 40 control ticks (~9.4s) подряд, между ними IDLE 10 ticks (~2.35s). Если выбран расширенный диапазон, после третьей выдержки последовательные +100mV до S72_TEST_MAX_MV, каждый HOLD 40 ticks. На любой стадии acquisition+hold timeout 260 ticks (~61s, зависит от loop timing), без HOLD не повышает target, завершает FAILED. После нормального завершения сброс PWM/target=0 и выдержка IDLE 10 ticks, TEST_END, LED постоянный. Во время теста LED ~100ms on/off независимо от режима; в телеметрии обычные HOLD/ADJUST/LIMIT сохранены. FAILED — два коротких импульса, fault сохраняет прежний код LED. Длинное нажатие во время теста прекращает тест, после DONE/FAILED начинает новый автоматически; fault остаётся latched, кнопкой не снимается. CAL LOCK не стартует. Нет автономной квалификации.
- Дополнение UART v2 без изменения длины/CRC: event bits 6/7 TEST_START/TEST_END, byte30 bit7=autotest, bits1–2 state READY/RUNNING/DONE/FAILED, bit0 ADC_CALIBRATED прежний. Обновить decoder на OPI штатным monitor-install.sh **без overlay**, затем start service, сохранить UART_DEVICE=/dev/ttyS0. Старый decoder игнорирует дополнительные bits, поэтому необходим update для отчётов. Старые firmware остаются совместимы. TUI сохраняет общий raw/HOLD и автоматически отдельный *-test-*.jsonl, *-hold.jsonl, *.summary.json на каждый наблюдаемый TEST_START. Разрыв/потеря/ошибка/boot прекращают отдельный отчёт как incomplete, без выдуманного старта при attach mid-run; TEST_END + DONE означает завершение последовательности, не независимая аппаратная верификация. FAILED включает timeout/ручное прекращение; fault отдельно. TUI не останавливается автоматически, Q по желанию. --no-log отключает все отчёты.
- Запуск TUI прежний: `python3 experiments/rev2-fb-bench/uart_tui.py --snapshots`. Отдельные файлы создаются при включённом логировании. Сравнивать TO HOLD, REHOLD, OUT interval extrema, fault, gaps, load/DMM; не считать host timestamps или ADC заменой осциллографу.

## Питание

Пользователь уточнил установленный комплект: LM7805 IN 22uF electrolytic, OUT 10uF low ESR polymer, ATtiny VDD/GND 330nF ceramic. Номинальное напряжение/ESR входного C и осциллограмма не сообщены. Не менять компоненты в этом раунде; короткая локальная входная керамика при подтверждённой потребности (L78 datasheet), проверить рейтинг входного электролита, не объявлять отсутствие ripple.

## Оптимизация

Общий helper adc_sum для 16/4 преобразований, сохранены mux/discard/restore/timeout/fault/calibration; -mcall-prologues для AVR, оценивать фактическую Flash по CI. No float, no changes to control logic. Runtime stack/loop timing и physical validation открыты. CI ожидается.
