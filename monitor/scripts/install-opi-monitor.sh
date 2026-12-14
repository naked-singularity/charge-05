#!/usr/bin/env bash
set -euo pipefail
if [[ $EUID != 0 ]]; then echo "Run with sudo" >&2; exit 1; fi
if (( $# > 1 )) || [[ ${1:-} != "" && ${1:-} != --install-overlay ]]; then
    echo "Usage: sudo bash install-opi-monitor.sh [--install-overlay]" >&2; exit 2
fi
src=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
command -v python3 >/dev/null
command -v systemctl >/dev/null
getent group dialout >/dev/null
if [[ ${1:-} == --install-overlay ]]; then
    command -v armbian-add-overlay >/dev/null
    test -r /boot/armbianEnv.txt
    if grep -Eq '^overlays=([[:space:]]*|.*[[:space:]])uart3([[:space:]]|$)' /boot/armbianEnv.txt; then
        echo "Remove stock uart3 from overlays= (preserve other overlays), then retry." >&2
        exit 1
    fi
    armbian-add-overlay "$src/uart3-rx-pullup.dts"
    echo "Reboot and verify PA14 mux/pull-up BEFORE attaching PB2 or starting service."
fi
if systemctl is-active --quiet charge05-fb-monitor.service; then
    systemctl stop charge05-fb-monitor.service
fi
install -d -m 0755 /usr/local/lib/charge05-fb-monitor
install -m 0644 "$src/uart_bridge.py" "$src/uart_decode.py" "$src/uart_remote.py" "$src/charge_profile.py" "$src/load_fixture.py" /usr/local/lib/charge05-fb-monitor/
install -m 0644 "$src/charge05-fb-monitor.service" /etc/systemd/system/
systemctl daemon-reload
echo "Installed; not started. Check UART and competing readers, then:"
echo "  sudo systemctl enable --now charge05-fb-monitor.service"
