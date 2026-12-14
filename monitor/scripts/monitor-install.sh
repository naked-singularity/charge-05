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
scp "$opi/uart_bridge.py" "$opi/uart_decode.py" "$opi/uart_remote.py" "$opi/charge_profile.py" "$opi/load_fixture.py" "$opi/charge05-fb-monitor.service" \
    "$src/install-opi-monitor.sh" "$opi/uart3-rx-pullup.dts" "$host:$stage/"
ssh -t "$host" "sudo bash '$stage/install-opi-monitor.sh' ${2:-}"
