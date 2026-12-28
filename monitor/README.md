# Charge-05 monitor

CV closed-loop Tests also include **Repeated load switching** (OFF/50/OFF/50/OFF/100/OFF at 12 V) and **Setpoint under load** (12/11/12 V with 50% PWM). These share the same 500 Hz fixture, live telemetry, STOP and ZIP reporting. They are not a DC-versus-PWM comparison; no independently controllable DC load is available through this interface.

## CV-A2: connected loop tests (2026-12-27)

The Tests menu includes `CV closed loop / No load` and `CV closed loop / Load transient`. The latter sweeps 0/20/50/75/100/0% with a compatible 500 Hz fixture. Fresh compatible telemetry and a working fixture are required. STOP requests load OFF; it does not disconnect the PSU. See [test procedure and measurement limitations](../docs/rev.2/analog-cc-cv/closed-loop-tests.md).

Connected tests do not require approval environment variables or a previous no-load run. The load fixture must be configured and available. Window peaks of 14.7 V or more are logged; a sustained mean at or above 14.7 V for 0.5 s ends the trial. The bridge does not turn off the PSU.

Both tests reuse standard Qt client heartbeat, CSV-like MCU diagnostic telemetry, frame checks, new recording sessions, reports, raw JSONL and automatic ZIP export. They describe sampled extrema, observed timing, steps and uncertainty; they cannot replace an oscilloscope, certify instantaneous peak current, or prove safety of reset/power-on.


Из корня репозитория: `./monitor/run` — единое Qt-окно, локальная .venv и собственный SSH tunnel to axon. Первый запуск создаёт venv и ставит зависимости. `./monitor/run --help` показывает CLI. `./monitor/run init` переустанавливает зависимости, `./monitor/run --no-tunnel` использует уже открытый туннель, `./monitor/run --terminal` stdlib fallback. `./monitor/run install-opi axon` — установка/обновление bridge с автоматическим запуском и включением автозапуска службы; overlay не меняется без явного флага. Перед обновлением STOP, выключить нагрузки и закрыть GUI. При `--install-overlay` запуск вручную только после перезагрузки и проверки UART. `./monitor/run view FILE` — просмотр сохранённого JSONL.

`New session` завершает текущие отчёты, создаёт новый каталог, очищает графики/счётчики/журнал/HOLD и продолжает получать данные по тому же TCP. При активном автотесте запрашивает подтверждение: прежний отчёт получает status=session reset, MCU не сбрасывается. Старые файлы не удаляются. `--no-log` сбрасывает только память. Частичная строка TCP относится к сессии, в которой получена полностью.

`charge05-data/` и `.venv/` локальны, не коммитятся. Прежние логи в корневой charge05-data/ и старый venv не переносятся/не удаляются. OPI файлы в opi/, shell scripts в scripts/, Python tests в tests/. 

## Control and ZIP

Update axon with `./monitor/run install-opi axon` (no overlay; automatically enables and starts the service). Verify actual UART0 TX pin before connection; see [ADR-0047](../docs/decisions/0047-s72-host-autotest.md). Qt Set voltage and Run autotest require a live capable/calibrated MCU, IDLE before first ARM. STOP returns PWM0 (PSU remains energized); disconnect/timeout disarms. GUI default10V on v4 (12V on older live firmware), confirm rated load; upper range no load only. `Export ZIP` saves the current session raw/HOLD/summary to a ZIP outside the recording folder, no unrelated files or symlinks, inactive test only. Terminal remains read-only. New session disabled while remote active. Existing legacy logs remain readable.

13.12 recovery: Export ZIP creates a snapshot next to session folder (no file chooser), including during manual remote HOLD/ADJUST. Compression does not block telemetry; blocked only while a test report is active or an export is in progress. SET warning checkbox lasts until New session/restart; AUTO still asks. Disabled SET shows reason, local manual target needs STOP first. [Details](../docs/rev.2/uart-remote-control.md).

Guided **Load autotest** (update OPI bridge and local client together): select one or two previously used heating strips and ceiling12/13/13.5/14.2V. Follow connect/disconnect prompts, no acknowledgement clicks after initial confirmation. Three cycles per voltage; final two-strip cycle includes20min supervised thermal dwell. Use rated DC switching, independent current/power limit and temperature monitoring; no battery/inverter/LED. Separate -load.jsonl/HOLD/summary in Export ZIP. [Plan](../docs/rev.2/fb-completion-plan.md). Software CI passed, physical validation pending. Update using git pull --ff-only and ./monitor/run install-opi axon; the service starts automatically. No AVR upload.

Latest [ADR-0049](../docs/decisions/0049-rev2-105w-10a-envelope.md): Load autotest diagnostic limits10A/105W, loaded ceiling14.2V unchanged. New abort reasons distinguish current/power/voltage/communication. Update bridge+GUI together, no AVR upload. Independent limits and supervision required.

Autotest result: dedicated persistent result label below load instructions, logs reason and terminal sample (stage/cycle, target/output voltage, current/power, fault). Retained until next witnessed test or new recording session; interruptions distinguished from controller-reported failure. Summary JSON includes reason and last_sample. Local monitor change only.

Experimental UART v4: [10–14.5V range and deployment](../docs/rev.2/fb-lower-range-v4.md). Install the new bridge on axon and restart the service before flashing v4; new bridge still supports v2/v3. GUI reads the actual wire version, AUTO starts at10V on v4; guided load test remains12–14.2V. No change to safety limits.

Opt-in switched-load GPIO fixture (feature/axon-supervisor): see [wiring, gate test, permissions and GUI operation](../docs/rev.2/battery-surrogate-fixture.md#gpio-fixture-software-1512--opt-in-supervised-only). Existing manual Profile/Load unchanged. No AVR upload; GPIO disabled unless explicitly configured.

After a successful gate-only test on axon, STOP/close GUI and physically disconnect both strips. Enable GPIO access and restart the service with `ssh axon 'sudo bash -s -- /dev/gpiochip0' < monitor/scripts/enable-load-fixture.sh` (verified chip only; if sudo requires a terminal, copy script to axon and execute with `sudo bash`). Run `./monitor/run` and verify GPIO OFF, use Profile + GPIO, not Profile (manual loads). No AVR upload.

Hardware PWM0 migration and passwordless delegated updates: [procedure](../docs/rev.2/battery-surrogate-fixture.md#uart3-and-hardware-pwm0-1512). Only one shared hardware PWM channel; existing discrete mode retained until explicit migration. No AVR upload.

Independent virtual battery offline preview: `python3 monitor/opi/battery_surrogate.py --voltage-mv 14200 --seconds 120`. CSV ideal model only; no GPIO/UART I/O. See [model and qualification gates](../docs/rev.2/virtual-battery-model.md).

## Window layout and charts

The main window remembers geometry, the width of CURRENT VALUES/sidebar, and EVENT LOG height in local Qt QSettings (`Charge-05` / `Monitor`; saved on normal close). No command, test or plot zoom is persisted. **Reset zoom** restores Follow, 30 s, EMA, automatic Y ranges and the full PWM range without clearing samples or sending commands. Charts are 3×2: voltage/current, power/PWM, temperature/regulation error. Error is raw OUT−TARGET in mV (negative = undershoot); no target, missing/frozen/fault samples are gaps. The offline viewer shares the charts and reset button. No dependency or axon update needed.

## Current telemetry — 15.12
[ADR-0063](../docs/decisions/0063-mean-current-acquisition.md): GUI SHORT is the original four-conversion measurement; AVG is the independent 128-conversion nominal10ms mean. Charts and rolling mean range use valid AVG; invalid mean is a gap/`--`, not a substitute short sample. Terminal fallback shows AVG and SHORT for extended frames. All JSONL fields remain available, including observed peak and estimated mean power. No automatic zero calibration. `PWM autotest` runs 37 passive single-channel stages; default new session, optional Keep current session; automatic ZIP. [Test and limits](../docs/rev.2/pwm-acquisition-autotest.md), [measurement contract](../docs/rev.2/current-mean-acquisition.md).

## Control panel, menus and preferences

Voltage: remembered setpoint (default 10 V), Set voltage without confirmation. STOP also requests fixture OFF and is not a physical disconnect. Load uses the single PA5/PWM0 output, with no A/B selector. Choose time (0 = until OFF while connected and guarded) and a duty in steps of 10 percentage points. 0% means OFF; nonzero commands require Start and supervision. For the single fixture, the obsolete 12 V A+B active-target cap is removed; SET still uses the supported firmware range and the existing measured voltage/current/power guards. No ADC diagnostic operation for the combined fixture. The status shows commanded state, not physical feedback; stale state is UNKNOWN. Install matching GUI and axon backend before use. The PWM-enabled bridge configuration now expects PA5 to be physically wired to a single driver, not to a dual-channel H-bridge. Do not reuse this build with the old driver wiring.

Settings → Zero current display is available after at least 2 s of stable passive OFF mean128 data. Confirm that no physical current path is conducting. The axon process saves a volatile median offset for the numerical AVG display; raw JSONL, charts, range, power, firmware calibration, and all protection checks are unchanged. No automatic recalibration. Reapply after an MCU/axon restart or if the zero drifts again.

Session provides recording and ZIP export; tests share the existing confirmation/Stop/report flow. A/B-specific Profile GPIO, PWM acquisition and Passive current feedback are not applicable to the direct-PWM fixture. **Tests → Virtual battery charge** is the independent charge-only test on a qualified single PA5 load. It requires compatible firmware, 500 Hz PWM0, valid mean128, idle/OFF, a measured same-fixture full-on mean and a qualified peak bound. It runs the bench charge profile, checks `ABS_TAIL`, and archives the automatic ZIP. Test reports distinguish OFF observed in telemetry from physical verification. See [the test contract and open physical gates](../docs/rev.2/virtual-battery-integration.md#virtual-battery-charge-on-single-pa5).

Display preferences (snapshots and Follow log) also persist locally; the explicit saved GUI preference takes precedence over the launcher's initial snapshots default. Load Stop is active only for a pending/active load; use Tests → Stop running test during OFF intervals of a passive test.


15.12: Fixed missing in-window menus by explicitly disabling native/global menu export on Dashboard; compact fixed-width voltage, duty and duration inputs, Time last, graph tools inline (wrap only on narrow windows), explicit spin/combo arrows and gray scrollbar handles. Added actual menu opening/geometry regression. UI only; no control/firmware changes.


## Добавление стендовых тестов в GUI (обязательный порядок)

По указанию пользователя 15.12.2026 штатная точка запуска новых интерактивных стендовых испытаний — меню **Tests** в едином Qt-мониторе. Основная панель остаётся для ручного управления Voltage/Load и графиками. Не добавлять отдельные кнопки тестов, отдельные окна мониторинга или обязательный запуск CLI. CLI можно сохранить как вспомогательный инструмент диагностики, но не как второй управляющий клиент. Это правило не относится к офлайн-симуляциям, unit-тестам и CI, которые не управляют стендом.

Эталон существующей реализации: [feature/axon-supervisor](https://github.com/naked-singularity/charge-05/tree/feature/axon-supervisor/monitor) (AUTO, LOAD, PROFILE, PROFILE GPIO, PWMTEST); [feature/axon-battery-integration](https://github.com/naked-singularity/charge-05/tree/feature/axon-battery-integration/monitor) (FEEDBACKTEST с реальным backend). В старых ветках, включая rev-2 до интеграции UI, этих точек может ещё не быть: проверить целевую ветку и актуальный контракт, согласовать перенос общего UI отдельно; не сливать чужую незавершённую работу и не выдавать отсутствующую возможность за доступную.

### 1. Контракт испытания

- Определить уникальные идентификаторы команды и вида отчёта (test_kind), назначение, конфигурацию, допустимые диапазоны и условия начала/завершения. Использовать существующий backend axon (monitor/opi/uart_remote.py, uart_bridge.py и профильные модули), не реализовывать второй алгоритм теста в GUI. Для нового backend-командного теста предусмотреть явный флаг готовности в телеметрии (по образцу pwm_test_capable / feedback_test_capable), владение управлением, PING/lease, STOP, контроль таймаутов и безопасное завершение при потере связи, невалидных данных или ошибке. Параметры и физические ограничения проверяет backend, не только клиент.
- Не включать экспериментальный тест без необходимых локальных разрешений/конфигурации и физической квалификации. Соблюдать актуальные ADR; существующие напряжение, ток, мощность, тепловые ограничения и защиты не ослаблять ради запуска теста.

### 2. Пункт меню и окно подтверждения

В monitor/uart_gui.py:

1. Добавить понятное английское название в TEST_NAMES, QAction в Dashboard.__init__ (self.tests_menu), до разделителя и Stop running test. У QAction начальное состояние disabled; меню должно оставаться локальным (setNativeMenuBar(False)). Существующий FEEDBACKTEST — пример отдельной команды без аргументов, LOAD — пример с параметрами.
2. В Dashboard.confirm_test(kind, value) добавить описание и, если нужно, поля параметров. Окно содержит цель и последовательность/примерную длительность испытания, требования к прошивке/конфигурации и подключению, начальное состояние нагрузок и контроллера, допустимые пределы, действия оператора, необходимые внешние измерения, условия прерывания и предостережения. Для A/B указывать, какие каналы электрически ON/OFF, не требовать физического отключения постоянно подключённых каналов без необходимости. Не заменять описание ссылкой на документацию. Явно указывать, что STOP не обесточивает БП; программное OFF не является независимым физическим подтверждением.
3. Использовать существующий QDialog: кнопки Start test и Cancel (Cancel по умолчанию), галочка Keep current session в каждом окне, по умолчанию снята и не переносится между запусками. Cancel/закрытие не посылает команду и не меняет сессию. При принятии вернуть (text, keep.isChecked()), где text — проверенная команда с допустимыми аргументами. Не создавать отдельный диалог для каждого теста без необходимости.
4. В Dashboard.render() вычислять доступность из свежей совместимой телеметрии, capability и специфических условий теста; добавить QAction в общий test_actions, чтобы учитывать активную нагрузку, pending, busy, running. Не разблокировать тест на устаревшем/отсутствующем состоянии. Если backend не поддерживает тест, пункт недоступен; дать понятный tooltip о требуемой версии/конфигурации.

### 3. Запуск, остановка и сохранение

- Зарегистрировать QAction в actions внутри run_gui(), использовать общий send(kind). Он повторно проверяет доступность после закрытия диалога (состояние может измениться), проверяет IDLE/отсутствие целей, активного PWM и нагрузки и наличие записи. По умолчанию receiver.new_session() + window.replace_session(); если Keep current session включена — текущий каталог и данные сохраняются. Затем window.begin_auto() и receiver.command(text) через уже подключённый Receiver. Не запускать CLI в subprocess и не открывать второй TCP-сокет из GUI. Переносить команды существующих CLI через этот же backend-контракт (пример monitor/feedback_test.py → FEEDBACKTEST).
- Backend публикует test_kind, test_state RUNNING/DONE/FAILED, события TEST_START/TEST_END, причину и необходимые параметры/стадию в телеметрии. Использовать существующие heartbeat, Dashboard.advance_auto(), State.observe_test_result() и TestReports (monitor/uart_tui.py). При необходимости добавить специфический таймаут и критерий безопасного конца в advance_auto(), а также отдельный суффикс -<kind>.jsonl и существенные поля terminal summary в TestReports. Для тестов с аргументами учитывать полную строку команды при распознавании вида теста.
- Stop running test должен работать в любой фазе, включая пассивные интервалы с нулевой уставкой/нагрузкой. При ошибке, разрыве, закрытии окна, таймауте или неполученном подтверждении выполнять предусмотренный abort/STOP и сохранять причину; не утверждать OFF/DONE без соответствующего свидетельства. Не менять существующие защиты или правила исключительного владения. Не перезапускать тест автоматически.
- Записывать общую raw-сессию и отдельный JSONL теста, HOLD при наличии, summary с терминальным результатом и launch.summary.json; использовать существующий автоматический Export ZIP после завершения/прерывания, включая Keep current session. Не открывать произвольные пути из GUI для отдельных тестов и не терять предыдущие отчёты. Физическое подтверждение безопасности остаётся отдельным требованием.

### 4. Проверки и сдача

- Добавить регрессии в monitor/tests/test_gui_smoke.py: доступность/недоступность по capability и состоянию, открытие описания, Cancel без запуска/ротации, обе ветви Keep current session, команда через общий путь, Stop (включая OFF), terminal/abort и ZIP. При изменении backend проверить соответствующие тесты Remote/bridge, ownership, timeout/STOP, отказ датчиков и защитные границы. Использовать имитацию телеметрии/нагрузок, не запускать аппаратный тест без разрешения.
- Обновить профильный документ испытания, monitor/README.md (операторское название и условия), docs/status.md и docs/validation.md. Указать ветку, SHA, программные проверки и оставшиеся физические gates. Не требовать лишних экспериментов ради UI. Не переносить прошивку/другие feature-ветки только ради пункта меню.

### CV-A2: CV J2 open / ADC acquisition and PWM phase
Requires matched cv-isolated/bridge/Qt build, freshly echoed 12.000 V equivalent,
J2 physically open, unloaded fused PSU and independent cutoff; no battery or
inverter. Tests menu, 2 s settle + 30 s passive capture, 70 ADC configurations.
STOP holds PWM and does not disconnect PSU. Raw wire/ADC samples and summary
are included in automatic ZIP. See [diagnostic procedure](../docs/rev.2/cv-adc-acquisition.md).

## CV-A2 passive comparisons and offline headroom

**Tests → CV J2 open / Passive load sweep** and **Tests → CV J2 open / Passive repeated switching** use the same Axon 500 Hz PWM fixture and reports as the J2-closed trials. The GUI confirmation is an operator declaration: software cannot sense J2. Power down and physically verify J2 OPEN before energizing. Independently qualify load/current, OVP, physical cutoff and initial output; never connect a battery/inverter. STOP commands load OFF but does not disconnect PSU. Update Axon bridge and Qt together. The tests cannot prove absence of short peaks; compare ADC windows and UART faults with the connected run only under documented conditions.

Offline analysis of an existing no-load CV capture (no hardware commands):

```sh
python3 monitor/scripts/analyze_cv_capture.py path/to/session.zip --output cv-headroom.json
```

This reports 13 V tracking shortfall and the available channel medians, not proven actuator saturation. For the 64-conversion PA7 min/max windows there are blind intervals; no continuous raw-ADC mode is claimed.

## Independent diagnostic (read-only, offline candidate)

Settings > Diagnostic scope opens a separate read-only view on TCP localhost:8766. The independent diagnostic service is opt-in and never replaces UART3/control service. The scope has **Start raw capture / Stop raw capture** and **Export ZIP**: the former stores incoming JSONL losslessly in a bounded temporary file (256MiB cap), the latter archives original JSONL, raw per-sample CSV and metadata. Capture is stopped when the threshold-triggered view freezes. Export ZIP **before closing the scope**; temporary raw data is removed on close. No automatic upload, bench control or service deployment. Source and safety checklist: [preassembly dossier](../docs/rev.2/analog-cc-cv/independent-diagnostic-preassembly.md).

## reticul — независимый диагностический модуль (пилот)

На рабочей станции: `./tools/reticul-pilot.sh check` (ERC, netlist, сборки обоих MCU, тесты). На Axon **после проверки монтажа и GPIO**: `./monitor/scripts/reticul-axon.sh check`, затем `install`, затем `start` в отдельном терминале. В другом терминале на рабочей станции `./monitor/scripts/reticul-axon.sh tunnel`; откройте обычный `./monitor/run` и `Settings > reticul scope`. Axon UART3/порт 8765 остаются без изменений. Команда `start` открывает UART2 и I2C0, поэтому запускать её только после проверки питания, уровней и распиновки; скрипт сам не меняет pinmux. Обе прошивки загружаются вручную на соответствующий физический ATtiny404 через отдельные UPDI-разъёмы после проверки подключения.
