#!/usr/bin/env bash
set -euo pipefail
[[ $# == 1 ]] || { echo 'Usage: upload.sh FIRMWARE.hex' >&2; exit 2; }
exec bash "$(dirname -- "$0")/remote.sh" write "$1"
