#!/usr/bin/env python3
"""Independent physical-pin contract for generated KiCad diagnostic schematic."""
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict

root=ET.parse(sys.argv[1]).getroot()
nets={}
for net in root.findall('./nets/net'):
    name=net.get('name').lstrip('/')
    nets[name]={(node.get('ref'),node.get('pin')) for node in net.findall('node')}
def expect(name, pins):
    missing=set(pins)-nets.get(name,set())
    if missing:raise AssertionError(f'{name}: missing {sorted(missing)}; actual {sorted(nets.get(name,set()))}')
expect('3V3',{('J1','1'),('J2','1')})
expect('GND',{('J1','2'),('J2','2'),('J2','5'),('J3','2'),('J4','2'),('U1','14')})
expect('SCL',{('J1','3'),('J2','3')})
expect('SDA',{('J1','4'),('J2','4')})
expect('5V',{('J3','1'),('U1','1'),('C10','1'),('C11','1')})
expect('UART2_RX',{('U1','7'),('R50','2'),('J1','5')})
expect('3V3',{('J1','1'),('J2','1'),('R50','1')})
expect('UPDI',{('U1','10'),('J4','1')})
for i,signal in enumerate(('V_SET','CV_NEG','CC_SET','AUX_0_24V')):
 n=i+1
 expect(signal,{(f'J{10+n}','1')})
 if i==3:
  expect(signal,{(f'R{n}1','1')})
  expect(f'DIV{i}',{(f'R{n}1','2'),(f'R{n}3','1')})
 else:
  expect(signal,{(f'J{10+n}','1'),(f'R{n}3','1')})
 if i==3:
  expect(f'DIV{i}',{(f'R{n}2','1')})
  expect('GND',{(f'R{n}2','2')})
 expect(f'ADS{i}',{(f'R{n}3','2'),(f'C{n}','1'),('J2',str(7+i))})
 assert ('J2',str(7+i)) not in nets['GND']
for n,(signal,pin) in zip((1,3,4,5,6),(('VS_PA7','2'),('V_CMD','4'),('ADJ_SENSE','5'),('GATE','11'),('VDD_MAIN','12'))):
 i=n-1
 expect(signal,{(f'J{20+n}','1')})
 if n in (4,5):
  expect(signal,{(f'R{60+n}','1')})
  expect(f'FAST_PRE{i}',{(f'R{60+n}','2'),(f'R{80+n}','1')})
 else:
  expect(signal,{(f'J{20+n}','1'),(f'R{80+n}','1')})
 if n in (4,5):
  expect(f'FAST_PRE{i}',{(f'R{70+n}','1')})
  expect('GND',{(f'R{70+n}','2')})
 expect(f'FAST_{signal}',{(f'R{80+n}','2'),(f'C{20+n}','1'),('U1',pin)})
 expect('GND',{(f'C{20+n}','2')})
assert all((f'J{n}', '2') not in nets['GND'] for n in (11,12,13,14,21,23,24,25,26)), 'diagnostic tap must be single-pin'
assert any(pins == {('J2','6')} and 'unconnected-' in name for name,pins in nets.items()), 'ALERT must remain NC'
assert not ({'R11','R21','R31','R61','R62','R63','R66','R12','R22','R32'} & {c.get('ref') for c in root.findall('./components/comp')}), 'obsolete placeholders remain'
assert any(pins == {('U1','3')} and 'unconnected-' in name for name,pins in nets.items()), 'PA5 must remain NC'
assert not any(ref in {c.get('ref') for c in root.findall('./components/comp')} for ref in ('J22','R82','C22')), 'ACS channel must be absent'
print('PASS: five independent named fast channels, four ADS inputs, UPDI, UART2, power domains')
