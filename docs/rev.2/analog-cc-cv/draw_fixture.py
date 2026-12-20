"""Generate the editable KiCad schematic for the isolated ADJ emulator.

Run with Python 3 and KiCad 10 symbol libraries installed. No hardware I/O.
"""
import argparse
import json
from pathlib import Path
import re
from uuid import NAMESPACE_URL, uuid5


ROOT = 'charge05:az324:isolated-adj'
FX = '(effects (font (size 1.27 1.27)))'


def uid(key):
    return str(uuid5(NAMESPACE_URL, ROOT + ':' + key))


def q(value):
    return json.dumps(value, ensure_ascii=False)


def library_symbol(path, part, prefix=None):
    text = path.read_text()
    start = text.index(f'\n\t(symbol "{part}"') + 2
    end = text.index('\n\t)', start) + 3
    return text[start:end].replace(f'"{part}"', q(prefix or f'{path.stem}:{part}'), 1)


def az324_symbol(symbol_dir, prefix):
    # Exact BCD numbering; the LM2902 graphic is only the basis of the symbol.
    src = library_symbol(symbol_dir / 'Amplifier_Operational.kicad_sym', 'LM2902', prefix)
    src = src.replace('LM2902_', 'AZ324P-E1_').replace('"LM2902"', '"AZ324P-E1"')
    src = re.sub(r'\(property "Datasheet" "[^"]*"', '(property "Datasheet" "https://dtsheet.com/doc/730149/bcdsemi-az324_06"', src)
    return re.sub(r'\(property "Description" "[^"]*"', '(property "Description" "BCD AZ324P-E1 quad op amp, DIP-14"', src)


def generate(symbol_dir):
    symbols = {}
    for lib, part in [('Device', 'R'), ('Device', 'C'), ('Connector_Generic', 'Conn_01x02'),
                      ('Connector_Generic', 'Conn_01x03'), ('power', 'PWR_FLAG')]:
        symbols[f'{lib}:{part}'] = library_symbol(symbol_dir / (lib + '.kicad_sym'), part)
    symbols['Charge05:AZ324P-E1'] = az324_symbol(symbol_dir, 'Charge05:AZ324P-E1')
    items = []

    def place(part, ref, value, x, y, unit=1):
        key = ref + ':' + str(unit)
        label = FX if part == 'power:PWR_FLAG' else '(effects (font (size 1.27 1.27)) (justify left))'
        items.append(f'''(symbol (lib_id {q(part)}) (at {x} {y} 0) (unit {unit})
          (in_bom yes) (on_board yes) (dnp no) (uuid {uid(key)})
          (property "Reference" {q(ref)} (at {x+3.81} {y-1.27} 0) {label})
          (property "Value" {q(value)} (at {x+3.81} {y+1.27} 0) {label})
          (instances (project "isolated-adj" (path "/{uid('sheet')}" (reference {q(ref)}) (unit {unit})))))''')

    def net(x, y, name, direction):
        ex = round(x + direction * 6.35, 4)
        key = f'{x},{y},{name}'
        items.append(f'(wire (pts (xy {x} {y}) (xy {ex} {y})) (stroke (width 0) (type default)) (uuid {uid("w"+key)}))')
        orient = 0 if direction == -1 else 180
        justify = 'left' if direction == -1 else 'right'
        items.append(f'(label {q(name)} (at {ex} {y} {orient}) (effects (font (size 1.016 1.016)) (justify {justify} bottom)) (uuid {uid("l"+key)}))')

    def two(kind, ref, value, x, y, top, bottom):
        place('Device:' + kind, ref, value, x, y)
        net(x, y-3.81, top, -1)
        net(x, y+3.81, bottom, -1)

    def header(ref, desc, x, y, pins):
        place('Connector_Generic:Conn_01x0' + str(len(pins)), ref, desc, x, y)
        start_y = y if len(pins) == 2 else y-2.54
        for index, name in enumerate(pins):
            net(x-5.08, round(start_y + index*2.54, 4), name, -1)

    def note(text, x, y):
        items.append(f'(text {q(text)} (at {x} {y} 0) (effects (font (size 1.524 1.524)) (justify left)) (uuid {uid(text)}))')

    p = 'Charge05:AZ324P-E1'
    note('ISOLATED ADJ EMULATOR ONLY - NEVER CONNECT TO LRS OR BATTERY', 20, 20)
    note('Supply and static equivalent', 20, 38)
    header('J1', '5V isolated / RET', 46.99, 53.34, ['VDD', 'RET'])
    header('J2', '2.495V isolated / RET', 46.99, 72.39, ['REF_2495', 'RET'])
    header('J3', '0.19–1.28V command / RET', 46.99, 91.44, ['COMMAND', 'RET'])
    for i, n in enumerate(('VDD', 'RET')):
        x = 25.4 + 25.4*i
        place('power:PWR_FLAG', f'#FLG0{i+1:02}', 'PWR_FLAG', x, 113.03)
        net(x, 113.03, n, -1)
    two('R', 'R1', '14.4k', 29.21, 137.16, 'REF_2495', 'ADJ_EQ')
    two('R', 'R2', '15k', 67.31, 137.16, 'ADJ_EQ', 'RET')
    two('R', 'R3', '470R', 105.41, 137.16, 'ADJ_EQ', 'DRAIN')
    note('Local servo and detachable actuator drive', 115, 38)
    x, y = 153.67, 67.31
    place(p, 'U1', 'AZ324P-E1', x, y, 4)
    net(x-7.62, y-2.54, 'PLUS_D', -1)
    net(x-7.62, y+2.54, 'MINUS_D', -1)
    net(x+7.62, y, 'OUT_D', 1)
    two('R', 'R4', '10k', 111.76, 54.61, 'ADJ_EQ', 'PLUS_D')
    two('R', 'R5', '100k', 111.76, 81.28, 'COMMAND', 'MINUS_D')
    two('C', 'C1', '10nF', 190.5, 53.34, 'OUT_D', 'MINUS_D')
    two('R', 'R6', '1k', 189.23, 87.63, 'DRIVE', 'GATE')
    two('R', 'R7', '100k', 224.79, 87.63, 'GATE', 'RET')
    header('J4', 'Drive jumper: default open', 232.41, 55.88, ['OUT_D', 'DRIVE'])
    header('J5', 'S72 leads, verify G/D/S', 232.41, 116.84, ['GATE', 'DRAIN', 'RET'])
    note('Unused channels as followers; positive input at RET', 20, 154)
    for j, ch in enumerate('ABC', 1):
        x, y = 35.56 + (j-1)*45.72, 166.37
        place(p, 'U1', 'AZ324P-E1', x, y, j)
        net(round(x-7.62, 4), y-2.54, 'RET', -1)
        net(round(x-7.62, 4), y+2.54, ch+'_FOLLOW', -1)
        net(round(x+7.62, 4), y, ch+'_FOLLOW', 1)
    x, y = 179.07, 166.37
    place(p, 'U1', 'AZ324P-E1', x, y, 5)
    net(x-2.54, y-7.62, 'VDD', -1)
    net(x-2.54, y+7.62, 'RET', -1)
    two('C', 'C2', '100nF', 213.36, 166.37, 'VDD', 'RET')
    two('C', 'C3', '10uF', 247.65, 166.37, 'VDD', 'RET')
    return (f'(kicad_sch (version 20250114) (generator "eeschema") (uuid {uid("sheet")}) (paper "A4")\n'
            + '(lib_symbols\n' + '\n'.join(symbols.values()) + ')\n' + '\n'.join(items)
            + f'\n(sheet_instances (path "/" (page "1")))\n)\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--symbols', type=Path, default=Path('/usr/share/kicad/symbols'))
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    args.output.write_text(generate(args.symbols))
    args.output.with_name('Charge05.kicad_sym').write_text(
        '(kicad_symbol_lib (version 20241209) (generator kicad_symbol_editor)\n'
        + az324_symbol(args.symbols, 'AZ324P-E1') + '\n)\n')
