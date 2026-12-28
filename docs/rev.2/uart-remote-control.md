# S72 — двусторонний UART и автотест на axon

Current contract: [ADR-0047](../decisions/0047-s72-host-autotest.md). Only supervised bench, no battery/inverter, no loaded upper-range test above13.5V. Physical wiring and new RX/lease unverified.

## Wiring

- Move PWM RC input from PB3 (6) to PB1 (8), TCA0 WO1 default 12-bit, same RC/F_CPU. Power off before moving.
- PB2 (7) open drain TX → existing OPI UART0 RX, pull-up only to OPI3.3V, unchanged. PB3 (6) USART RX via C945: OPI UART0 TX through 10k to base; emitter RET; collector PB3. MCU internal pull-up/inversion. Verify C945 B/C/E and OPI debug header labels TX/RX/GND (not 40-pin UART3), idle OPI TX≈3.3V/collector low. Optional 4.7–10k pullup collector to MCU5V for poor edges; optional 100k B-E for floating OPI. GND common to pin14, never connect 5V to OPI signal/supply. For routine UPDI updates of the known current pin map with both supplies stable, UART can stay wired; STOP and end remote control first. Disconnect both signals for unknown firmware, pin-map changes, power-off or OPI reboot; do not connect collector to old PB3 PWM. Keep existing 3.3V pull-up on OPI RX. 
- PA0 (10) UPDI, PA1 (11) VOUT ADC, PA2 (12) LED, PA3 (13) button, PB0 (9/AIN11) ACS, PA5 (3/AIN5) disconnected NTC with pull-up; PA4(2),PA6(4),PA7(5) free.
- Optional UART3 alternative: PA13 TX header8, PA14 RX header10, GND header6; overlay uart3-rx-pullup now supports both signals, use --install-overlay only if deliberately using UART3 and after checking conflicts. Existing UART0 on axon does not need overlay or reboot.

## Update

Safe bench, no battery/inverter. Initial migration requires disconnected UART signals; routine updates on the existing known pin map with both supplies stable do not. Stop remote control first:
    git pull --ff-only
    ./monitor/run install-opi axon
    ssh -t axon 'sudo systemctl start charge05-fb-monitor.service'
    pio run -e s72-uart
    pio run -e s72-uart -t upload
    ./monitor/run

Installer preserves /etc/default/charge05-fb-monitor with UART_DEVICE=/dev/ttyS0; verify actual device and no getty/console competing, service status. Do not set UART3 or reboot an already configured UART0. Check PWM0 and manual button/12V with new firmware and RX disconnected before wiring C945 with power off. Then verify SET12V/HOLD/STOP, button cancellation, disconnect/lease expiry, auto12V, only then supervised unloaded auto14.5V with DMM. Stop on instability/LIMIT/fault. STOP means PWM0, not power disconnect. Rollback132f08b requires old PWM wiring PB3 and collector disconnected. 

Qt Set voltage / Run autotest / STOP / PWM0, default12V, user confirmation. OPI owns sequence; live client PING, explicit idle ARM and target ACK, no auto restart. Export ZIP of current session raw/HOLD/summary when idle; no-log can't run auto. Terminal read-only. 
Wire: A6, code, complement, explicit ARM27 at idle, 0 passive within lease, 1..26 targets12..14.5, STOP29. 160 fast loop lease renewed by bounded target repeats; local button cancels remote to passive, later button works normally. TX flags bit5 and bit1 mark explicit ARM capability, bit6 armed; legacy bit7 historical, no mixed protocol. Prior parallel branch uses different packet grammar and is not active. See ADR for safety/CI.

**Final reconciled build**: a01eaa44, [CI49133201916](https://github.com/naked-singularity/charge-05/actions/runs/49133201916) PASS; 3886/4096 B Flash (210 B free), 74/256 B static SRAM, calibration lock2440B/74B. +10B vs old manual3876, −160B vs old auto4046. C/32 Python including PTY/4 Qt/links/shell and exact v5 trace+models passed. Both histories retained, no force. Firmware and OPI/GUI must be upgraded together; prior parallel protocol incompatible. Actual UART RX, stack/cadence and hardware lease still pending. Do not run load/battery tests before the physical gate.

## UART recovery update

[First physical feedback](../measurements/2026-12-13-s72-uart-first-control.md). Same wiring and command grammar. RX serviced during ADC conversions, flag bit2 (only explicit ARM/nonlegacy) marks hardware error in telemetry interval; OPI adds remote_tx_count/remote_tx_errors/remote_last_code, not physical delivery confirmation. STOP now reports confirmation or timeout. Set voltage requires passive IDLE or active owned session, disabled reason shown; manual target requires STOP first. SET warning has per-session checkbox, reset by New session/restart; AUTO confirmation unchanged. Export ZIP works while manual remote control is active, runs in worker and snapshots file lengths; blocked only during recorded autotest or another export. ZIP saved next to session folder. Update all three components, no overlay changes. Physical retest pending.

## Axon startup UART recovery (2026-12-28)

On feature/analog-cc-cv-az324, UART3 at 250000 8N1 had RX=0 and unchanged IRQ despite correct pinmux, clock, service restart, Axon reboot and bench power cycle. With bench idle, stopping monitor, unbinding/binding only 1c28c00.serial from dw-apb-uart and restarting monitor restored RX (22578 bytes/2s); user confirmed telemetry. Root cause not established. Independent supplies, external 2.2k pull-up to Axon 3.3V confirmed by user.

Installed opt-in Axon-specific monitor/opi/charge05-uart-recovery and matching systemd service/timer: install executable to /usr/local/sbin, units to /etc/systemd/system, daemon-reload, enable --now timer. Checks every 30s after completion, first scheduled 15s after boot; requires active monitor, matching UART3 device/driver and zero cumulative RX twice 10s apart. Does not recover later stalls after any received byte, deliberately avoiding interruption of previously working sessions. No automatic remote re-arm. Disable with systemctl disable --now charge05-uart-recovery.timer. Bash syntax, systemd verify and healthy-path execution on Axon passed; automatic fault-path and cold boot not yet physically verified. Manual rebind physically verified.

Axon local maintenance: ext4 commit=5,data=ordered verified after reboot; Zsh history options applied after Oh My Zsh (SHARE_HISTORY off, INC_APPEND_HISTORY/HIST_SAVE_BY_COPY/HIST_FCNTL_LOCK on); persistent journal sync 15s, max 128M, retention 14 days; passive diagnostics timer 30s logs UART counters/pinmux and USB/Wi-Fi state. Wi-Fi failure not reproduced; no driver changes. Abrupt power-loss durability not verified.
