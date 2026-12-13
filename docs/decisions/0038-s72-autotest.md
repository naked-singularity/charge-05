# ADR-0038 — отдельный автоматический стендовый профиль

2026-12-13, implemented: пользователь запросил автоматические испытания и оптимизацию. Один дополнительный env s72-autotest, общий Adaptive v2/ADC/fault, основной default s72-uart. [Контракт](../rev.2/fb-autotest.md). Default 12V, расширение до 13.5V только явной настройкой с допустимой нагрузкой. Никаких удалённых команд, отчёт отделяется локально TUI по UART events/state. Уточняет ADR-0035; не меняет production BOM/защиты. CI/physical qualification отдельно.

CI 49078511486 PASS; main 3622B, auto12 3982B, auto13.5 4000B. Physical automatic run and OPI integration remain open. [Details](../rev.2/fb-autotest.md).

Default ceiling superseded by ADR-0040: [13.5V](0040-s72-autotest-default-ceiling.md). Two v3 physical runs DONE, separate raw reports/long restart confirmed.
