# Charge-05 — правила работы

- Work in the main checkout (`charge-05`) and switch branches there. Do not create additional Git worktrees, even temporary ones, without Andre's explicit instruction. Place any authorized new worktree only under `<project-root>/.worktree/<name>`, never beside the project. Do not move or remove existing worktrees without explicit instruction and a check for tracked, untracked, and ignored local data.

- `axon-batterry` branches from `axon-supervisor` and adds virtual-battery integration. Isolate CV/HOLD smoothing on `feature/s72-cv-hold-filter`; no integration into `rev-2` or `main` without explicit approval. The frozen FB reference is `checkpoint/fb-v5`; older branch names below describe historical work.

- Активная ветка rev-2. main и rev-1 — завершённая исходная Rev.1, rev-1.1 — прекращённая незавершённая модернизация; не сливать её в main. Перед работой проверять HEAD, рабочее дерево, remote, docs/status.md, docs/decisions/README.md и профильные документы.
- Перед вопросами о наличии деталей и утверждением BOM сверять актуальный каталог и брони репозитория naked-singularity/components по его AGENTS.md. Отсутствие записи не означает подтвержденное физическое отсутствие. Сначала искать доступные аналоги и варианты схемы, затем спрашивать пользователя только о действительно неизвестном.
- Источник истины — целевая ветка. Позднее явное решение пользователя имеет приоритет; конфликты отмечать, не угадывать. ADR — решение, статус, причины, альтернативы и критерии проверки.
- Не смешивать основную Rev.2 и стенд S72. Стендовая карта PB1 PWM, PB3 RX через C945, PA1 ADC, PA2 LED, PA3 touch, PB2 open-drain TX, PA5 диагностика не является основной картой ADR-0021. PA0 UPDI сохранить. Не менять топологию, пины, уставки, калибровку, алгоритм или защиты без согласования. Не переносить уставки Rev.1.
- Корень — PlatformIO ATtiny404, bare metal C. Единственный активный профиль s72-uart, не зарядное устройство. OLED исключён. Не запускать upload/reset/fuse или аппаратное испытание без разрешения и безопасного стенда. Без АКБ и инвертора; физическое ограничение и безопасные уровни UART обязательны.
- Согласованно менять код, контракт, тесты и документацию. Не коммитить логи, бэкапы, секреты, build-артефакты. Сохранять измерения, схемы и технические решения. Различать расчёт, host test, AVR build и физическую верификацию.
- Смысловые коммиты, чистое дерево, push в rev-2 разрешён, без force push. Feature-ветки от rev-2 допустимы. Merge в main только по явному согласованию завершения и после физической верификации; CI сам по себе недостаточен. GitHub API допустим при отсутствии локального Git. Обновлять status/validation; сообщать SHA, проверки, блокеры.

- Основной рабочий профиль FB — `s72-uart`. По указанию пользователя от 2026-12-12 изменения вносить непосредственно в него, не размножать PlatformIO environments на каждую правку. По указанию от 2026-12-13 остальные профили удалены; TUI — единственный штатный клиент мониторинга. Сохранять исторические измерения и решения, не восстанавливать снятые режимы без согласования.

- Исторически 13.12 пользователь запросил отдельный s72-autotest; с ADR-0047 он удалён из активного дерева, общий регулятор с s72-uart; не вводить другие варианты без согласования. Автотест только наблюдаемый стенд, по умолчанию 13.5V по последнему указанию пользователя от 13.12; при смене нагрузки снизить S72_TEST_MAX_MV до допустимого напряжения, верхний диапазон лишь с подтверждённой нагрузкой/без неё.

- 13.12: в инструкциях по подключению ATtiny404 всегда указывать имя порта и физический номер ножки SOIC-14, при необходимости ADC/mux. Стенд ACS712-20A перенесён на PB0 (ножка 9/AIN11), PA7 (5) больше не используется для тока; PB1 (8) без назначенной функции в firmware. Это не изменение production pinout ADR-0021/0022. I²C на текущем стенде не требуется.

- 13.12: по запросу пользователя штатный клиент `uart_tui.py` теперь открывает одно Qt-окно с текущими значениями, журналом и графиками. `--terminal` — запасной режим того же клиента без отдельного окна; отдельный `uart_graphs.py <log>` только просмотр сохранённого лога. Не запускать два активных TCP-клиента. Общие parser/State/отчёты, wire protocol и firmware неизменны.

- Монитор перенесён в корневой `monitor/`, запуск `./monitor/run`, скрипты в `monitor/scripts/`, OPI в `monitor/opi/`, локальные `.venv/` и `charge05-data/` игнорируются Git. New session меняет только клиентскую сессию; не посылает команду MCU. Не переносить старые пользовательские файлы автоматически.

- 13.12: user approved v5 and NTC telemetry on PA5 (SOIC14 pin3/AIN5), replacing VGS diagnostic on PA4 (pin2) with flag bit4, ACS unchanged. TTC05 10k assumed TTC05103 nominal B4050 (verify actual marking); host temperature EST, no protection/production changes. See docs/rev.2/adaptive-fb-v5.md.

- 13.12: user prioritizes current-first CC/CV+Float, simplicity without significant loss of function, preventing heating with planned managed fan. Treat S72 heating as abnormal disturbance; no automatic temperature compensation, new thresholds, fan circuit or upper-range resistor changes without agreement. Resume via docs/rev.2/bench-handoff.md. Preserve physically tested v5 baseline and evidence; keep ACS as new diagnostic current source with calibration limits.

- 13.12: ADR-0046 supersedes the 13.5V default for current supervised no-load upper-range trial: target14.5V, trip14.8V, Rlim470 selected, existing Rpar1030k retained. NTC disconnected with pullup retained. No loaded upper-range operation or future Rpar220k installation assumed; no bypass of PSU OVP.

- 13.12: ADR-0047 approved by user: single s72-uart, PB1 (8) PWM WO1, PB3 (6) C945 inverted RX, PB2 (7) OD TX unchanged. Auto sequence on axon; bounded leased targets, local button/ADC fault priority. Keep existing thresholds/RC/ADC. Old separate profile historical. Do not attach RX until PWM wire moved and new build verified.

- ADR-0047 software passed CI49132740505; use one s72-uart environment. Prior autotest instructions and pin maps are historical, not applicable to new active build. All physical RX and PWM tests pending.

**Final reconciled build**: a01eaa44, [CI49133201916](https://github.com/naked-singularity/charge-05/actions/runs/49133201916) PASS; 3886/4096 B Flash (210 B free), 74/256 B static SRAM, calibration lock2440B/74B. +10B vs old manual3876, −160B vs old auto4046. C/32 Python including PTY/4 Qt/links/shell and exact v5 trace+models passed. Both histories retained, no force. Firmware and OPI/GUI must be upgraded together; prior parallel protocol incompatible. Actual UART RX, stack/cadence and hardware lease still pending. Do not run load/battery tests before the physical gate.

- Routine upload clarification (13.12): on the current known pin map with stable power at both ends, UART need not be physically disconnected for SerialUPDI updates; STOP and end remote control first. Disconnect for unknown firmware, pin-map change, power-off or OPI reboot. See docs/rev.2/uart-remote-control.md.

- 13.12 latest user direction ADR-0048: Rpar220k selected, installation not confirmed; stage1 user confirmation, stage2 post-change clean supervised14.5V auto. Guided host load autotest only previously used self-reducing-current heating strips, one then two parallel, no LED/extra load; max experimental test ceiling14.2V, AVR14.5/14.8 unchanged. No new production safety decision.

- Latest ADR-0048 status: user confirmed Rpar220k installed, clean post-change auto14.5V passed, stages1/2 closed. Next stage3 fail-safe before guided loads; no change to firmware, OVP or battery permission.

- Latest ADR-0048 status: stage3 accepted by user; recorded STOP/local takeover/LOW effective PWM0/restart; exact isolated lease timeout unmeasured. Proceed to supervised guided one-strip then two-strip loads within limits; no battery permission.

- Latest user decision ADR-0049: project output budget105W, independent current ceiling10A, PSU target ceiling14.5V; battery target14.2V and guided loaded ceiling14.2V unchanged. Supersedes100W/6A host test limits. Do not infer validated continuous105W or modify MCU trip/OVP; no battery permission. Host diagnostic limits not standalone protection.

- Latest FB gate: stage4 accepted after one-strip14.2V and two-strip13.5V tests; expected host106.353W abort at14.2V, not full loaded pass. Stage5 thermal still pending (recommend13V two strips with supervision and independent limits), then stage6. Active CC/CP future. No battery permission.

- Current milestone: FB intermediate baseline accepted by user, stages1–6 closed within tested scope. Read docs/rev.2/fb-intermediate-baseline.md before next tuning session; preserve reference checkpoint/fb-v5-20261213. Thermal manual13V dwell21min11s, fixed PWM, no faults; no measured temperature/hot-load-release proof, no battery permission. Further FB algorithm tuning only in separate session at user direction.

- Latest explicit user direction: all FB optimization work stays on `feature/uart-lean-v3` (or separate experiment branches); do not merge or cherry-pick into `rev-2` or `main` without explicit user permission. Preserve working `rev-2` and checkpoint. Simplify PA2 LED to steady healthy/on, off at boot/LIMIT/fault; PA3 button stop/reset to passive only, no voltage selection. Do not clear latched faults automatically or re-arm remotely while button held. Keep telemetry states independent of LED.

- 15.12 user direction: both existing thermal-cable channels A/B remain physically wired in normal operation. Electrically OFF is the normal idle configuration; do not require physical removal merely for GPIO tests. Single-channel tests mean one energized, the other OFF. Qualify actual current, commanded state and physical safety; retain existing guard limits, no battery/inverter permission. Instructions to the operator must be given directly in chat; repository files are for technical handoff, decisions and evidence.

- 15.12: все новые интерактивные стендовые испытания добавлять в меню **Tests** единого Qt-монитора, с осмысленным названием, окном описания/условий/предостережений, Start test / Cancel (по умолчанию Cancel) и галочкой Keep current session (по умолчанию снята). Переиспользовать единое подключение Receiver, capability-gating, STOP, отчёты и автоматический ZIP; не добавлять кнопки тестов на ручную панель или второй управляющий клиент. Перед реализацией прочитать [обязательный порядок добавления тестов](monitor/README.md#добавление-стендовых-тестов-в-gui-обязательный-порядок). Если целевая ветка ещё не содержит меню, свериться с актуальными feature/axon-supervisor и feature/axon-battery-integration и согласовать перенос; не делать автоматический merge/cherry-pick. Офлайн/unit/CI тесты не требуют GUI.

Новые программные ограничения и блокировки вводить только по явной просьбе пользователя, заранее сообщив условия и последствия. Существующие защиты не снимать без согласования.

## Перенос работающей диагностики: reuse-first (решение 2026-12-28)

- При выделении измерений существующего стенда в независимый модуль **сначала переноси реальные сигналы, уже работающие входные цепи, ADC-режимы, обработку, калибровку и транспорт** из актуальной схемы/прошивки. Не проектируй абстрактные универсальные каналы и не заменяй проверенные решения новыми без конкретной причины.
- Перед изменением составь точное соответствие «имя в схеме DUT -> физическая точка -> существующий измерительный тракт -> новый тракт». Различай физическое имя сети и название параметра в UI (например, `VS_PA7` / VOUT, `V_CMD` / CV_CMD); не объявляй разные имена электрически соединёнными без проверки.
- Для каждого отличия от работающего образца укажи конкретную необходимость (развязка ответственности, пропускная способность, точность, независимость питания), подтверждение и минимальную проверку. Предложения об отдельном ИОН, защите, новых делителях и фильтрах не превращать в обязательные блокеры без фактического нарушения электрических пределов или согласованного требования.
- Уже выполненные проверки не повторять без изменившихся условий. Не выдавать отсутствие физической квалификации новой платы за дефект действующего стенда. Приоритет — законченный пригодный к сборке перенос, затем обоснованные улучшения.

## Без преждевременной оптимизации. Минимально достаточные проверки

- Сначала обеспечь работоспособность и необходимую безопасность текущего этапа. Оптимизируй только при подтверждённой проблеме, нарушении требования, обоснованном существенном риске или прямом запросе пользователя. Не задерживай следующий этап ради улучшения показателей без практической пользы.
- Для каждой проверки определи, какое решение зависит от результата. Выполняй только минимальный набор, достаточный для этого решения. Используй имеющиеся данные; не повторяй испытания без изменения существенных условий или конкретного сомнения в результате. Обязательные проверки безопасности сохраняй.
- Минимизируй ручные действия и измерения. По возможности объединяй совместимые проверки в один запуск на штатной сборке, автоматизируй переключения, сбор и анализ показаний и формирование отчёта существующими средствами. Не требуй отдельного стенда или переподключений без необходимости.
- Проси пользователя только о действиях, которые нельзя надёжно и безопасно выполнить автоматически. Для ручного замера укажи причину, точки, условия и то, как результат повлияет на следующий шаг. Когда данных достаточно, переходи дальше.

## Компоновка схем KiCad

Размещай небольшие цепи обвязки рядом с выводами обслуживаемого узла. Соединяй их короткими прямыми или ортогональными проводниками, не разбрасывай по листу отдельные блоки из пары деталей, связанные только метками. Метки оставляй для удалённых узлов, общих шин и случаев, когда длинные линии или пересечения ухудшают читаемость. При нехватке места увеличивай лист, а не уплотняй подписи. Проверяй ориентацию и наложения, электрические соединения и ERC. При косметической правке сохраняй состав и связность схемы.

Группируй обвязку по функции: рядом с элементом, работу которого она обеспечивает, а не с диагностическим входом, измеряющим сигнал. Показывай локальные цепи обратной связи и компенсации непрерывными проводниками вокруг активного элемента. Удалённые измерительные ответвления подключай именованными метками, не разрывая основную цепь на рисунке.
