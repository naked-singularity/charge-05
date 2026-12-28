# Independent diagnostics — resource audit (2026-12-28)

Status: read-only host checks completed; electrical design and firmware **not yet validated**. Target branch feature/analog-cc-cv-az324 at 8c1967b; origin/main 396b543. No Axon settings changed.

## Axon observations

SSH to axon succeeded. /proc/device-tree/model: Xunlong Orange Pi One. /boot/armbianEnv.txt: overlays=pwm i2c0; user_overlays=uart3-rx-pullup. Kernel pinmux: UART1 PG6/PG7, UART2 PA0/PA1, UART3 PA13/PA14, I2C0 PA11/PA12, PWM0 PA5. /dev/ttyS3 owned by python3 PID 1690; fuser found no owner on ttyS1/ttyS2. stty reads of ttyS1/ttyS2 worked at 9600 defaults; this **does not establish** reliable 1 or 2 Mbaud operation. /dev/spidev* not found in initial shell probe; zsh glob expansion prevented complete enumeration of /dev and /dev/i2c*. Repeat using find or quoted patterns. UART1/2 mux ownership is not proof of physical 26-pin header access; consult official Orange Pi One pinout/schematic before wiring. No live device opened for acquisition or changed.

## Architecture and quantitative constraints

Keep UART3 and PWM0 untouched. Prefer separate unidirectional UART for diagnostic MCU, initially 1 Mbaud 8N1: 100000 wire bytes/s maximum; 2 Mbaud: 200000 bytes/s. A 16-byte fixed header + 2 bytes/sample stream at 26 ksamples/s uses at least 52 kB/s plus packet overhead; feasible in line bandwidth at 1 Mbaud with moderate batching, **not** proof of AVR CPU/ADC throughput. At 20 MHz and 26 ksps, average budget is 769 CPU cycles per sample, shared across ADC mux, UART ISR, timestamp and framing. Six channels are multiplexed, not simultaneous; per-channel sampling and skew must be specified. ATtiny404 256 B SRAM excludes large buffering; streaming packet assembly must use small bounded buffers. Preserve PA0/UPDI.

ADS1015 maximum 3300 conversions/s aggregate, not per channel. Four channels yield ideal <=825 SPS each before mux configuration and Linux scheduling. At 3.3 V supply, analog input must remain within GND..VDD even with PGA full-scale configured above supply. I2C0 is enabled but the actual /dev/i2c-* node and pull-ups must be checked; no assumptions about attached module supply or onboard resistors. Use 3.3 V ADS1015 where analog ranges permit to avoid I2C level translation. Keep its sample timestamps and uncertainties separate from MCU acquisition timestamps.

5 V MCU TX must **not** directly drive 3.3 V Axon RX. Prefer qualified fast CMOS buffer or divider with verified edge timing and voltage margins. Independently powered 5 V is not galvanic isolation: common measurement reference and controlled power-off/backfeed behavior remain necessary. For VOUT, a nominal 30k/10k divider yields 0..20 V into 0..5 V ADC; 1% individual resistors imply approximately +/-1.5% worst-case gain error near nominal (before ADC/reference error). Do not connect until source protection, RC, overvoltage behavior, impedance and calibration are reviewed. This divider is an **example**, not a chosen BOM.

## Decisions pending evidence

1. Confirm physical Orange Pi header mapping and usable UART port, driver termios rates and clock error without disrupting UART3; repeat i2c device enumeration without zsh glob failure.
2. Find and inspect the actual component inventory and available regulators, buffers, references, resistors and connectors; no BOM may be claimed from memory.
3. Check official Microchip ATtiny404 ADC acquisition/clock limits and USART BAUD formula, TI ADS1015 conversion/mux timing and Orange Pi One schematics. Do not treat targets as verified hardware capabilities.
4. Implement isolated diagnostic firmware/build and host parser first; preserve the root s72-uart firmware. Only after simulated validation add Qt integration, separate schematic, and hardware qualification.
5. Main MCU I2C migration has no demonstrated benefit yet; preserve existing UART3 and control reliability.

## Safety and verification

No load-release experiments, uploads, service restarts, overlay edits, fuse changes or wiring operations performed. Previously observed 14.955/14.895 V sampled peaks and VDD collapse still block loaded tests. Software-only measurements are not physical qualification.

## Operator clarification — Axon contacts (2026-12-28)

Operator confirms that **only PA13, PA14 and the PWM contact are occupied** on Axon; all other physically accessible contacts are available for this diagnostic project. Treat this as confirmed wiring availability, superseding earlier uncertainty about whether other contacts are already occupied. This does **not** by itself verify header-to-SoC pin mapping, peripheral mux, electrical limits, baud stability, or actual I2C device nodes. Reserve PA13/PA14 (UART3) and PWM0 (PA5); use another available contact pair for diagnostic UART and PA11/PA12 for ADS1015 only after checking their actual header mapping. No physical rewiring or overlay changes performed.
