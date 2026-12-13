# Charge-05 monitor

> **Current:** [bidirectional UART and OPI autotest](../docs/rev.2/uart-remote-control.md). Qt Set target/STOP/Run autotest, current single firmware s72-uart. Prior read-only/MCU autotest descriptions below historical.

Из корня репозитория: `./monitor/run` — единое Qt-окно, локальная .venv и собственный SSH tunnel to axon. Первый запуск создаёт venv и ставит зависимости. `./monitor/run --help` показывает CLI. `./monitor/run init` переустанавливает зависимости, `./monitor/run --no-tunnel` использует уже открытый туннель, `./monitor/run --terminal` stdlib fallback. `./monitor/run install-opi axon` — только при необходимости установки bridge, не меняет overlay без явного флага. `./monitor/run view FILE` — просмотр сохранённого JSONL.

`New session` завершает текущие отчёты, создаёт новый каталог, очищает графики/счётчики/журнал/HOLD и продолжает получать данные по тому же TCP. При активном автотесте запрашивает подтверждение: прежний отчёт получает status=session reset, MCU не сбрасывается. Старые файлы не удаляются. `--no-log` сбрасывает только память. Частичная строка TCP относится к сессии, в которой получена полностью.

`charge05-data/` и `.venv/` локальны, не коммитятся. Прежние логи в корневой charge05-data/ и старый venv не переносятся/не удаляются. OPI файлы в opi/, shell scripts в scripts/, Python tests в tests/. 
