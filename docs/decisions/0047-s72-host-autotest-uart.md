# ADR-0047 — S72: host autotest and hardware UART RX

13.12.2026. User approved PB1 PWM / PB3 RX through C945 + 10k, internal pullup/inversion, firmware and Qt commands. Keep PB2 OD TX, ADC/button/LED/UPDI/ACS/NTC and v5 shared evidence. Move sequence to axon bridge, remove separate s72-autotest and MCU sequence. Prior baseline132f08b. Production unchanged.

Bounded RX commands, MCU lease, one host owner, no raw serial pass-through, local button priority, no restore/fault clear, read-only legacy compatibility. Same 12–14.5V/14.8V trip/8V low. STOP is PWM0, not physical disconnect. No unattended/battery/inverter. [Wiring, install, protocol and physical gate](../rev.2/uart-remote-control.md).

GPIO button emulation would cost no MCU Flash but limited commands; user chose hardware UART. f8f6d9b CI49132200354 PASS4088/4096B Flash, 75B SRAM (8B free), old main3876/auto4046. No net Flash saving; no incremental scenarios in AVR. Initial4162/4100B failed; decorative short-button acknowledgment blink removed, mode/fault LED unchanged. No regulator/threshold changes. Physical RX/timing/lease unverified. CC/CV resource strategy separate.
