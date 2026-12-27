#!/usr/bin/env bash
set -euo pipefail
if (( $# < 1 || $# > 2 )) || [[ ${2:-} != "" && ${2:-} != --install-overlay ]]; then
    echo "Usage: $0 [user@]orange-pi [--install-overlay]" >&2; exit 2
fi
host=$1
[[ $host != -* ]] || exit 2
src=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
stage=$(ssh "$host" 'umask 077; mktemp -d /tmp/charge05-fb-monitor.XXXXXXXX')
[[ $stage =~ ^/tmp/charge05-fb-monitor\.[a-zA-Z0-9]+$ ]] || { echo "Invalid staging path" >&2; exit 1; }
cleanup() { ssh "$host" "rm -rf -- '$stage'" || true; }
trap cleanup EXIT
opi="$src/../opi"
scp "$opi/uart_bridge.py" "$opi/cv_closed_loop.py" "$opi/uart_decode.py" "$opi/uart_remote.py" "$opi/charge_profile.py" "$opi/load_fixture.py" "$opi/battery_surrogate.py" "$opi/pwm_current_feedback.py" "$opi/battery_receipt_feedback.py" "$opi/charge05-fb-monitor.service" \
    "$src/install-opi-monitor.sh" "$opi/uart3-rx-pullup.dts" "$host:$stage/"
if ssh "$host" 'test -f /etc/systemd/system/charge05-fb-monitor.service.d/95-pwm-deploy.conf'; then
    [[ $# == 1 ]] || { echo "Overlay changes require explicit admin setup" >&2; exit 2; }
    ssh "$host" "set -eu; d=/var/lib/charge05-monitor-code; test -w \"\$d\" || { echo 'Reconnect SSH after group setup' >&2; exit 1; }; sudo -n /usr/bin/systemctl stop charge05-fb-monitor.service; for n in uart_bridge.py cv_closed_loop.py uart_decode.py uart_remote.py charge_profile.py load_fixture.py battery_surrogate.py pwm_current_feedback.py battery_receipt_feedback.py; do tmp=\$(mktemp \"\$d/.update.XXXXXXXX\"); install -m 0640 -g charge05-deploy '$stage/'\"\$n\" \"\$tmp\"; mv -Tf \"\$tmp\" \"\$d/\$n\"; done; sudo -n /usr/bin/systemctl start charge05-fb-monitor.service; systemctl is-active --quiet charge05-fb-monitor.service"
    echo "Updated delegated monitor without sudo password."
else
    ssh -t "$host" "sudo bash '$stage/install-opi-monitor.sh' ${2:-}"
fi
