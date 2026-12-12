# Проектирование Rev.2

## Действующие материалы

- [Рабочая дорожная карта](roadmap.md), [реестр ADR](../decisions/README.md), [статус](../status.md).
- [Логический BOM](rev2-draft-bom.md) и [netlist](rev2-draft-netlist.json) обновлены для прямого S72; это рабочая электрическая спецификация, не допуск к монтажу/эксплуатации.
- [Стенд S72](fb-breadboard-bench.md), [UART](fb-bench-uart.md), [PlatformIO Monitor](fb-bench-platformio-monitor.md), [измерения](../measurements/README.md).

## Требуют регенерации и проверки

[EasyEDA/SVG/CSV](schematic/README.md), rev2-draft-connectivity.svg и [perfboard A](perfboard/README.md), [B](perfboard/variant-b/README.md), [C](perfboard/variant-c/README.md), [D](perfboard/variant-d/README.md) созданы до ADR-0028 и не являются действующим монтажом. Сохранены как инженерные исходники, не как утверждённые варианты.

## Обоснования и предложения

[Исходный черновик](draft.md), [сводка обсуждения](discussion-checklist.md), [силовая архитектура](power-architecture-discussion.md), [измерения](measurement-circuits-discussion.md), [питание](power-interfaces-discussion.md), [FB-кандидаты](fb-actuator-discussion.md), [расчёт LM258](lrs100-fb-actuator-calculation.md), [алгоритм](charge-algorithm-discussion.md), [state machine](charge-state-machine-proposal.md), [газовыделение](low-gassing-charge-discussion.md), [масштабирование](scaling-40a-discussion.md), [M-120](m120-psu-history.md). Это контекст и альтернативы; при конфликте действуют последние ADR.

[История до миграции](https://github.com/naked-singularity/charge-05/blob/0eaacf4365ff0bde73ea36ea7477c1a54eff1cde/docs/status.md), [аудит](../audit-2026-12-12.md).
