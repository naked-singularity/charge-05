# Charge-05 monitor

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
