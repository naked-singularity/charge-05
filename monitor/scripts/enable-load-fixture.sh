#!/usr/bin/env bash
# Run on axon as root, after STOP and with both strips physically disconnected.
set -euo pipefail
[[ $EUID == 0 ]] || { echo "Run with sudo" >&2; exit 1; }
[[ $# == 1 && $1 =~ ^/dev/gpiochip[0-9]+$ ]] || { echo "Usage: $0 /dev/gpiochipN" >&2; exit 2; }
chip=$1
[[ -c $chip ]] || { echo "Not a GPIO character device" >&2; exit 1; }
unit=charge05-fb-monitor.service
test -r /usr/local/lib/charge05-fb-monitor/load_fixture.py
# Inspect chip identity, without requesting or driving any line.
python3 - "$chip" <<'PYTHON'
import sys
import gpiod
chip = gpiod.Chip(sys.argv[1])
try:
    label = chip.get_info().label if hasattr(chip, 'get_info') else chip.label()
    if '1c20800' not in label:
        raise SystemExit("Expected H3 main GPIO controller 1c20800")
finally:
    chip.close()
PYTHON
devpath=$(udevadm info --query=path --name="$chip")
[[ $devpath =~ ^/devices/[a-zA-Z0-9_./:-]+$ && $devpath == *1c20800* ]] || {
    echo "Unexpected H3 GPIO device path: $devpath" >&2; exit 1;
}
systemctl stop "$unit"
getent group charge05-gpio >/dev/null || groupadd --system charge05-gpio
# Grant access only to the selected, verified GPIO controller, not all devices.
printf 'SUBSYSTEM=="gpio", DEVPATH=="%s", GROUP="charge05-gpio", MODE="0660"\n' "$devpath" > /etc/udev/rules.d/99-charge05-load-fixture.rules
udevadm control --reload-rules
udevadm trigger --action=change --subsystem-match=gpio --sysname-match="${chip##*/}"
udevadm settle
[[ $(stat -c %G "$chip") == charge05-gpio && $(stat -c %a "$chip") == 660 ]] || {
    echo "GPIO permissions not applied; service remains stopped" >&2; exit 1;
}
install -d -m 0755 /etc/systemd/system/"$unit".d
printf 'CHARGE05_FIXTURE_CHIP=%s\n' "$chip" > /etc/default/charge05-load-fixture
cat > /etc/systemd/system/"$unit".d/90-load-fixture.conf <<'EOF'
[Service]
SupplementaryGroups=charge05-gpio
EnvironmentFile=/etc/default/charge05-load-fixture
EOF
systemctl daemon-reload
if ! systemctl start "$unit" || ! systemctl is-active --quiet "$unit"; then
    journalctl -u "$unit" -n 30 --no-pager >&2 || true
    exit 1
fi
echo "GPIO fixture configured; verify journal and GUI GPIO OFF before connecting loads."
