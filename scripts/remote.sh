#!/usr/bin/env bash
set -euo pipefail
host=${CHARGE_HOST:-glia}
[[ $host =~ ^([a-zA-Z0-9_.-]+@)?[a-zA-Z0-9][a-zA-Z0-9_.-]*$ ]] || { echo 'Use normal SSH host/alias (optionally user@host).' >&2; exit 2; }
remote_dir=''
local_tmp=''
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
cleanup() {
    local rc=$?; trap - EXIT
    if [[ -n $local_tmp ]]; then rm -f -- "$local_tmp" || true; fi
    if [[ -n $remote_dir ]]; then ssh "$host" "rm -rf -- '$remote_dir'" || { echo "Could not remove $remote_dir" >&2; (( rc != 0 )) || rc=1; }; fi
    exit "$rc"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
stage() {
    local candidate
    candidate=$(ssh "$host" 'umask 077; mktemp -d /tmp/charge05.XXXXXXXX')
    [[ $candidate =~ ^/tmp/charge05\.[a-zA-Z0-9]{8}$ ]] || { echo 'Invalid staging path from remote' >&2; exit 1; }
    remote_dir=$candidate
}
case ${1:-} in
  check) [[ $# == 1 ]] || exit 2; ssh "$host" /usr/local/bin/charge05-check;;
  probe) [[ $# == 1 ]] || exit 2; ssh -t "$host" 'sudo /usr/local/bin/charge05-uart probe';;
  write)
    [[ $# == 2 && -f $2 ]] || { echo 'Expected existing firmware HEX' >&2; exit 2; }
    python3 "$script_dir/opi/charge05-check-hex" "$2"
    stage; scp -- "$2" "$host:$remote_dir/firmware.hex"
    ssh -t "$host" "sudo /usr/local/bin/charge05-uart write '$remote_dir/firmware.hex'";;
  backup)
    [[ $# == 2 ]] || exit 2
    [[ ! -e $2 && ! -L $2 ]] || { echo 'Refusing to overwrite backup' >&2; exit 2; }
    mkdir -p -- "$(dirname -- "$2")"; stage
    ssh "$host" "umask 077; touch '$remote_dir/backup.hex'"
    ssh -t "$host" "sudo /usr/local/bin/charge05-uart backup '$remote_dir/backup.hex'"
    local_tmp=$(mktemp "$(dirname -- "$2")/.charge05-backup.XXXXXXXX")
    if scp -- "$host:$remote_dir/backup.hex" "$local_tmp" && python3 "$script_dir/opi/charge05-check-hex" "$local_tmp" && ln -T -- "$local_tmp" "$2"; then rm -f -- "$local_tmp"; else rm -f -- "$local_tmp"; exit 1; fi;;
  monitor) [[ $# == 1 ]] || exit 2; ssh -t "$host" /usr/local/bin/charge05-manual-monitor;;
  *) echo 'Usage: remote.sh check|probe|write HEX|backup NEW_HEX|monitor' >&2; exit 2;;
esac
