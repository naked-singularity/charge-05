PIO ?= pio
PYTHON ?= python3
.PHONY: build schematic-png
build:
	$(PIO) run -e pro8MHzatmega328
schematic-png:
	mkdir -p build
	$(PYTHON) -m cairosvg hardware/schematic/Charge-05_Rev1.svg -s 2 -o build/Charge-05_Rev1.png
