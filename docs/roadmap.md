# Дорожная карта Rev.2

Isolated alternative: [AZ324 analog CC/CV](rev.2/analog-cc-cv/README.md). Verify the local low-energy surrogate before considering the connected experiment; no integration or deployment implied.

Актуальная последовательность: [рабочий roadmap](rev.2/roadmap.md). Активная ветка rev-2 (ADR-0030). Исторический план Rev.1.1 — [снимок](https://github.com/naked-singularity/charge-05/tree/0eaacf4365ff0bde73ea36ea7477c1a54eff1cde/docs/roadmap.md).

1. Стенд FB: завершить проверки UART/ADC, запуск/reset, нагрузку, динамику, температуру.
2. Сверить схему и монтаж с ADR-0028, проверить netlist/ERC, примерку.
3. Согласовать параметры зарядного алгоритма, реализовать основную firmware отдельно от стенда.
4. Калибровка и безопасные испытания без АКБ, затем отдельное согласование допуска к испытаниям АКБ и автономной эксплуатации.

Актуальная детализация оставшихся задач стенда и перехода к CC/CV: [handoff 13.12](rev.2/bench-handoff.md), [ADR-0044](decisions/0044-rev2-current-first-thermal-priorities.md). Исторические пункты не являются требованием повторять уже проведённые тесты.

[План завершения FB](rev.2/fb-completion-plan.md): аппаратный запас около15V, будущая уставка АКБ14.2V, проверка нагрузки/отключения/тепла/отказов. Не означает допуск к АКБ.

FB milestone accepted 13.12, [intermediate baseline](rev.2/fb-intermediate-baseline.md). Next session optional user-directed FB tuning; then current sensing and CC/CV/CP+Float. Production qualification remains open.

15.12 isolated axon experiment: qualify migrated UART3 and PWM0 with no load, then single strip low-voltage scope/current/thermal test; only then supervised tapered profile. Preserve discrete baseline and local safety limits. No production battery permission.

15.12: PWM first cycle blocks further automatic PWM qualification: confirm static100% EN/IN/VGS/driver supply and independent load current, scope fractional duty and current sampling, compare static PA9 baseline. Then discuss independent battery-surrogate algorithm, not profile-driven taper. No change to charge thresholds.

15.12: [Independent surrogate model](rev.2/virtual-battery-model.md) offline implemented. Physical integration/1kHz conditional on gate waveform, independent interval mean current and power/thermal qualification; no charge-policy coupling. No hardware or firmware changes.

15.12: [DMM comparison](measurements/2026-12-15-pwm-500hz-dmm-reference.md) narrows live emulator blocker to dynamic current sensing/qualification; verify ACS OUT and PB0 averages, actual RC and waveform before choosing sampling/filter redesign. No automatic frequency increase yet.

15.12: Consider [high-side NCS199A1 shunt proposal](decisions/0062-high-side-shunt-candidate.md) for current-sensing upgrade after user approval; first isolate panel ammeter/secondary return issue, compare independent sensors, qualify forward/reverse and PWM. Do not supersede ACS yet.

15.12: [RC anomaly dossier](rev.2/rc-filter-investigation.md) deferred; priority working device. [Mean acquisition](rev.2/current-mean-acquisition.md) startup timing correction and passive PWM retest first, then qualified feedback integration.

15.12: [Passive mean acquisition gate passed](measurements/2026-12-15-pwm-autotest-mean128.md); next qualify stop/watchdog and supervised single-channel mean feedback before live emulator. No battery permission.

15.12: User closes current measurement work; [ADR-0063](decisions/0063-mean-current-acquisition.md) accepted for tested passive 500Hz scope. Firmware/decoder/limits/calibration remain as physically tested; final host-only consistency cleanup of invalid mean in graphs/ranges and terminal AVG/SHORT. No automatic zero calibration. Battery-surrogate integration delegated to separate session, remaining active protection/absolute reference/thermal qualification not waived. [RC dossier](rev.2/rc-filter-investigation.md) deferred.
