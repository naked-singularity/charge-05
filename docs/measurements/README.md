# Журнал измерений

- [05.12 — LRS ADJ](2026-12-05-lrs100-adj.md)
- [06.12 — статический отбор S72](2026-12-06-s72-screening.md)
- [10–11.12 — исследование FB LRS](2026-12-10-lrs100-fb-photo-analysis.md)
- [11.12 — ручной стенд S72](2026-12-11-s72-manual-bench.md)
- [11.12 — 10k Auto v4, нагрузка и очередь испытаний](2026-12-11-s72-10k-validation.md)

- [12.12 — расхождение ADC после замены делителя](2026-12-12-s72-adc-divider-error.md)

Для каждого замера: дата, ревизия и firmware commit, прибор, питание/нагрузка/сеть/инвертор, точки, ожидаемое и измеренное, единицы, погрешность, вывод, фото/лог (при наличии). Отделять измерение пользователя, расчёт, предположение и тестовые входы. Не хранить необработанные массивы телеметрии в Git.

- [13.12 — первая точка калибровки 6.8k/2.2k](2026-12-13-s72-6k8-2k2-calibration.md)

- [13.12 — первый Auto v4 переход с R0=10k после калибровки](2026-12-13-s72-r0-10k-auto-rise.md)

- [13.12 — LED load-step at 12V (INVALID, отозван)](2026-12-13-s72-led-load-step.md)
- [13.12 — повторный LED load-step, исправлен RET](2026-12-13-s72-led-load-step-corrected.md)

- [13.12 — два перехода и сброса с LED нагрузкой](2026-12-13-s72-led-loaded-ramp.md)

- [13.12 — Adaptive FB v1: два стендовых прогона, 12–13.5V](2026-12-13-s72-adaptive-v1-bench.md)

- [13.12 — Adaptive FB v2: два прогона и анализ выдержки PWM](2026-12-13-s72-adaptive-v2-bench.md)

- [13.12 — Adaptive FB v3: два полных автотеста до 13.5V](2026-12-13-s72-adaptive-v3-autotest.md)

- [13.12 — Adaptive FB v4: два полных автотеста](2026-12-13-s72-adaptive-v4-autotest.md)

- [13.12 — Adaptive v4: нагрузочные переходы 2.25/2.8A и выключение питания](2026-12-13-s72-adaptive-v4-load-steps.md)

- [13.12 — ACS712 first loads, noise and filter analysis](2026-12-13-s72-acs712-first-loads.md)

- [13.12 — ACS712: two-point calibration and independent checks](2026-12-13-s72-acs712-calibration.md)

- [13.12 — Adaptive v4: dynamic heating strip, 12V](2026-12-13-s72-adaptive-v4-heating-strip.md)

- [13.12 — Adaptive v5: нагрев S72 и нагрузки 12/13V](2026-12-13-s72-adaptive-v5-thermal-load.md)

- [13.12 — Упрощённый FB: стендовая регрессия, автотест, нагрузки и длительный HOLD](2026-12-13-s72-fb-simplified-regression.md)

- [13.12 — Rlim470: первый выход на 14.5V без нагрузки](2026-12-13-s72-470r-145v-unloaded.md)

- [13.12 — Rlim470: полный автотест 14.5V без нагрузки](2026-12-13-s72-470r-145v-autotest.md)

- [13.12 — первый двусторонний UART: потеря ARM/lease и экспорт ZIP](2026-12-13-s72-uart-first-control.md)

- [13.12 — UART recovery и первый автотест на OPI](2026-12-13-s72-uart-recovery-host-autotest.md)

- [13.12 — второй автотест OPI, до переноса земли C945](2026-12-13-s72-host-autotest-second-failure.md)

- [13.12 — ручной режим и потеря RX UART](2026-12-13-s72-rx-loss-ground-trial.md)

- [13.12 — два автотеста 12V, переходные отклонения](2026-12-13-s72-host-autotest-12v-transients.md)

- [13.12 — успешный автотест OPI до 13.5V после проверки контактов](2026-12-13-s72-host-autotest-135v-recovered.md)

- [13.12 — успешный автотест OPI до 14.5V после восстановления UART](2026-12-13-s72-host-autotest-145v-recovered.md)

- [13.12 — Rpar220k, успешный автотест до14.5V](2026-12-13-s72-220k-145v-autotest.md)

- [13.12 — Rpar220k, проверка отказоустойчивости и принятие этапа3](2026-12-13-s72-220k-failsafe.md)

- [13.12 — Rpar220k, нагрузочный автотест одной тепловой ленты](2026-12-13-s72-220k-one-strip-load.md)

- [13.12 — две ленты, остановка по прежнему лимиту6A](2026-12-13-s72-two-strip-6a-stop.md)

- [13.12 — две ленты, остановка при преждевременном подключении на 13V](2026-12-13-s72-two-strip-premature-connect.md)

- [13.12 — Rpar220k, две ленты: динамика и штатная остановка по мощности](2026-12-13-s72-220k-two-strip-power-limit.md)

- [13.12 — Rpar220k, длительная выдержка двух лент и промежуточный итог FB](2026-12-13-s72-220k-thermal-dwell.md)

- [27.12 — CV-A2: J2 OPEN/CLOSED, PWM-нагрузка и сбои UART](2026-12-27-cv-a2-j2-open-closed-pwm-uart-comparison.md)

- [27.12 — CV-A2: общая земля axon/ATtiny и успешные CV-тесты](2026-12-27-cv-a2-common-ground-restored.md)

- [27.12 — переход CV→CC: наблюдение при прошивке, границы проверок](../rev.2/analog-cc-cv/2026-12-27-cv-to-cc-handoff.md)
