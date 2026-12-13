# ADR-0037 — Adaptive FB v2

2026-12-13. implemented; пользователь поручил следующий раунд. Уточняет ADR-0036. [Алгоритм, питание и критерии](../rev.2/adaptive-fb-v2.md). Физические данные v1: -27mV likely false reverse fallback, 13.5V loaded LIMIT at 13.449V. Выбраны bounded recovery и cumulative upper probe вместо постоянного gain, скачка на известный PWM или изменения Rlim. Не вводить new env/EEPROM, не менять hardware/ADC/thresholds/UART. Численные параметры — экспериментальные, qualification открыта. Конденсаторы — рекомендации для стенда, не изменение production BOM.
