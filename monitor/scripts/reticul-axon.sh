#!/usr/bin/env bash
# Reticul read-only Axon acquisition. No pinmux, flashing or service restarts unless explicitly requested.
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
usage() { echo 'Usage: ./monitor/scripts/reticul-axon.sh check|install|start|stop|status|tunnel [axon]' >&2; exit 2; }
mode=${1:-}; host=${2:-axon}; [[ $host != -* ]] || usage
case "$mode" in
  check)
    ssh "$host" 'set -eu; echo "UART2:"; ls -l /dev/ttyS2; echo "I2C0:"; ls -l /dev/i2c-0; echo "Pinmux:"; grep -E "uart2|i2c0" /boot/armbianEnv.txt || :; echo "UART3 (do not touch):"; ls -l /dev/ttyS3'
    ;;
  install)
    # Copy only the independent, read-only Python implementation to a separate directory.
    ssh "$host" 'mkdir -p "$HOME/charge05-reticul/monitor/opi"'
    for f in independent_diag_device.py independent_diag_wire.py independent_diag_server.py independent_ads1015.py; do
      [[ -f "$root/monitor/opi/$f" ]] || { echo "Missing $f" >&2; exit 1; }
      scp -q "$root/monitor/opi/$f" "$host:charge05-reticul/monitor/opi/$f"
    done
    ssh "$host" 'test -f "$HOME/charge05-reticul/monitor/opi/independent_diag_server.py" && python3 -m py_compile "$HOME"/charge05-reticul/monitor/opi/*.py'
    echo 'Installed read-only reticul code. No service started, no pinmux changed.'
    ;;
  start)
    # Foreground by design: CTRL-C stops it; no persistent changes to live UART3 bridge.
    ssh -t "$host" 'cd "$HOME/charge05-reticul" && python3 -m monitor.opi.independent_diag_server --ads1015'
    ;;
  stop)
    echo 'Reticul runs in foreground; stop the terminal running start (Ctrl-C).' >&2
    ;;
  status)
    ssh "$host" 'pgrep -af "python3 -m monitor.opi.independent_diag_server" || :'
    ;;
  tunnel)
    exec ssh -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=15 -L 127.0.0.1:8766:127.0.0.1:8766 "$host"
    ;;
  *) usage ;;
esac
