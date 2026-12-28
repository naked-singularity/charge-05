#!/usr/bin/env python3
"""Verify existing CCCV-A2 DUT tap nets using KiCad XML netlist, no hardware access."""
import sys
import xml.etree.ElementTree as ET

# Each tap is a physical node in the existing DUT, not a newly invented net.
TAPS = {
    'VS_PA7': {('U3', '5'), ('R15', '1')},
    'ACS_RAW': {('U4', '5'), ('R11', '1')},
    'V_CMD': {('R12', '1'), ('D2', '1')},
    'ADJ_SENSE': {('J6', '3')},
    'GATE': {('J3', '1')},
    'VDD_5V': {('U3', '1'), ('U2', '3')},
    'V_SET': {('U3', '12'), ('R24', '1')},
    'CV_NEG': {('U3', '13'), ('U1', '2')},
    # CC_SET is NOT a named DUT net; this is the actual CC error amp input.
    'Net-(U1B--)': {('U1', '6'), ('R31', '2'), ('R30', '2')},
}


def audit(path):
    root = ET.parse(path).getroot()
    nets = {n.get('name', '').lstrip('/'): {(p.get('ref'), p.get('pin'))
            for p in n.findall('node')} for n in root.findall('./nets/net')}
    for name, required in TAPS.items():
        missing = required - nets.get(name, set())
        if missing:
            raise AssertionError(f'{name}: missing {sorted(missing)}')
    if 'CC_SET' in nets:
        raise AssertionError('CC_SET unexpectedly exists: update physical tap mapping')
    print('PASS: 9 actual CCCV-A2 tap nets and physical pins; CC_SET alias flagged')


if __name__ == '__main__':
    audit(sys.argv[1])
