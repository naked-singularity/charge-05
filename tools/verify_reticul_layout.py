#!/usr/bin/env python3
"""Guard reticul KiCad symbol layout against label/pin placement regressions."""
from pathlib import Path
import re
import sys

source = Path(sys.argv[1]).read_text()

def form_at(start):
    depth = 0
    quoted = escaped = False
    for pos in range(start, len(source)):
        c = source[pos]
        if quoted:
            if escaped: escaped = False
            elif c == "\\": escaped = True
            elif c == '"': quoted = False
        elif c == '"': quoted = True
        elif c == '(': depth += 1
        elif c == ')':
            depth -= 1
            if depth == 0: return source[start:pos+1]
    raise ValueError('unclosed KiCad S-expression')

def block(prefix, match):
    blocks = []
    for m in re.finditer(re.escape(prefix), source):
        b = form_at(m.start())
        if match(b): blocks.append(b)
    assert len(blocks) == 1, (prefix, len(blocks))
    return blocks[0]

def property_position(ref, name):
    b = block('(symbol', lambda x: f'(property "Reference" "{ref}"' in x and '(lib_id "Diag:' in x)
    m = re.search(r'\(property "'+name+r'" "[^"]*" \(at ([-\d.]+) ([-\d.]+) 0\)', b)
    assert m, (ref, name)
    return tuple(map(float, m.groups()))

u1 = block('(symbol "Diag:ATtiny404_SOIC14"', lambda x: True)
pins = {}
for m in re.finditer(r'\(pin passive line',u1):
    pb = form_at(source.index(u1)+m.start())
    number = re.search(r'\(number "(\d+)"',pb)
    pos = re.search(r'\(at ([-\d.]+) ([-\d.]+) (\d+)\)',pb)
    assert number and pos
    pins[int(number.group(1))] = tuple(map(float,pos.groups()))
for pin in range(1,15):
    x,y,orientation = pins[pin]
    expected_y = -5.08*(pin if pin <= 7 else 15-pin)
    assert abs(y-expected_y)<0.01, (pin,y)
    assert x == (-5.08 if pin <= 7 else 43.18), (pin,x)
    assert orientation == (0 if pin <= 7 else 180), (pin,orientation)
assert '(rectangle (start 0 0) (end 38.1 -38.1)' in u1
assert 2.54 <= 66.04-property_position('U1','Reference')[1] <= 6.35
assert 2.54 <= property_position('U1','Value')[1]-104.14 <= 6.35
assert 2.54 <= 326.39-property_position('U2','Reference')[1] <= 6.35
# GND lead from U2 exits at y=340.36, below the body at 334.01.
assert 2.54 <= property_position('U2','Value')[1]-340.36 <= 6.35
probe = block('(symbol "Diag:Probe_1"',lambda x: True)
assert '(at 30.48 -5.08 180)' in probe
for ref in ('J11','J12','J13','J14','J21','J23','J24','J25','J26'):
    b = block('(symbol',lambda x: f'(property "Reference" "{ref}"' in x and '(lib_id "Diag:Probe_1")' in x)
    assert 'PinHeader_1x01' in b,ref
    assert property_position(ref,'Value')[1] > float(re.search(r'\(at [-\d.]+ ([-\d.]+) 0\)',b).group(1))+10,ref
print('PASS: SOIC14 physical layout, external U1/U2 captions, mirrored one-pin taps')
