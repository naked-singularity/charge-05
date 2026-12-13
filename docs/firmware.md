# Firmware Rev.2

> **13.12 — current bench:** [UART RX and host autotest](rev.2/uart-remote-control.md), [ADR-0047](decisions/0047-s72-host-autotest-uart.md). PWM PB1, RX PB3, only s72-uart. Earlier pin/profile details below historical.

Единственная активная стендовая прошивка [S72](../src/s72.c), профиль `s72-uart`: bare-metal C, Adaptive FB v2, пороги 8.0/13.8 V, цели 12.0–13.5 V, RC 10k/10k/10uF. PA3 — active-low кнопка с internal pull-up. PA1 — 6.8k/2.2k/100nF, 16 отсчётов, INTREF=2498, gain Q14=16262, offset=-20mV, ADC_CALIBRATED=1 после независимой статической проверки (+15mV при 11.05V). UART v2 9600 8N1, PA4/PA5 диагностические. Для повторной калибровки использовать ADC_CALIBRATED=0 в том же профиле. [Калибровка](calibration.md), [ADR-0034](decisions/0034-s72-two-point-calibration.md).

Чистые функции регулятора: [s72_control.h](../include/s72_control.h); UART encoder: [s72_uart.h](../include/s72_uart.h); тесты: [test/host](../test/host/). В 2026-12-13 удалены неиспользуемые manual/без UART/старый делитель/TTP223 и RC профили. Ветви Auto v4, ADC, debounce, fault, LED и UART сохранены с прежними параметрами. Baseline commit: [3d364df](https://github.com/naked-singularity/charge-05/commit/3d364df40264fa5589d3c9212e32cd8813056321); прежние варианты в [Git](https://github.com/naked-singularity/charge-05/tree/c0af0b8a8f60d388541efcd4274d300f3202e3d8). [Adaptive FB v1](rev.2/adaptive-fb-v1.md) был реализован и частично проверен на стенде; заменён v2, baseline остаётся в Git.

[Стенд](rev.2/fb-breadboard-bench.md), [UART](rev.2/fb-bench-uart.md), [TUI](rev.2/fb-bench-platformio-monitor.md). Это не основная firmware зарядки; только контролируемые испытания без АКБ/инвертора.

[Adaptive FB v2](rev.2/adaptive-fb-v2.md): recovery after noisy reverse pair, bounded cumulative upper-region probe, same UART and fault thresholds. v1 retained as historical comparison. CI 49077183450 PASS; 3750/4096B Flash, 70/256B static SRAM. Physical v2 tests pending.

13.12: добавлен отдельный `s72-autotest` по указанию пользователя; default `s72-uart` прежний Adaptive v2. [Автотест](rev.2/fb-autotest.md), общий ADC accumulator и точный ADC ratio и общие helpers. CI pending.

Optimized build CI 49078511486 PASS: main 3622B Flash/70B static SRAM, auto12 3982B/71B, auto13.5 4000B/71B. [Timing proposal and physical manual data](measurements/2026-12-13-s72-adaptive-v2-bench.md); no change to timing yet.

[Adaptive v3](rev.2/adaptive-fb-v3.md): active manual/auto firmware, 15-loop cadence; four acquisition samples, no protocol change, test durations rescaled. CI pending.

Adaptive v3 CI 49079860595 PASS (3656B main, 4000B auto12, 4018B auto13.5); default auto13.5 per ADR-0040, reduce S72_TEST_MAX_MV for lower-rated load. [Physical runs](measurements/2026-12-13-s72-adaptive-v3-autotest.md).

[Adaptive v4](rev.2/adaptive-fb-v4.md) active manual/auto, variable 10/15/20 loops, elapsed test timing. CI 49082210338 PASS, Flash3906/4060B, static SRAM70/71B; physical v4 pending. Default13.5.

ACS712-20A diagnostic [ADR-0042](decisions/0042-s72-acs712-diagnostic.md), shared manual/auto, PB0 (pin9/AIN11) raw sum4 replaces PA5/ADJ (initial PA7/pin5 superseded), gate retained. No regulation/safety changes. CI PASS 49093053686, 3896/4046B. See [setup](rev.2/acs712-bench-monitor.md).
