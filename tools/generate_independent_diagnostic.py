#!/usr/bin/env python3
"""Generate Charge-05-specific independent diagnostic wiring and analog front ends."""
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
pinlib('ATtiny404_SOIC14',[(i,n) for i,n in enumerate(['VCC','PA4','PA5','PA6','PA7','PB3','PB2_TX','PB1','PB0','PA0_UPDI','PA1_AIN1','PA2_AIN2','PA3','GND'],1)])
pinlib('Diag_5V_2',[(1,'5V'),(2,'GND')]);pinlib('Probe_2',[(1,'SIGNAL'),(2,'GND')]);pinlib('UPDI_2',[(1,'UPDI'),(2,'GND')]);two('Resistor');two('Capacitor')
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
# ADS1015 slow observation: V_SET, CV_NEG, CC_SET 0..3.3V; reserve 0..24V.
# Do not connect to unknown transient nodes or live bench until rail and injection limits are qualified.
for ch in range(4):
 y=round(100.33+ch*38.1,2); n=ch+1
 signal=['V_SET','CV_NEG','CC_SET','AUX_0_24V'][ch]
 sym('Probe_2',f'J{10+n}',33.02,round(y-5.08,2),signal+' INPUT',fpj(2))
 connect(signal,27.94,y);connect('GND',27.94,round(y+5.08,2))
 sym('Resistor',f'R{n}1',69.85,y,'0R' if ch<3 else '100k 1%',fp2)
 connect(signal,64.77,y);connect(f'DIV{ch}',74.93,y,7.62)
 sym('Resistor',f'R{n}2',101.6,round(y+10.16,2),'DNP' if ch<3 else '10k 1%',fp2)
 if ch==3:
  connect(f'DIV{ch}',96.52,round(y+10.16,2));connect('GND',106.68,round(y+10.16,2),7.62)
 else:
  nc(96.52,round(y+10.16,2));nc(106.68,round(y+10.16,2))
 sym('Resistor',f'R{n}3',130.81,y,'4.7k',fp2)
 connect(f'DIV{ch}',125.73,y);connect(f'ADS{ch}',135.89,y,7.62)
 sym('Capacitor',f'C{n}',161.29,round(y+10.16,2),'1nF',fpc)
 connect(f'ADS{ch}',156.21,round(y+10.16,2));connect('GND',166.37,round(y+10.16,2),7.62)
 text(f'ADS{ch} {signal}: '+('direct 0..3.3V ONLY' if ch<3 else '100k/10k 0..24V ONLY'),191.77,round(y+3,2))
# MCU separate diagnostic power and UART2 TX open drain; all six fast inputs provisioned.
sym('ATtiny404_SOIC14','U1',53.34,264.16,'ATtiny404-SS 5V', 'Package_SO:SOIC-14_3.9x8.7mm_P1.27mm')
for i,n in enumerate(['5V','FAST_VS_PA7','FAST_ACS_RAW','FAST_V_CMD','FAST_ADJ_SENSE',None,'UART2_RX',None,None,'UPDI','FAST_GATE','FAST_VDD_MAIN',None,'GND'],1):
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
# Open-drain TX: MCU sinks only; R50 pulls the shared TX/RX net to Axon 3V3.
# R50=1k => 3.3mA low-state sink; qualify rise time at 1Mbaud on actual cable.
sym('Resistor','R50',229.87,274.32,'1k',fp2)
connect('3V3',224.79,274.32);connect('UART2_RX',234.95,274.32,7.62)
text('UART PB2 open drain, 1k pullup to Axon 3V3; verify 1Mbaud edges.',192.0,307.34)
# Six dedicated fast input connectors and RC front ends; no shared ADC/ADS nets.
for i,(name,pin,div) in enumerate([('VS_PA7',4,False),('ACS_RAW',5,False),('V_CMD',6,False),('ADJ_SENSE',7,True),('GATE',1,True),('VDD_MAIN',2,False)]):
 y=round(360.68+i*35.56,2); n=i+1
 sym('Probe_2',f'J{20+n}',33.02,round(y-5.08,2),name+' INPUT',fpj(2))
 connect(name,27.94,y);connect('GND',27.94,round(y+5.08,2))
 sym('Resistor',f'R{60+n}',69.85,y,'47k 1%' if div else '0R',fp2)
 connect(name,64.77,y);connect('FAST_PRE'+str(i),74.93,y,7.62)
 if div:
  sym('Resistor',f'R{70+n}',101.6,round(y+10.16,2),'10k 1%',fp2)
  connect('FAST_PRE'+str(i),96.52,round(y+10.16,2));connect('GND',106.68,round(y+10.16,2),7.62)
 sym('Resistor',f'R{80+n}',130.81,y,'4.7k',fp2)
 connect('FAST_PRE'+str(i),125.73,y);connect('FAST_'+name,135.89,y,7.62)
 sym('Capacitor',f'C{20+n}',161.29,round(y+10.16,2),'1nF',fpc)
 connect('FAST_'+name,156.21,round(y+10.16,2));connect('GND',166.37,round(y+10.16,2),7.62)
 text(f'FAST {name}: '+('47k/10k 0..20V nominal' if div else '0R link 0..5V nominal')+'; NO CLAMP',191.77,round(y+3,2))
text('Fast ADC: PA4=VS_PA7 (VOUT), PA5=ACS, PA6=V_CMD, PA7=ADJ, PA1=GATE, PA2=VDD.',18.0,340.0)
text('Dedicated DUT connectors J21..J26. Shared GND is NOT galvanic isolation.',18.0,346.0)
body=f'(kicad_sch (version 20250114) (generator "eeschema") (uuid "{root}") (paper "A1") (title_block (title "Charge-05 independent diagnostic: Charge-05 signals + ADS1015 + ATtiny404 + UART2") (rev "A2 - OFFLINE CANDIDATE")) (lib_symbols {" ".join(libs)}) {" ".join(parts)} (embedded_fonts no))\n'
out=Path(__file__).resolve().parents[1]/'docs/rev.2/analog-cc-cv/Independent-Diagnostic-A1.kicad_sch';out.write_text(body);print(out)

libpath=out.parent / 'Diag.kicad_sym'
libpath.write_text('(kicad_symbol_lib (version 20231120) (generator "kicad_symbol_editor") ' + ' '.join(libs).replace('(symbol "Diag:', '(symbol "') + ')\n')
(out.parent / 'sym-lib-table').write_text('(sym_lib_table (lib (name "Diag")(type "KiCad")(uri "${KIPRJMOD}/Diag.kicad_sym")(options "")(descr "Independent diagnostic local symbols")))\n')
