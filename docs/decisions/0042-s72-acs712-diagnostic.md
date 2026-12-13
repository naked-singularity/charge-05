# ADR-0042 — S72: диагностическое измерение ACS712-20A

2026-12-13, принято по явному указанию пользователя: ACS712-20A на PA7, обновить прошивку/мониторинг, заменить ASCII графики полноценными сглаженными графиками. Реализовано и проверено CI; аппаратное подключение и калибровка открыты. [Подключение, протокол, мониторинг](../rev.2/acs712-bench-monitor.md).

- Стендовая PA7/AIN7 SOIC14 pin5, сохраняется производственное решение ADR-0022. Свободные альтернативы PA6 pin4/AIN6, PB1 pin8/AIN10, PB0 pin9/AIN11 (последние зарезервированы под production I2C). Переход на них только по указанию пользователя.
- Сохранить 32B UART v2, CRC, скорость, fast-loop ADC/fault и Adaptive v4/автотест. Бит3 flags=1 означает word16 ACS ADC sum4 вместо ADJ mV. GATE сохраняется, ADJ больше не передаётся новой сборкой; старые v1/v2 декодируются. Смена диагностического слота выбрана из-за 36B свободной Flash авто; увеличение кадра или частоты, локальная арифметика тока и дополнительный профиль не нужны.
- Расчёт тока/мощности на Orange Pi в decoder, ratiometric nominal 100mV/A at5V, signed, current_calibrated=false до измерений zero/gain. Отдельная диагностика, не CC/OCP, не изменение защиты и не допуск к АКБ.
- Qt/pyqtgraph окно запускается G/--graphs из TUI и читает уже сохранённый локальный JSONL. Не встраивать GPU/kitty/sixel без подтверждения терминала, не использовать второй UART/TCP reader; stdlib TUI независим от Qt, запись не зависит от окон. EMA только визуальная, raw + extrema сохранены. Пользователь может открыть существующий файл отдельно.
- CI 49092939077 (firmware+decoder) и 49093053686 (весь код) PASS. 3896B manual /4046B autotest (50B free), static SRAM70/71B. 25 Python tests; Qt GUI rendering/actual ADC timing/stack and electrical validation open. No upload or physical test by assistant.

## Уточнение 13.12: физический вход ACS712

Последнее явное указание пользователя: ACS712-20A → PB0/AIN11, SOIC-14 ножка 9, I²C на стенде не нужен. Заменяет только PA7 в исходном решении выше. PB1 (8/AIN10) упомянут пользователем как вход для датчика, но назначение не определено однозначно; firmware его не конфигурирует. PA7 (5/AIN7) свободен на стенде. Production ADR-0021/0022 остаются без изменения. Не менять UART/ADC arithmetic/cadence/control. Всегда указывать физические номера ножек в инструкциях. CI pending, физический тест открыт.

## Уточнение UI 13.12

Пользователь просит одно окно; вместо child Qt file-tail для live режима `uart_tui.py` запускает единый Qt dashboard с QTcpSocket, общими State/Lines/HoldTiming/TestReports и History. Qt optional только для --terminal fallback, default GUI. --no-log works in-memory; old --graphs accepted as alias. Offline viewer remains separate only for saved log. Supersedes original dual-window UI decision, no change to wire/firmware/pin choice. Offscreen Qt CI added, native Wayland appearance remains to be checked.

## Уточнение организации клиента 13.12

Пользователь запросил отдельную папку, CLI и New session. `monitor/` contains GUI, OPI assets, scripts, tests, local venv/data. CLI owns one SSH tunnel unless --no-tunnel. Rotate only recording/session state; no MCU command, no protocol change. On active auto run confirm interruption of report (not MCU); preserve old data. Production firmware unchanged.

## Результат согласованной двухточечной калибровки 13.12

[Measured](../measurements/2026-12-13-s72-acs712-calibration.md): Z=2048, G=83.75 counts/A, current calibration on OPI only, id s72-acs712-20261213. Independent checks +26/+11mA at 0.45/0.23A. Retain raw sum and nominal historical records. No extra display filter needed (settled pp≤48mA), existing graph EMA. Bench-only calibration for installed module; no MCU/control/protection changes. Actual deployment and check pending; high current, 0.1A, thermal and production qualifications open.
