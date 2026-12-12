# Проверки Rev.2

До миграции: [история проверок](https://github.com/naked-singularity/charge-05/tree/0eaacf4365ff0bde73ea36ea7477c1a54eff1cde/docs/validation.md). CI 48928107082 прошёл S72 host/AVR и UART/PTY/TCP tests. После миграции эти результаты не являются проверкой нового HEAD. Результаты актуальных запусков ниже.

Физическая проверка обязательна: VDD/F_CPU, ADC против DMM, UART pull-up/ODME, отсутствие подпитки, безопасный старт/RESET, выбросы и динамика под нагрузкой, температурная устойчивость, 100 W бюджет, runtime stack, проверка схемы/монтажа. Не подключать АКБ на стенде. См. [roadmap](rev.2/roadmap.md) и [измерения](measurements/README.md).

Миграция `13f4e3b` — CI [48930908897](https://github.com/naked-singularity/charge-05/actions/runs/48930908897) PASS. Host tests теперь test/host, отдельно проверяется C UART encoder.

## Рефакторинг 276bb7e

[CI 48931166058](https://github.com/naked-singularity/charge-05/actions/runs/48931166058) — полностью PASS. Пять прогонов C (10/15/47k при 5000mV, 10k при 4500/5500mV), UART encoder, пять Python tests, Bash syntax, все четыре AVR сборки и загрузка HEX artifact PASS.

| Environment | Flash / 4096 B | Static SRAM / 256 B |
|---|---:|---:|
| s72-v4 | 1546 | 0 |
| s72-manual | 1078 | 0 |
| s72-uart | 2684 | 61 |
| s72-uart-manual | 2102 | 59 |

Не включает стек. Предупреждения host UART stub о неиспользуемых переменных/функции устранены последующим разделением состояния приложения/encoder и проверкой DRE-not-ready; добавлен -Werror для host. Новый CI дополнительно проверяет локальные inline Markdown пути, не внешние URL или anchors.

## Финальная проверка рабочего кода

[CI 48931707178](https://github.com/naked-singularity/charge-05/actions/runs/48931707178) на `6d7bb47` — PASS: пять C-конфигураций и UART encoder с -Werror без предупреждений, пять Python tests, Bash syntax, локальные Markdown пути, четыре AVR profiles и HEX artifacts. Размеры Flash/static SRAM совпадают с таблицей 276bb7e. Стек, UART/OPI и физические испытания остаются открытыми. Последующий коммит фиксирует только этот результат, без изменения проверенного кода/конфигурации/тестов.

## Кнопка / ADC — этап 1

Новые button профили сохраняют Auto v4, измерение и пороги. В CI добавлены host-проверки нормализации входа, bounce, удержания при старте и длинного нажатия; две AVR сборки. Результат нового CI пока не подтверждён. Аппаратная проверка и калибровка ADC открыты. [Порядок испытаний](rev.2/fb-button-adc-stage.md).

[CI 48942566354](https://github.com/naked-singularity/charge-05/actions/runs/48942566354) (`b7a140b`) завершён успешно. В следующем коммите по указанию пользователя два временных профиля удалены, основной s72-uart получает тот же BENCH_BUTTON=1. Шесть C-конфигураций и четыре AVR профиля в новом CI; его результат ещё не подтверждён. Фактический ADC делитель подтверждён сообщением пользователя, точность и аппаратная кнопка не проверены.

[CI 48943777229](https://github.com/naked-singularity/charge-05/actions/runs/48943777229) (`bb907f7`) PASS. Этап 2: новый делитель, host regression сравнивает все 16369 возможных сумм 16 ADC с эталонной 64-bit арифметикой при VREF 4500/5000/5500mV, монотонность и пороги; старые пять конфигураций сохранены. Новый CI пока не подтверждён, аппаратная точность открыта.
