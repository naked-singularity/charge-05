# Adaptive FB v2 — S72

13.12.2026: пользователь поручил Adaptive v2 после [первых физических тестов](../measurements/2026-12-13-s72-adaptive-v1-bench.md), подтвердил прежнюю 450mA LED нагрузку. [v1](adaptive-fb-v1.md) и Auto v4 сохранены в истории. Приоритет — минимум компонентов, не менять электрические уставки.

## Изменения

- Ошибка знака реакции <=40mV не повышает gain (ранее >24mV могло поднять его до 32 даже при одном шумовом выбросе -27mV). Остальной шумовой порог 24mV и quiet-window 30mV/5 loops сохранены. Три последовательные квалифицированные малореактивные положительные пары (>=16 counts, |dV|<=24mV) при error>=1600mV позволяют вернуть завышенный gain к 16 и возобновить прежний fast-search cap 82. Не снижать gain без evidence.
- Верхняя область: только при VOUT>=13000mV, 45<error<=250mV, VOUT ниже цели, quiet-window и duty<4096. Накапливаем реакцию от anchor до >=8 counts. При |dV|<=24mV увеличиваем нижнюю границу шага 1→2→4→8 counts по одному уровню на окно. Это не глобальная оценка крутизны. При |dV|>24mV, обратном ходе, неустоявшемся окне, выходе из области, смене цели/reset/fault сбрасываем boost/evidence. Шаг в верхней зоне остаётся ограничен 8 counts; при ошибке <=45mV обычный шаг/прежний HOLD, вниз прежние ограничения. Нет экстраполяции рабочей точки или скачков к 100%. Низкий response не считается HOLD; LIMIT только прежнее фактическое насыщение. Отдельный статус low-response не добавлен (UART v2 без изменений). 
- Пороги 8/13.8V, уставки 12–13.5V, ADC, GPIO, RC, частота PWM, интервалы, fault latch и LED/UART не изменены. RAM model cleared on target change, no EEPROM, no PID. Карта рабочих точек и VDD duty compensation отложены. Новые численные пороги — инженерные начальные настройки; не гарантия отсутствия overshoot. При резком росте крутизны задержка/шум могут скрыть реакцию.
- Проверки: существующие host/AVR tests, регрессия -27mV, восстановление после gain32, cumulative boost/reset и shallow synthetic upper models (reachable/limit), 24 прежних 12V scenarios. Модель верхней зоны не реальная статическая характеристика. Физическая проверка обязательна.

## Питание (стенд, рекомендации не production BOM)

Перед v1 тестами пользователь заменил 100nF возле LM7805 полимером 10uF low ESR; после добавил 330nF в параллель и 330nF у ATtiny404 (старый 100nF). Сторона LM7805 неизвестна. TUI около 5.09V, прошлый VDD 5070–5084mV; изменение среднего не доказательство уменьшения ripple. Минимум: вход LM7805 1uF X7R 25–50V (эффективная емкость >=0.33uF при DC bias); выход LM7805 имеющийся 10uF polymer 10–16V или подходящий по напряжению; у MCU непосредственно VDD/GND 0.33–1uF X7R 16–25V, короткие выводы. Один 1uF вместо нескольких параллельных 330nF в одной точке, но не вместо пространственно разнесенной развязки. Если полимер на входе, проверить напряжение номинала (>=25V предпочтительно) и наличие выходной/локальной развязки; не утверждать монтаж до уточнения. При быстром спаде входного питания проверить обратный ток L78, особенно при большой выходной ёмкости/внешнем питании. Не менять ADC/gate RC. Источники: https://www.st.com/resource/en/datasheet/l78.pdf ; https://onlinedocs.microchip.com/oxy/GUID-05624835-FA79-4FB8-AB53-EB1F2D7BCC20-en-US-10/GUID-7A550808-7477-41AF-9DDC-71245C17F9C7.html . Проверка DMM и scope на VDD/GND, сравнение одинаковых режимов, не обещать улучшение ADC от новых C.

## Стенд

Сначала 3–5 запусков 12V без нагрузки, затем с прежней LED при допустимом напряжении, HOLD 30s, reset. Сравнить median/max duration, peak, PP, fault/gaps, VDD. Верхняя зона сначала без нагрузки, далее только нагрузка с подтвержденным рейтингом до 13.5V; проверять DMM и ток. Не пытаться программно преодолеть физическое 13.449V@100% PWM. Не менять R0/Rlim, не подключать АКБ/инвертор, независимые защиты и scope остаются открыты.

## CI 13.12

CI [49077183450](https://github.com/naked-singularity/charge-05/actions/runs/49077183450) на 8a62eff — PASS: C regressions при 4500/5000/5500mV, ADC/UART, UBSan synthetic models, 15 Python tests, shell syntax, local links, AVR locked/normal. 24 прежних 12V synthetic cases без изменений времени/peak относительно v1 (10.340–13.630s, max peak 12059.8mV). Дополнительный upper model (старт 2949 counts/13375mV, tau=100ms) с потолком 13449mV достигает duty4096 за 35.485s без HOLD; с достижимой целью (slope=0.5mV/count, ceiling=13530mV) достигает HOLD за 16.450s при duty3149/13475mV. Это отдельные синтетические сценарии, не прогноз времени реального стенда; сравнение с измеренным v1 262.130s до LIMIT лишь ориентир, не прямой model-to-model benchmark. Noise recovery и withdrawal of boost regression PASS. AVR normal 3750/4096 B Flash (91.6%, +234B vs v1, free 346B); static SRAM 70/256B, CAL LOCK 2414B/70B unchanged. Control +1B vs v1; stack/timing не измерены. [HEX artifact](https://github.com/naked-singularity/charge-05/actions/runs/49077183450/artifacts/16660229266). Физическая проверка v2 не проводилась.

Уточнение пользователя: LM7805 IN 22uF electrolytic, OUT 10uF low ESR polymer, ATtiny VDD 330nF ceramic. [Автотест и оптимизация](fb-autotest.md); не менять C между сопоставляемыми прогонами.

[Физические ручные тесты v2 и анализ интервала PWM](../measurements/2026-12-13-s72-adaptive-v2-bench.md): 12V ~11–12s, upper step acceleration, 13.5V loaded HOLD 125s due to inferred 26–45mV acquisition gap. Proposed 15-loop first, adaptive wait thereafter, preserve physical qualification times. No code/threshold changes.

Superseded by [Adaptive v3](adaptive-fb-v3.md) after user approval. v2 physical results retained.
