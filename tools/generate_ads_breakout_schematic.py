#!/usr/bin/env python3
from pathlib import Path
from uuid import uuid4
U=lambda:str(uuid4())
root=U()
def lib(n,p):
 s=f'(symbol "Diag:{n}" (pin_names (offset 1.27)) (in_bom yes) (on_board yes) (property "Reference" "J" (at 0 5 0) (effects (font (size 1.27 1.27)))) (property "Value" "{n}" (at 0 2 0) (effects (font (size 1.27 1.27)))) (symbol "{n}_0_1" (rectangle (start 0 0) (end 38.1 {-7.62*(len(p)+1)}) (stroke (width 0.254) (type default)) (fill (type background)))) (symbol "{n}_1_1"'
 for i,v in enumerate(p,1):s+=f'(pin passive line (at -5.08 {-7.62*i} 0) (length 5.08) (name "{v}" (effects (font (size 1.27 1.27)))) (number "{i}" (effects (font (size 1.27 1.27)))))'
 return s+'))'
def inst(n,ref,x,y,pitch):
 return f'(symbol (lib_id "Diag:{n}") (at {x} {y} 0) (unit 1) (in_bom yes) (on_board yes) (dnp no) (uuid "{U()}") (property "Reference" "{ref}" (at {x+23} {y+2} 0) (effects (font (size 1.27 1.27)))) (property "Value" "{n}" (at {x+23} {y+6} 0) (effects (font (size 1.27 1.27)))) (property "Footprint" "Connector_PinHeader_2.54mm:PinHeader_1x{pitch:02d}_P2.54mm_Vertical" (at {x} {y} 0) (effects (font (size 1.27 1.27)) (hide yes))) (instances (project "ADS1015-Harness-A1" (path "/{root}" (reference "{ref}") (unit 1)))))'
def w(x,y):return f'(wire (pts (xy {x} {y}) (xy {x-12.7} {y})) (stroke (width 0) (type default)) (uuid "{U()}"))'
def l(n,x,y):return f'(label "{n}" (at {x} {y} 0) (effects (font (size 1.27 1.27)) (justify left bottom)) (uuid "{U()}"))'
def t(n,x,y):return f'(text "{n}" (at {x} {y} 0) (effects (font (size 1.27 1.27)) (justify left)) (uuid "{U()}"))'
a=['3V3','GND','I2C_SCL','I2C_SDA'];b=['3V3','GND','I2C_SCL','I2C_SDA','GND',None,'ADC_A0','ADC_A1','ADC_A2','ADC_A3']
s=[inst('Axon_I2C_4','J1',58.42,55.88,4),inst('ADS_Module_10','J2',160.02,33.02,10)]
for i,n in enumerate(a,1):
 x,y=53.34,round(55.88+7.62*i,2);s.extend([w(x,y),l(n,x-12.7,y)])
for i,n in enumerate(b,1):
 x,y=154.94,round(33.02+7.62*i,2)
 if n is None:s.append(f'(no_connect (at {x} {y}) (uuid "{U()}"))')
 else:s.extend([w(x,y),l(n,x-12.7,y)])
s.extend([t('ADS breakout: verified header silk, 10 pins, off-board',100.33,20.32),t('SDA/SCL pullups: 10k each to V (operator measured)',100.33,25.4),t('ADDR tied GND for nominal 0x48; verify onboard strapping',100.33,132.08),t('A0-A3 low-voltage nets ONLY; DUT front ends not yet qualified',100.33,137.16),t('ALERT intentionally NC. Do not add I2C pullups.',100.33,142.24),t('Axon physical header pins NOT yet verified',15.24,109.22)])
body=f'(kicad_sch (version 20250114) (generator "eeschema") (uuid "{root}") (paper "A4") (title_block (title "ADS1015 off-board I2C harness") (rev "A1")) (lib_symbols {lib("Axon_I2C_4",["3V3","GND","SCL","SDA"])} {lib("ADS_Module_10",["V","G","SCL","SDA","ADDR","ALERT","A0","A1","A2","A3"])}) {" ".join(s)} (embedded_fonts no))\n'
out=Path(__file__).resolve().parents[1]/'docs/rev.2/analog-cc-cv/ADS1015-Harness-A1.kicad_sch';out.write_text(body);print(out)
