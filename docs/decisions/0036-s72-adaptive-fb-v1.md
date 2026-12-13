# ADR-0036 — bounded adaptive FB v1 на стенде

2026-12-13. implemented; пользователь поручил начать adaptive FB после ADR-0035. Конкретные численные параметры — начальные инженерные настройки, физическая валидация открыта.

Выбрана RAM-only адаптация локального response gain/flat evidence, с bounded search, late-window settling и прежними fault thresholds/ADC/GPIO/UART. [Алгоритм и критерии](../rev.2/adaptive-fb-v1.md). Не создаём новые environments; Auto v4 сохранён в Git и в host-only comparison. Отложены карта feedforward, VDD-нормализация duty, EEPROM, CC/CV и PID: нет достаточной статической характеристики и датчика тока на стенде. Не менять аппаратную конфигурацию. Уточняет ADR-0035 в части алгоритма, не заменяет аппаратные решения.

Критерии: software regression/AVR build, сравнение с baseline, контролируемые 12V bench tests; температура, нагрузка, переходы и независимые защиты отдельно. Не допуск к АКБ.

CI 49044999983 PASS на 72747d9; synthetic peak в медленной модели до +59.8mV, хуже Auto v4, аппаратное сравнение обязательно. [Подробности](../rev.2/adaptive-fb-v1.md). Статус остаётся implemented, не hardware-qualified.

Частичное физическое подтверждение: [два прогона](../measurements/2026-12-13-s72-adaptive-v1-bench.md), 12V существенно быстрее baseline, один шумовой outlier, 13.5V loaded LIMIT. ADR остаётся implemented; upper-range qualification не пройдена, v2 proposals не утверждены.

Уточнён ADR-0037: [Adaptive v2](0037-s72-adaptive-fb-v2.md) после физических тестов v1. v1 сохранён как baseline.
