# Реестр решений Charge-05 Rev.2

ADR-0001–0013 описывают прежние ревизии и не являются техническими требованиями Rev.2. Исторические ссылки и реализации доступны в [снимке](https://github.com/naked-singularity/charge-05/tree/0eaacf4365ff0bde73ea36ea7477c1a54eff1cde).

Статусы: accepted — явно согласовано; implemented — реализовано, но не обязательно проверено; proposed — предложение; unverified — требует проверки; superseded — заменено.

| ID | Решение | Статус / основание |
|---|---|---|
| ADR-0001 | GPIO UART3, PA6/C945 RESET; не USB | accepted: позднее решение пользователя; точные /dev/ttyS3, gpiochip/offset, baud — unverified |
| ADR-0002 | Прежнее правило: rev-1 включала модернизацию, main историческая | superseded → ADR-0011 |
| ADR-0003 | Сохранить 8 A, 13.8/14.1/13.6/13.0 V и 1.5 A, tap 0..25 | accepted; 7 A/14.5 V и новый CC/CV не приняты для Rev.1.1 |
| ADR-0004 | Volatile X9C, homing 99→25 без store | implemented; устраняет записи NVM старого драйвера, физическая проверка открыта |
| ADR-0005 | Arduino автономен; Orange Pi только мониторинг и отдельный flash | accepted |
| ADR-0006 | T1, 9600 бод, попытка каждые 200 ms, сырые ADC и seq | implemented; USB-версия logger superseded |
| ADR-0007 | Сначала наблюдения 24–72 ч, затем обсуждение изменения алгоритма | accepted |
| ADR-0008 | Git — источник истины; завершённые изменения коммитить; push в активную рабочую ветку разрешён | accepted; целевая ветка определяется ADR-0011 |

| ADR-0009 | Внешний временный Orange Pi: отдельный Buck 5 V от VIN+/PSU− до ACS712, не от выхода 7805 | accepted: решение пользователя; исключает дополнительную тепловую нагрузку 7805; аппаратная проверка открыта |
| ADR-0010 | Хранить в Git технические схемы и иллюстрации, исходные фото реверса не обязательны; PNG — производный экспорт | accepted: оригинальные фото не являются требованием пользователя; не блокируют интеграцию |

| ADR-0011 | [Жизненный цикл ревизий](0011-revision-lifecycle.md): Rev.1 — неизменный исходник, Rev.1.1 — модернизация, main — завершённые ревизии | superseded в части перехода → ADR-0030; исторически заменяет ADR-0002 и уточняет ADR-0008 |

| ADR-0012 | [Минимальная замена X9C на C945P + PWM](0012-c945-pwm-proposal.md) | proposed; требует измерений и согласования, действующие ADR неизменны |

| ADR-0013 | [Общий Buck вместо 7805](0013-common-buck-proposal.md) | proposed; ADR-0009 действует до согласования |

| ADR-0014 | [Rev.2: high-side ACS712](0014-rev2-high-side-current-sensor.md) | accepted 2026-12-04; только для Rev.2, аппаратно не реализовано |

| ADR-0015 | [Rev.2: раздельное измерение V_PSU и V_BAT](0015-rev2-dual-voltage-sense.md) | accepted 2026-12-04; обязательно для Rev.2, аппаратно не реализовано |

| ADR-0016 | [Rev.2: функциональная независимость FB](0016-rev2-fb-functional-independence.md) | accepted 2026-12-04; без обязательного съёмного модуля, аппаратно не реализовано |

| ADR-0017 | [Rev.2: M-120-12V-10A](0017-rev2-m120-psu.md) | superseded → ADR-0018 |

| ADR-0018 | [Rev.2: возврат к LRS-100-12](0018-rev2-return-to-lrs100.md) | accepted 2026-12-05; FB и уставки открыты |

| ADR-0019 | [Rev.2: минимальная первая сборка](0019-rev2-minimal-first-build.md) | accepted 2026-12-06; комбинированное питание, прямой силовой путь с F1, дополнительные защиты отложены; аппаратно не реализовано |

| ADR-0020 | [Rev.2: диодное OR-питание и резерв GPIO](0020-rev2-diode-or-gpio-reservation.md) | accepted 2026-12-06: питание и ранний резерв; распиновка superseded → ADR-0021; питание и резервирование действуют |

| ADR-0021 | [Rev.2: аппаратный I²C и распределение GPIO](0021-rev2-hardware-i2c-pinout.md) | accepted 2026-12-07; заменяет карту ADR-0020, аппаратно не реализовано |

| ADR-0022 | [Rev.2: ADC, ACS712, NTC радиатора](0022-rev2-adc-acs-ntc.md) | accepted 2026-12-07; делители согласованы в ADR-0023, аппаратно не проверено |

| ADR-0023 | [Rev.2: делители напряжения 15k/4.7k](0023-rev2-voltage-dividers.md) | accepted 2026-12-07; оба канала, аппаратно не проверено |

| ADR-0024 | [Rev.2: питание и интерфейсы, 1N4007 OR](0024-rev2-power-interfaces.md) | accepted 2026-12-07; аппаратно не проверено |

| ADR-0025 | [Rev.2: 100 W и полноценный профиль](0025-rev2-power-budget-charge-profile.md) | accepted 2026-12-07; бюджет и выбор профиля, точные уставки открыты |

| ADR-0026 | [Rev.2: устройство прежде оптимизации заряда](0026-rev2-build-first-charge-tuning.md) | accepted 2026-12-07; оптимизация по данным, уставки/FB открыты |

| ADR-0027 | [Rev.2: параллельная наладка FB](0027-rev2-parallel-fb-validation.md) | accepted: порядок разработки; электрический baseline заменён ADR-0028 |
| ADR-0028 | [Rev.2: прямой S72 + RC 10k/10k/10uF](0028-rev2-direct-s72-fb-baseline.md) | accepted 2026-12-11; околофинальный стенд, пользователь подтвердил стабильность; квалификация открыта |

| ADR-0029 | [S72: стендовый Open Drain UART](0029-s72-bench-open-drain-uart.md) | accepted; UART в единственном s72-uart (ADR-0035), физическая квалификация открыта |

| ADR-0030 | [Активная Rev.2, PlatformIO, отказ от OLED](0030-rev2-platformio-lifecycle.md) | accepted 2026-12-12; заменяет правило перехода ADR-0011 |

| ADR-0031 | [S72: перенос делителя 15k/4.7k в основной UART профиль](0031-s72-bench-adc-divider.md) | accepted/implemented, установка резисторов по сообщению пользователя, калибровка открыта |

| ADR-0032 | [S72: INTREF и калибровка](0032-s72-intref-calibration.md) | implemented; фактические коэффициенты/квалификация открыты |

| ADR-0033 | [S72: делитель 6.8k/2.2k 1%](0033-s72-divider-6k8-2k2.md) | accepted/implemented in firmware; аппаратная калибровка открыта |

| ADR-0034 | [S72: двухточечная калибровка ADC](0034-s72-two-point-calibration.md) | implemented, independent static check passed; controlled FB tests pending |

| ADR-0035 | [S72: единый baseline и TUI](0035-s72-single-baseline-tui.md) | accepted/implemented; CI PASS, физическая проверка отдельно |

| ADR-0036 | [S72: адаптивный FB v1](0036-s72-adaptive-fb-v1.md) | implemented; CI PASS, physical qualification открыта |

| ADR-0037 | [S72: адаптивный FB v2](0037-s72-adaptive-fb-v2.md) | implemented; CI PASS, physical qualification открыта |

| ADR-0038 | [S72: автоматический тестовый профиль](0038-s72-autotest.md) | implemented; CI PASS, two physical runs DONE; default superseded by ADR-0040 |

| ADR-0039 | [S72: Adaptive FB v3, 15-loop cadence](0039-s72-adaptive-fb-v3.md) | implemented; CI PASS, partial physical validation |

| ADR-0040 | [S72: default autotest ceiling 13.5V](0040-s72-autotest-default-ceiling.md) | accepted/implemented; CI PASS |

| ADR-0041 | [S72: Adaptive FB v4, variable cadence](0041-s72-adaptive-fb-v4.md) | implemented; CI PASS, partial physical qualification (two v4 autotests DONE) |

| ADR-0042 | [S72: ACS712-20A diagnostic and Qt graphs](0042-s72-acs712-diagnostic.md) | accepted/implemented, CI PASS for PB0/pin9 and unified Qt UI; bench calibration measured, decoder update pending |

| ADR-0043 | [S72: Adaptive FB v5 и NTC](0043-s72-adaptive-v5-ntc.md) | implemented, integrated CI PASS, partial physical thermal/load qualification |

| ADR-0044 | [Rev.2: приоритет тока, простоты и предотвращения нагрева](0044-rev2-current-first-thermal-priorities.md) | accepted priorities; implementation open |

| ADR-0045 | [S72: shared evidence, retain v5 behavior](0045-s72-shared-evidence.md) | implemented, CI PASS, partial physical regression |

| ADR-0046 | [S72: experimental target 14.5V](0046-s72-upper-range-145.md) | implemented; CI PASS, partial unloaded physical verification |

| ADR-0047 | [S72: bidirectional UART and host autotest](0047-s72-host-autotest.md) | accepted; CI PASS, partial physical validation (SET/STOP/ZIP; clean 13.5V and 14.5V host autotests; intermittent wiring history, ACS spikes and further qualification open) |

| ADR-0048 | [Final FB headroom and guided load autotest](0048-fb-final-load-autotest.md) | accepted; software CI passed; all six intermediate FB gates accepted within documented scope; future tuning/production qualification open |

| ADR-0049 | [105W, 10A, 14.5V project envelope](0049-rev2-105w-10a-envelope.md) | accepted; host implementation checks and physical power-stop evidence; active CC/CP pending |

| ADR-0051 | [Stop-only UI and isolated optimization](0051-s72-stop-only-ui.md) | accepted direction, implemented on feature branch only; physical validation open; merge requires user permission |

| ADR-0052 | [Lower bench target and UART v4](0052-s72-lower-range-v4.md) | implemented on feature only, CI PASS, physical validation open |

| ADR-0053 | [Guarded unloaded dead-zone preload](0053-s72-dead-zone-preload.md) | experimental implementation; physical qualification open |

| ADR-0054 | [Startup preload 2000](0054-s72-preload-2000.md) | experimental implementation; 1500 unloaded pass, new physical qualification open |

| ADR-0055 | [Staged interpolated acquisition](0055-s72-interpolated-acquisition.md) | isolated candidate; physical qualification open |

| ADR-0056 | [Inverse-interpolation regulator replaces v5](0056-s72-inverse-interpolation.md) | implemented on feature only; physical qualification open |

| ADR-0057 | [Map feedforward plus single feedback](0057-s72-map-feedback-simple.md) | isolated implementation; hardware validation open |

| ADR-0059 | [External supervisor experiment](0059-axon-supervisor-experiment.md) | implemented on isolated feature branch; production qualification open |

| ADR-0060 | [Adaptive supervisor charge profile](0060-adaptive-supervisor-charge-profile.md) | implemented bench experiment; battery sensing and physical validation open |

При изменении решения создать отдельный ADR с причиной, альтернативами, статусом и ссылкой на заменяемое решение. Не смешивать accepted, implemented и hardware-verified.

| ADR-0061 | [Independent charge-only battery surrogate](0061-independent-battery-surrogate.md) | offline implementation; PWM qualification and live adapter pending |

| ADR-0062 | [NCS199A1 high-side shunt candidate](0062-high-side-shunt-candidate.md) | proposed only; hardware, reference, calibration and panel-meter diagnosis open |

| ADR-0063 | [Separate mean-current acquisition](0063-mean-current-acquisition.md) | accepted/implemented; physical passive 500Hz A/B gate passed, active/absolute calibration/actuator gates open |
| ADR-0064 | [AZ324 analog CC/CV feasibility gate](0064-az324-analog-cc-cv-feasibility.md) | proposed; isolated ADJ surrogate and model only; no connected implementation or release |
