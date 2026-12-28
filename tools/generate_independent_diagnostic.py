#!/usr/bin/env python3
"""Generate off-board diagnostic wiring and four conditioned unipolar ADS inputs."""
from pathlib import Path
from uuid import uuid4
import sys
U=lambda:str(uuid4()); root=U(); parts=[]; libs=[]
project='Independent-Diagnostic-A1'
def pinlib(name,pins):
 s=f'(symbol "Diag:{name}" (pin_names (offset 1.27)) (in_bom yes) (on_board yes) (property "Reference" "J" (at 0 5.08 0) (effects (font (size 1.27 1.27)))) (property "Value" "{name}" (at 0 2.54 0) (effects (font (size 1.27 1.27)))) (symbol "{name}_0_1" (rectangle (start 0 0) (end 38.1 {-5.08*(len(pins)+1)}) (stroke (width 0.254) (type default)) (fill (type background)))) (symbol "{name}_1_1"'
 for num,n in pins:
  y=-5.08*int(num);s+=f'(pin passive line (at -5.08 {y} 0) (length 5.08) (name "{n}" (effects (font (size 1.27 1.27)))) (number "{num}" (effects (font (size 1.27 1.27)))))'
 libs.append(s+'))')
def two(name):
 libs.append(f'(symbol "Diag:{name}" (pin_numbers (hide yes)) (pin_names (hide yes)) (in_bom yes) (on_board yes) (property "Reference" "R" (at 0 4 0) (effects (font (size 1.27 1.27)))) (property "Value" "{name}" (at 0 2 0) (effects (font (size 1.27 1.27)))) (symbol "{name}_0_1" (rectangle (start -2.54 1.27) (end 2.54 -1.27) (stroke (width 0.254) (type default)) (fill (type background)))) (symbol "{name}_1_1" (pin passive line (at -5.08 0 0) (length 2.54) (name "1" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27))))) (pin passive line (at 5.08 0 180) (length 2.54) (name "2" (effects (font (size 1.27 1.27)))) (number "2" (effects (font (size 1.27 1.27)))))))')
def sym(name,ref,x,y,value,fp,foot=True):
 parts.append(f'(symbol (lib_id "Diag:{name}") (at {x} {y} 0) (unit 1) (in_bom yes) (on_board yes) (dnp no) (uuid "{U()}") (property "Reference" "{ref}" (at {x} {y-4} 0) (effects (font (size 1.27 1.27)))) (property "Value" "{value}" (at {x} {y+4} 0) (effects (font (size 1.27 1.27)))) (property "Footprint" "{fp}" (at {x} {y} 0) (effects (font (size 1.27 1.27)) (hide yes))) (instances (project "{project}" (path "/{root}" (reference "{ref}") (unit 1)))))')
def wire(x1,y1,x2,y2):
 parts.append(f'(wire (pts (xy {x1} {y1}) (xy {x2} {y2})) (stroke (width 0) (type default)) (uuid "{U()}"))')
def label(n,x,y):parts.append(f'(label "{n}" (at {x} {y} 0) (effects (font (size 1.27 1.27)) (justify left bottom)) (uuid "{U()}"))')
def connect(n,x,y,dx=-7.62):wire(x,y,round(x+dx,2),y);label(n,round(x+dx,2),y)
def nc(x,y):parts.append(f'(no_connect (at {x} {y}) (uuid "{U()}"))')
def text(n,x,y):parts.append(f'(text "{n}" (at {x} {y} 0) (effects (font (size 1.27 1.27)) (justify left)) (uuid "{U()}"))')
pinlib('ADS_Module_10',[(i,n) for i,n in enumerate(['V','G','SCL','SDA','ADDR','ALERT','A0','A1','A2','A3'],1)])
pinlib('Axon_Header_5',[(i,n) for i,n in enumerate(['3V3','GND','I2C_SCL','I2C_SDA','UART2_RX'],1)])
pinlib('ATtiny404_SOIC14',[(i,n) for i,n in enumerate(['VCC','PA4','PA5','PA6_TX','PA7','PB3','PB2','PB1','PB0','PA0_UPDI','PA1_AIN1','PA2_AIN2','PA3','GND'],1)])
pinlib('Diag_5V_2',[(1,'5V'),(2,'GND')]);pinlib('Probe_2',[(1,'SIGNAL'),(2,'GND')]);pinlib('UPDI_2',[(1,'UPDI'),(2,'GND')]);two('Resistor');two('Capacitor');two('Schottky_Clamp')
fp2='Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal';fpc='Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm';fpj=lambda n:f'Connector_PinHeader_2.54mm:PinHeader_1x{n:02d}_P2.54mm_Vertical'
# ADS board and Axon physical interface; module pullups measured 10k to V.
sym('ADS_Module_10','J2',165.1,27.94,'HW-ADS1015 breakout OFFBOARD',fpj(10))
for i,n in enumerate(['3V3','GND','SCL','SDA','GND',None,'ADS0','ADS1','ADS2','ADS3'],1):
 x,y=160.02,round(27.94+5.08*i,2)
 if n is None:nc(x,y)
 else:connect(n,x,y)
sym('Axon_Header_5','J1',55.88,27.94,'AXON HEADER VERIFY PINS',fpj(5))
for i,n in enumerate(['3V3','GND','SCL','SDA','UART2_RX'],1):connect(n,50.8,round(27.94+5.08*i,2))
text('ADS module: onboard 10k SDA/SCL pullups confirmed. NO EXTERNAL I2C PULLUPS.',100.33,17.78)
text('ADDR grounded => 0x48; module IC identity not electrically verified.',100.33,22.86)
# 4 analog input channels: 100k/10k divider + 4.7k isolation + 10nF RC; low-voltage only.
for ch in range(4):
 y=round(100.33+ch*38.1,2); n=ch+1
 sym('Probe_2',f'J{10+n}',33.02,round(y-5.08,2),f'IN{ch} 0..24V',fpj(2))
 connect(f'IN{ch}',27.94,y);connect('GND',27.94,round(y+5.08,2))
 sym('Resistor',f'R{n}1',69.85,y,'100k 1%',fp2)
 connect(f'IN{ch}',64.77,y);connect(f'DIV{ch}',74.93,y,7.62)
 sym('Resistor',f'R{n}2',101.6,round(y+10.16,2),'10k 1%',fp2)
 connect(f'DIV{ch}',96.52,round(y+10.16,2));connect('GND',106.68,round(y+10.16,2),7.62)
 sym('Resistor',f'R{n}3',130.81,y,'4.7k',fp2)
 connect(f'DIV{ch}',125.73,y);connect(f'ADS{ch}',135.89,y,7.62)
 sym('Schottky_Clamp',f'D{n}1',203.2,round(y+10.16,2),'BAT43', 'Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal')
 connect(f'ADS{ch}',198.12,round(y+10.16,2));connect('3V3',208.28,round(y+10.16,2),7.62)
 sym('Schottky_Clamp',f'D{n}2',203.2,round(y+20.32,2),'BAT43', 'Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal')
 connect('GND',198.12,round(y+20.32,2));connect(f'ADS{ch}',208.28,round(y+20.32,2),7.62)
 sym('Capacitor',f'C{n}',161.29,round(y+10.16,2),'10nF',fpc)
 connect(f'ADS{ch}',156.21,round(y+10.16,2));connect('GND',166.37,round(y+10.16,2),7.62)
 text(f'CH{ch}: 100k / 10k divider, 4.7k isolation, 10nF shunt; NOT surge-qualified',191.77,round(y+3,2))
# MCU separate diagnostic power and UART2 TX 5V->3V3 passive divider; only 2 ADC channels provisioned.
sym('ATtiny404_SOIC14','U1',53.34,264.16,'ATtiny404-SS 5V', 'Package_SO:SOIC-14_3.9x8.7mm_P1.27mm')
for i,n in enumerate(['5V',None,None,'MCU_TX',None,None,None,None,None,'UPDI','ADS0','ADS1',None,'GND'],1):
 x,y=48.26,round(264.16+5.08*i,2)
 if n is None:nc(x,y)
 else:connect(n,x,y)
sym('Diag_5V_2','J3',118.11,264.16,'EXTERNAL REGULATED 5V',fpj(2))
connect('5V',113.03,269.24);connect('GND',113.03,274.32)
sym('UPDI_2','J4',118.11,289.56,'UPDI programming',fpj(2))
connect('UPDI',113.03,294.64);connect('GND',113.03,299.72)
sym('Capacitor','C10',168.91,274.32,'100nF',fpc)
connect('5V',163.83,274.32);connect('GND',173.99,274.32,7.62)
sym('Capacitor','C11',168.91,292.1,'10uF',fpc)
connect('5V',163.83,292.1);connect('GND',173.99,292.1,7.62)
# UART divider 1.2k top, 1.8k lower, output ~3.0V; capacitor not placed due to 1Mbaud edges.
sym('Resistor','R50',229.87,274.32,'1.2k',fp2)
connect('MCU_TX',224.79,274.32);connect('UART2_RX',234.95,274.32,7.62)
sym('Resistor','R51',229.87,289.56,'1.8k',fp2)
connect('UART2_RX',224.79,289.56);connect('GND',234.95,289.56,7.62)
text('UART 5V->3V3 divider: verify 1Mbaud edges and power-off backfeed before use.',192.0,307.34)
text('MCU AIN1/AIN2 share ADS0/ADS1 conditioned signals; verify ADC settling.',18.0,348.0)
text('No direct DUT wiring. Shared GND is NOT galvanic isolation.',18.0,355.0)
body=f'(kicad_sch (version 20250114) (generator "eeschema") (uuid "{root}") (paper "A2") (title_block (title "Charge-05 independent diagnostic: ADS1015 + ATtiny404 + UART2") (rev "A1 - QUALIFICATION")) (lib_symbols {" ".join(libs)}) {" ".join(parts)} (embedded_fonts no))\n'
out=Path(__file__).resolve().parents[1]/'docs/rev.2/analog-cc-cv/Independent-Diagnostic-A1.kicad_sch';out.write_text(body);print(out)

libpath=out.parent / 'Diag.kicad_sym'
libpath.write_text('(kicad_symbol_lib (version 20231120) (generator "kicad_symbol_editor") ' + ' '.join(libs).replace('(symbol "Diag:', '(symbol "') + ')\n')
(out.parent / 'sym-lib-table').write_text('(sym_lib_table (lib (name "Diag")(type "KiCad")(uri "${KIPRJMOD}/Diag.kicad_sym")(options "")(descr "Independent diagnostic local symbols")))\n')
