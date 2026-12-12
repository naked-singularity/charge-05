# Проверки Rev.2

До миграции: [история проверок](https://github.com/naked-singularity/charge-05/tree/0eaacf4365ff0bde73ea36ea7477c1a54eff1cde/docs/validation.md). CI 48928107082 прошёл S72 host/AVR и UART/PTY/TCP tests. После миграции эти результаты не являются проверкой нового HEAD. Новая CI должна собрать четыре активных профиля, проверить host regression и Python/Bash. Не заявлять PASS до результата.

Физическая проверка обязательна: VDD/F_CPU, ADC против DMM, UART pull-up/ODME, отсутствие подпитки, безопасный старт/RESET, выбросы и динамика под нагрузкой, температурная устойчивость, 100 W бюджет, runtime stack, проверка схемы/монтажа. Не подключать АКБ на стенде. См. [roadmap](rev.2/roadmap.md) и [измерения](measurements/README.md).

Миграция `13f4e3b` — CI [48930908897](https://github.com/naked-singularity/charge-05/actions/runs/48930908897) PASS. Последующий рефакторинг требует отдельного CI; host tests теперь test/host и проверка C UART encoder.
