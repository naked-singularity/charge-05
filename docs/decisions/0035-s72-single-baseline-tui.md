# ADR-0035 — единый S72 baseline и TUI

2026-12-13. accepted: явное указание пользователя перед разработкой adaptive FB. Реализация в rev-2; CI и аппаратная проверка отдельно.

- Один s72-uart (Auto v4) с действующей кнопкой/ADC/INTREF/калибровкой и UART v2; удалить альтернативные environments и неиспользуемый код. Не менять пороги, алгоритм, периферию, временные интервалы и электрические параметры. [Baseline](https://github.com/naked-singularity/charge-05/commit/3d364df40264fa5589d3c9212e32cd8813056321); [снимок до очистки](https://github.com/naked-singularity/charge-05/tree/c0af0b8a8f60d388541efcd4274d300f3202e3d8).
- Один штатный клиент TUI, сохранены UART bridge/decoder/SSH. Удалить отдельные PIO Monitor, summary filter и внешнюю графическую инфраструктуру (задержка и сомнительная практическая польза). Не затрагивать чужие сервисы и данные вне Git.
- Измерять наблюдаемое время accepted target → first HOLD, REHOLD отдельно; прерывания не считать завершёнными измерениями. Не добавлять MCU timing/protocol changes на этом этапе. [Контракт TUI](../rev.2/fb-bench-platformio-monitor.md).
- Уточняет ADR-0030 и ADR-0029: единственный профиль UART; производственная архитектура не изменена.

Проверка: host C regression, Python UART/TUI tests, AVR build действующего и calibration-lock с тем же env, сравнение с исходным Auto v4; физическое подтверждение — отдельно. Адаптивный режим после фиксации baseline и согласования алгоритма.

Результат: CI [49044037575](https://github.com/naked-singularity/charge-05/actions/runs/49044037575) PASS; размеры основной/locked AVR сборки совпадают с исходными. Активные функции сравнены статически, физическое подтверждение открыто. См. [validation](../validation.md).
