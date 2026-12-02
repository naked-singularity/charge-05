#!/usr/bin/env bash
set -euo pipefail
[[ $EUID != 0 ]] || { echo 'Run as normal SSH user, not sudo/root.' >&2; exit 2; }
user=$(id -un)
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
sudo apt-get update
sudo apt-get install -y avrdude gpiod python3-libgpiod python3-serial picocom util-linux psmisc
sudo install -d -m 0755 /etc/charge05 /opt/charge05
sudo install -m 0644 "$root/scripts/opi/charge05.conf.sh" /etc/charge05/charge05.conf.sh
if ! sudo test -e /etc/charge05/charge05.env; then sudo install -m 0644 "$root/config/charge05.env.example" /etc/charge05/charge05.env; fi
for name in charge05-avrdude charge05-check-hex charge05-uart charge05-monitor-run charge05-manual-monitor charge05-check; do sudo install -m 0755 "$root/scripts/opi/$name" "/usr/local/bin/$name"; done
sudo install -m 0644 "$root/monitor/monitor.py" /opt/charge05/monitor.py
sudo install -m 0644 "$root/monitor/systemd/charge05-monitor@.service" /etc/systemd/system/
sudo install -m 0644 "$root/monitor/systemd/charge05-tmpfiles.conf" /etc/tmpfiles.d/charge05.conf
sudo systemd-tmpfiles --create /etc/tmpfiles.d/charge05.conf
sudo usermod -aG dialout "$user"
sudo systemctl daemon-reload
echo 'Installed. Verify overlay, levels, and GPIO; reconnect SSH for group membership. No service started or reset performed.'
