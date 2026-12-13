# Changelog

## Rev.2 — 2026-12-12
- Активная ветка rev-2; история Rev.1.1 сохранена без merge.
- Корневой PlatformIO для ATtiny404, четыре S72 профиля; OLED и старый LM258 удалены из активной сборки.
- Старые Pro Mini, T1 и GPIO flash инструменты исключены из рабочего дерева, сохранены в Git.
- [Исторический changelog](https://github.com/naked-singularity/charge-05/tree/0eaacf4365ff0bde73ea36ea7477c1a54eff1cde/CHANGELOG.md).

- Разделены управляющие функции, firmware и host tests; исправлены ADC discard/restore, классификация fault и начало LED паттерна в manual; добавлены тесты UART encoder.

## Rev.2 — 2026-12-13
- Удалены неактуальные профили и ветви firmware, отдельные клиенты мониторинга; оставлены s72-uart Auto v4 и UART TUI.
- TO HOLD/REHOLD с source timestamps, обработкой прерванных интервалов и sidecar JSONL; raw UART/JSONL неизменны.
- Базовый алгоритм, калибровка и пороги сохранены; adaptive FB отдельно.

- Adaptive FB v1 в единственном s72-uart: bounded local gain/flat search, late-window settling, прежние ADC/fault/UART, без EEPROM/PID; Auto v4 frozen baseline.

- Adaptive FB v2: recovery from noisy reverse evidence, bounded cumulative upper-region step, unchanged ADC/fault/UART/hardware. 450mA v1 load confirmed, minimal decoupling recommendations documented.

- S72 autotest explicit additional env; ADC accumulator shared, exact ADC ratio and shared helpers, automatic per-run TUI logs, documented actual supply caps.

- Adaptive v3: 15-loop control cadence, preserve qualification/dwell durations, bounded upper acquisition gap acceleration; no hardware or protocol changes.

- Default autotest ceiling 13.5V (user request); retain 12V override, test both builds and publish default; record two physical v3 automatic runs and final CI.

- Adaptive v4: evidence-based 10/15/20 cadence, elapsed autotest timing, shared ADC/LED and compact transitions, CI PASS. Default13.5. Auto 4060B, no net Flash reduction vs v3.

- Host TUI: separate CURRENT/CONTROL values, muted xterm-256 semantic palette, adaptive 30s OUT/TARGET and effective PWM plots, G toggle, clearer -auto report suffix. Record v4 physical runs; no MCU/OPI code change.

- TUI: exclusive per-launch report directories, custom --log basename inside session, no folder with --no-log. Record v4 load steps and shutdown; no MCU changes.

- ACS712-20A diagnostic PA7, tagged former ADJ word, nominal signed current/power and raw ADC in JSONL. Optional Qt graphs with analog EMA, raw extrema and no duplicate TCP reader. Existing Adaptive v4/protections unchanged. CI PASS 3896/4046B.

- ACS712 bench input moved from PA7 (5) to PB0 (9/AIN11); protocol unchanged, production pinout unchanged; document physical pin numbers.

- Unified Qt monitor default: all measurements, control/rolling diagnostics, event log, reports and 2×2 plots in one window. One TCP socket, no child graph process, --terminal fallback, --no-log graphs in RAM. No MCU/OPI changes.

- Move monitor to root monitor/, local ignored venv/data, scripts/opi/tests, one-command CLI including managed SSH tunnel; New session rotates logs and clears dashboard without disconnecting or resetting MCU.
