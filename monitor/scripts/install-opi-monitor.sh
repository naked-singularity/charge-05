#!/usr/bin/env bash
set -euo pipefail
if [[ $EUID != 0 ]]; then echo "Run with sudo" >&2; exit 1; fi
if (( $# > 1 )) || [[ ${1:-} != "" && ${1:-} != --install-overlay ]]; then
    echo "Usage: sudo bash install-opi-monitor.sh [--install-overlay]" >&2; exit 2
fi
if [[ -f /etc/systemd/system/charge05-fb-monitor.service.d/95-pwm-deploy.conf ]]; then
    echo 'Use delegated monitor-install.sh after PWM setup; root installer does not update active code' >&2; exit 1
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
install -m 0644 "$src/uart_bridge.py" "$src/cv_closed_loop.py" "$src/uart_decode.py" "$src/uart_remote.py" "$src/charge_profile.py" "$src/load_fixture.py" "$src/battery_surrogate.py" "$src/pwm_current_feedback.py" "$src/battery_receipt_feedback.py" /usr/local/lib/charge05-fb-monitor/
install -m 0644 "$src/charge05-fb-monitor.service" /etc/systemd/system/
systemctl daemon-reload
if [[ ${1:-} == --install-overlay ]]; then
    echo "Installed; not started. Reboot and verify UART before starting the service."
    echo "  sudo systemctl enable --now charge05-fb-monitor.service"
    exit 0
fi
if ! systemctl enable --now charge05-fb-monitor.service || ! systemctl is-active --quiet charge05-fb-monitor.service; then
    echo "Installed, but service startup failed. Check UART, competing readers and GPIO permissions." >&2
    systemctl status --no-pager charge05-fb-monitor.service >&2 || true
    exit 1
fi
echo "Installed; service enabled and running."
