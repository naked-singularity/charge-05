#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd "$root"
mode=${1:-check}
pio=${PIO:-/home/andre/.platformio/penv/bin/pio}
case "$mode" in
  check)
    tmp=$(mktemp -d); trap 'rm -rf -- "$tmp"' EXIT
    kicad-cli sch erc --exit-code-violations -o "$tmp/reticul-erc.txt" docs/rev.2/analog-cc-cv/reticul-A1.kicad_sch
    kicad-cli sch export netlist --format kicadxml -o "$tmp/reticul.xml" docs/rev.2/analog-cc-cv/reticul-A1.kicad_sch
    python3 tools/verify_independent_diagnostic_netlist.py "$tmp/reticul.xml"
    python3 tools/verify_reticul_layout.py docs/rev.2/analog-cc-cv/reticul-A1.kicad_sch
    kicad-cli sch erc -o "$tmp/cv-erc.txt" docs/rev.2/analog-cc-cv/CV-A2.kicad_sch
    "$pio" run -e cv-retained-adc
    "$pio" run -c platformio.independent-diag.ini -e independent-diag
    PYTHONPATH=. QT_QPA_PLATFORM=offscreen monitor/.venv/bin/python -m unittest monitor.tests.test_cv_retained_adc_wire monitor.opi.test_independent_diag_v3 monitor.opi.test_independent_diag_server
    echo 'OFFLINE CHECK PASSED; no flashing, no Axon deployment.'
    ;;
  upload-cv|upload-reticul)
    # Explicit physical gate; no automatic upload from the default check command.
    [[ $# == 4 && ${2:-} == --port && -n ${3:-} && ${4:-} == --confirm-hardware-ready ]] || {
      echo 'Required: upload-cv|upload-reticul --port /dev/ttyUSBx --confirm-hardware-ready' >&2
      echo 'Confirm 5V UPDI voltage, correct ATtiny404, wiring, power and STOP first.' >&2
      exit 3
    }
    port=$3
    [[ $port == /dev/ttyUSB* || $port == /dev/serial/by-id/* ]] || { echo 'Unsupported programmer port' >&2; exit 3; }
    [[ -e $port ]] || { echo "Programmer not found: $port" >&2; exit 3; }
    if [[ $mode == upload-cv ]]; then
      "$pio" run -e cv-retained-adc -t upload --upload-port "$port"
    else
      "$pio" run -c platformio.independent-diag.ini -e independent-diag -t upload --upload-port "$port"
    fi
    ;;
  *) echo 'Usage: ./tools/reticul-pilot.sh check|upload-cv|upload-reticul' >&2; exit 2 ;;
esac
