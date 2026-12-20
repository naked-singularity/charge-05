"""Verify the isolated ADJ fixture netlist and illustrative ngspice deck."""
import argparse
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET


FIXTURE = Path(__file__).resolve().parents[2] / 'docs/rev.2/analog-cc-cv'
EXPECTED_NETS = {
    'VDD': 'J1.1 U1.4 C2.1 C3.1',
    'RET': 'J1.2 J2.2 J3.2 J5.3 U1.3 U1.5 U1.10 U1.11 R2.2 R7.2 C2.2 C3.2',
    'REF_2495': 'J2.1 R1.1',
    'COMMAND': 'J3.1 R5.1',
    'ADJ_EQ': 'R1.2 R2.1 R3.1 R4.1',
    'DRAIN': 'R3.2 J5.2',
    'PLUS_D': 'R4.2 U1.12',
    'MINUS_D': 'R5.2 C1.2 U1.13',
    'OUT_D': 'U1.14 C1.1 J4.1',
    'DRIVE': 'J4.2 R6.1',
    'GATE': 'R6.2 R7.1 J5.1',
    'A_FOLLOW': 'U1.1 U1.2',
    'B_FOLLOW': 'U1.6 U1.7',
    'C_FOLLOW': 'U1.8 U1.9',
}


def check_nets(netlist_path):
    # Only parse KiCad output generated here from the checked-in schematic.
    nets = ET.parse(netlist_path).getroot().findall('./nets/net')
    assert len(nets) == len(EXPECTED_NETS), len(nets)
    actual = {net.attrib['name'].removeprefix('/'): {
        f'{node.attrib["ref"]}.{node.attrib["pin"]}' for node in net.findall('node')
        if not node.attrib['ref'].startswith('#')
    } for net in nets}
    expected = {name: set(pins.split()) for name, pins in EXPECTED_NETS.items()}
    assert actual == expected, {key: (expected.get(key), actual.get(key)) for key in expected.keys() | actual.keys()
                                if actual.get(key) != expected.get(key)}
    print(f'KiCad: checked all {len(expected)} nets including all DIP pins')


def simulate_cases(tmp):
    deck = (FIXTURE / 'adj-emulator.cir').read_text()
    cases = {
        'nominal': ('1', '1.65', '100p', '100p', '3.1', '10n'),
        'faster': ('3', '1.35', '50p', '50p', '3.2', '10n'),
        'slower': ('0.7', '1.9', '300p', '300p', '3.1', '10n'),
        'insufficient_gate_swing': ('0.5', '2.25', '300p', '300p', '2.6', '10n'),
    }
    for name, params in cases.items():
        path = tmp / f'{name}.cir'
        line = '.param ' + ' '.join(f'{k}={v}' for k, v in zip('gmScale vth cgate cnode high comp'.split(), params))
        path.write_text(re.sub(r'^\.param .*$', line, deck, count=1, flags=re.M))
        result = subprocess.run(['ngspice', '-b', str(path)], capture_output=True, text=True, check=True)
        log = result.stdout + result.stderr
        assert not re.search(r'\b(?:warning|error|failed)\b', log, re.I), log
        measured = {k: float(v) for k, v in re.findall(r'^(\w+)\s+=\s+([+-]?\d\.\d+e[+-]\d+)\s*$', log, re.M)}
        for key in ('passive', 'disabled'):
            assert abs(measured[key] - 1.27328) < 0.002, (name, measured)
        if name == 'insufficient_gate_swing':
            assert measured['v145'] > 0.25, measured
        else:
            for key, target in [('v10', 1.055), ('v12', .671), ('v142', .249), ('v145', .191), ('recovery', .364)]:
                assert abs(measured[key] - target) < .003, (name, key, measured)
            assert measured['floor'] > .076, (name, measured)
        print(f'ngspice {name}: ' + ', '.join(f'{k}={measured[k]:.5f} V' for k in
              ('v10', 'v12', 'v142', 'v145', 'floor', 'recovery', 'disabled', 'gate145')))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--spice-only', action='store_true')
    args = parser.parse_args()
    with TemporaryDirectory(prefix='charge05-adj-') as directory:
        tmp = Path(directory)
        if not args.spice_only:
            schematic = FIXTURE / 'isolated-adj.kicad_sch'
            netlist = tmp / 'isolated-adj.xml'
            subprocess.run(['kicad-cli', 'sch', 'erc', '--exit-code-violations', '-o', str(tmp / 'erc.txt'), str(schematic)], check=True)
            subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', str(netlist), str(schematic)], check=True)
            check_nets(netlist)
        simulate_cases(tmp)


if __name__ == '__main__':
    main()
