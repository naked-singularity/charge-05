#!/usr/bin/env python3
"""Export a reproducible KiCad XML-netlist BOM for the independent module.

A connector symbol represents a physical header; the external ADS1015 board
is an additional off-board item, not an on-board IC in this schematic.
"""
import argparse
import csv
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path


def export(xml_path, csv_path):
    root = ET.parse(xml_path).getroot()
    groups = defaultdict(list)
    for c in root.findall('./components/comp'):
        ref = c.get('ref')
        value = c.findtext('value', '')
        footprint = c.findtext('footprint', '')
        if not ref or not value or not footprint:
            raise ValueError(f'incomplete component: {ref}')
        groups[(value, footprint)].append(ref)
    with Path(csv_path).open('w', encoding='utf-8', newline='') as file:
        writer = csv.writer(file, lineterminator='\n')
        writer.writerow(('references', 'quantity', 'value', 'KiCad_footprint', 'assembly_note'))
        for (value, footprint), refs in sorted(groups.items()):
            refs.sort(key=lambda ref: (ref[0], int(ref[1:])))
            note = ('Connector to external ADS1015 breakout; breakout is a separate existing module'
                    if 'ADS1015' in value else 'Use as header/wire terminal; not a chip'
                    if refs[0].startswith('J') else 'Verify value, voltage and package before assembly')
            writer.writerow((','.join(refs), len(refs), value, footprint, note))
    return sum(len(refs) for refs in groups.values())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('xml')
    parser.add_argument('csv')
    args = parser.parse_args()
    print(f'{export(args.xml, args.csv)} KiCad component symbols exported')
