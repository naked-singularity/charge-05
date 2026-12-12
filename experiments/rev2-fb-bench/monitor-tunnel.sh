#!/usr/bin/env bash
set -euo pipefail
if (( $# != 1 )) || [[ $1 == -* ]]; then
    echo "Usage: $0 [user@]orange-pi" >&2; exit 2
fi
echo "Keep this terminal open. PlatformIO Monitor: socket://127.0.0.1:8765"
exec ssh -NT -o ExitOnForwardFailure=yes -o ServerAliveInterval=15 \
    -o ServerAliveCountMax=3 -L 127.0.0.1:8765:127.0.0.1:8765 "$1"
