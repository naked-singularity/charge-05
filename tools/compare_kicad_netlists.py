#!/usr/bin/env python3
"""Strict layout-only KiCad XML netlist equivalence (pins and BOM identity)."""
import sys
import xml.etree.ElementTree as ET


def electrical_contract(path):
    root = ET.parse(path).getroot()
    components = {c.get('ref'): (c.findtext('value'), c.findtext('footprint'))
                  for c in root.findall('./components/comp')}
    nets = {n.get('name', '').lstrip('/'): frozenset((p.get('ref'), p.get('pin'))
            for p in n.findall('node')) for n in root.findall('./nets/net')}
    return components, nets


def main(before, after):
    a, b = electrical_contract(before), electrical_contract(after)
    if a != b:
        for title, old, new in zip(('components', 'nets'), a, b):
            for key in sorted(old.keys() | new.keys()):
                if old.get(key) != new.get(key):
                    print(f'{title}: {key}: {old.get(key)} -> {new.get(key)}')
        raise SystemExit(1)
    print(f'PASS: layout-only, {len(a[0])} components and {len(a[1])} nets unchanged')


if __name__ == '__main__':
    main(*sys.argv[1:3])
