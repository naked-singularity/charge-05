#!/usr/bin/env bash
# Explicit one-time root migration; physically disconnect loads and old UART.
set -euo pipefail
[[ $EUID == 0 && $# == 1 && ( $1 == prepare || $1 == activate ) ]] || {
    echo "sudo bash setup-axon-pwm.sh prepare|activate" >&2; exit 2;
}
src=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
opi="$src/../opi"
unit=charge05-fb-monitor.service
if [[ $1 == prepare ]]; then
    command -v armbian-add-overlay >/dev/null
    [[ -r /boot/armbianEnv.txt ]] || exit 1
    systemctl disable --now "$unit"
    cp -an /boot/armbianEnv.txt /boot/armbianEnv.txt.charge05-before-pwm
    # Preserve existing settings; refuse known UART3 pin conflict.
    python3 - <<'PYTHON'
from pathlib import Path
p=Path('/boot/armbianEnv.txt')
lines=p.read_text().splitlines()
entries=[i for i,line in enumerate(lines) if line.startswith('overlays=')]
if len(entries)>1: raise SystemExit('duplicate overlays=; edit manually')
i=entries[0] if entries else len(lines)
tokens=lines[i].split('=',1)[1].split() if entries else []
if 'spi1' in tokens or 'spi-spidev' in tokens and any(line.strip()=='param_spidev_spi_bus=1' for line in lines):
    raise SystemExit('UART3 conflicts with SPI1; resolve manually')
tokens=[t for t in tokens if t!='uart3']
if 'pwm' not in tokens: tokens.append('pwm')
if entries: lines[i]='overlays='+' '.join(tokens)
else: lines.append('overlays='+' '.join(tokens))
p.write_text('\n'.join(lines)+'\n')
PYTHON
    armbian-add-overlay "$opi/uart3-rx-pullup.dts"
    echo "Reboot manually with loads and old UART disconnected; then verify UART3 and PWM mux."
    exit 0
fi
# No service starts until operator has verified pinmux and wiring.
[[ -n ${SUDO_USER:-} && $SUDO_USER != root ]] || { echo "Run via sudo from SSH deployment user" >&2; exit 1; }
[[ -c /dev/ttyS3 && $(readlink -f /sys/class/tty/ttyS3/device) == *1c28c00* ]] || {
    echo "UART3 device not verified" >&2; exit 1;
}
[[ -c /dev/gpiochip0 && $(stat -c %G /dev/gpiochip0) == charge05-gpio ]] || {
    echo "Existing GPIO fixture setup required first (gpiochip0, charge05-gpio)" >&2; exit 1;
}
systemctl stop "$unit"
getent group charge05-deploy >/dev/null || groupadd --system charge05-deploy
usermod -aG charge05-deploy "$SUDO_USER"
install -d -m 2770 -o root -g charge05-deploy /var/lib/charge05-monitor-code
# Root never executes code in this group-writable directory. Copy by atomic replacement.
for name in uart_bridge.py uart_decode.py uart_remote.py charge_profile.py load_fixture.py battery_surrogate.py pwm_current_feedback.py battery_receipt_feedback.py; do
    tmp=$(mktemp /var/lib/charge05-monitor-code/.install.XXXXXXXX)
    install -m 0640 -o root -g charge05-deploy "$opi/$name" "$tmp"
    mv -Tf "$tmp" "/var/lib/charge05-monitor-code/$name"
done
install -m 0755 -o root -g root "$src/charge05-pwm0" /usr/local/sbin/charge05-pwm0
install -m 0644 -o root -g root "$opi/charge05-fb-monitor.service" /etc/systemd/system/
install -d -m 0755 /etc/systemd/system/"$unit".d
cat > /etc/systemd/system/"$unit".d/95-pwm-deploy.conf <<'EOF'
[Service]
SupplementaryGroups=charge05-gpio charge05-deploy
EnvironmentFile=/etc/default/charge05-pwm
ExecStart=
ExecStart=/usr/bin/python3 -u /var/lib/charge05-monitor-code/uart_bridge.py --device ${UART_DEVICE}
ExecStartPre=+/usr/local/sbin/charge05-pwm0 prepare
ExecStopPost=+/usr/local/sbin/charge05-pwm0 stop
EOF
cat > /etc/default/charge05-pwm <<'EOF'
UART_DEVICE=/dev/ttyS3
CHARGE05_FIXTURE_CHIP=/dev/gpiochip0
CHARGE05_FIXTURE_PWM=1
EOF
# Only fixed service stop/start/restart are passwordless; no root shell, no
# permission to run a user-writable installer or edit the service.
tmp=$(mktemp /etc/sudoers.d/.charge05.XXXXXXXX)
trap 'rm -f "$tmp"' EXIT
printf '%%charge05-deploy ALL=(root) NOPASSWD: /usr/bin/systemctl stop charge05-fb-monitor.service, /usr/bin/systemctl start charge05-fb-monitor.service, /usr/bin/systemctl restart charge05-fb-monitor.service\n' > "$tmp"
chmod 0440 "$tmp"
visudo -cf "$tmp"
mv -Tf "$tmp" /etc/sudoers.d/charge05-deploy
systemctl daemon-reload
systemctl enable --now "$unit"
echo "Configured UART3 + hardware PWM0; reconnect SSH to refresh groups. Verify GPIO OFF and waveform before connecting loads."
