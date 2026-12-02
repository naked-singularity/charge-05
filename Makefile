.PHONY: build test check probe upload backup monitor
PIO ?= pio
CXX ?= g++
PYTHON ?= python3
BACKUP ?= backups/charge05-$(shell date -u +%Y%m%dT%H%M%SZ).hex
build:
	$(PIO) run -e pro8MHzatmega328
test:
	@set -eu; tmp=$$(mktemp -d); trap 'rm -rf "$$tmp"' EXIT; $(CXX) -std=c++11 -Wall -Wextra -Werror -Itests/firmware tests/firmware/test.cpp -o "$$tmp/test"; "$$tmp/test"
	$(PYTHON) -m unittest discover -s tests/monitor -v
	$(PYTHON) -m unittest discover -s tests/scripts -v
check:
	bash scripts/remote.sh check
probe:
	bash scripts/remote.sh probe
upload:
	$(PIO) run -e pro8MHzatmega328 -t upload
backup:
	bash scripts/remote.sh backup "$(BACKUP)"
monitor:
	bash scripts/remote.sh monitor
