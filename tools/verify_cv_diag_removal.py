#!/usr/bin/env python3
"""Verify CV-A2 diagnostic removal and independent 7805 power nets (XML netlists)."""
import sys
import xml.etree.ElementTree as ET
from itertools import combinations

def nets(path):
 root=ET.parse(path).getroot()
 return [{(p.get('ref'),p.get('pin')) for p in n.findall('node')} for n in root.findall('./nets/net')]

def check(before,after,power):
 old,new,pwr=map(nets,(before,after,power))
 removed={'R12','R13','R14'}
 adc_pins={'2','4','11','12','13'}
 keep=lambda x:x[0] not in removed and not (x[0]=='U3' and x[1] in adc_pins)
 def pairs(ns):return {tuple(sorted((x,y))) for net in ns for x,y in combinations(sorted(z for z in net if keep(z)),2)}
 assert pairs(old)==pairs(new),'Functional CV-A2 connectivity changed'
 assert not any(x[0] in removed for n in new for x in n),'Old diagnostics still populated'
 assert any({('U3','3'),('R11','2'),('C9','1')}<=n for n in new),'ACS712 ADC path must be retained'
 assert any({('U3','5'),('R10','2'),('R15','1'),('R23','1')}<=n for n in new),'VS_PA7 path must be retained'
 for pin in adc_pins:
  assert any({('U3',pin)}==n for n in new),f'U3 ADC pin {pin} not isolated'
 def shared(*pins):return any(set(pins)<=n for n in pwr)
 assert shared(('J5','1'),('U2','1'),('C12','1'),('C14','1')),'12V input net'
 assert shared(('U2','3'),('J3','1'),('C13','1'),('C10','1'),('C11','1'),('U1','1')),'5V output net'
 assert shared(('U2','2'),('J5','2'),('J3','2'),('C12','2'),('C13','2'),('C14','2')),'GND net'
 assert not shared(('J5','1'),('J3','1')),'12V/5V short'
 print('PASS: CV functional pin pairs unchanged; five MCU ADC pins isolated; 7805 input/output/ground independently verified')
if __name__=='__main__':
 assert len(sys.argv)==4,'usage: verify_cv_diag_removal.py before.xml after.xml independent.xml'
 check(*sys.argv[1:])
