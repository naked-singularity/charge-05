# Trusted configuration, installed under root-owned /etc/charge05.
if [[ -f /etc/charge05/charge05.env ]]; then
    source /etc/charge05/charge05.env
fi
export CHARGE_PORT=${CHARGE_PORT:-/dev/ttyS3}
export CHARGE_GPIOCHIP=${CHARGE_GPIOCHIP:-/dev/gpiochip0}
export CHARGE_RESET_LINE=${CHARGE_RESET_LINE:-6}
export CHARGE_BOOT_BAUD=${CHARGE_BOOT_BAUD:-57600}
export CHARGE_MONITOR_BAUD=${CHARGE_MONITOR_BAUD:-9600}
export CHARGE_AVRDUDE_EXTENDED=${CHARGE_AVRDUDE_EXTENDED:-}
# Empty until the direction of ACS712 has been physically verified.
export CHARGE_SIGN=${CHARGE_SIGN:-}
case "$CHARGE_SIGN" in ''|-1|1) ;; *) echo 'CHARGE_SIGN must be empty, -1 or 1' >&2; return 2;; esac
