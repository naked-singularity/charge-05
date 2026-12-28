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
expect('3V3',{('J1','1'),('J2','1')}|{(f'D{i}1','2') for i in range(1,5)})
expect('GND',{('J1','2'),('J2','2'),('J2','5'),('J3','2'),('J4','2'),('U1','14'),('R51','2')}|{(f'D{i}2','1') for i in range(1,5)})
expect('SCL',{('J1','3'),('J2','3')})
expect('SDA',{('J1','4'),('J2','4')})
expect('5V',{('J3','1'),('U1','1'),('C10','1'),('C11','1')})
expect('MCU_TX',{('U1','4'),('R50','1')})
expect('UART2_RX',{('R50','2'),('R51','1'),('J1','5')})
expect('UPDI',{('U1','10'),('J4','1')})
for i in range(4):
 n=i+1
 expect(f'IN{i}',{(f'J{10+n}','1'),(f'R{n}1','1')})
 expect(f'DIV{i}',{(f'R{n}1','2'),(f'R{n}2','1'),(f'R{n}3','1')})
 expect(f'ADS{i}',{(f'R{n}3','2'),(f'C{n}','1'),(f'D{n}1','1'),(f'D{n}2','2'),('J2',str(7+i))}|({('U1',str(11+i))} if i<2 else set()))
 assert ('J2',str(7+i)) not in nets['GND']
assert any(pins == {('J2','6')} and 'unconnected-' in name for name,pins in nets.items()), 'ALERT must remain NC'
print('PASS: 4 divider/filter/clamp paths, ADS header, MCU pins, UPDI, UART2, 3V3/5V domains')
