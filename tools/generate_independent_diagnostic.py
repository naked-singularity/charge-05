#!/usr/bin/env python3
"""Generate Charge-05-specific independent diagnostic wiring and analog front ends."""
from pathlib import Path
from uuid import uuid4
import sys
U=lambda:str(uuid4()); root=U(); parts=[]; libs=[]
project='Independent-Diagnostic-A1'
def pinlib(name,pins):
 s=f'(symbol "Diag:{name}" (pin_names (offset 1.27)) (in_bom yes) (on_board yes) (property "Reference" "J" (at 0 5.08 0) (effects (font (size 1.27 1.27)))) (property "Value" "{name}" (at 0 2.54 0) (effects (font (size 1.27 1.27)))) (symbol "{name}_0_1" (rectangle (start 0 0) (end {25.4 if name=="Probe_2" else 38.1} {-5.08*(len(pins)+1)}) (stroke (width 0.254) (type default)) (fill (type background)))) (symbol "{name}_1_1"'
 for num,n in pins:
  y=-5.08*int(num);s+=f'(pin passive line (at -5.08 {y} 0) (length 5.08) (name "{n}" (effects (font (size 1.27 1.27)))) (number "{num}" (effects (font (size 1.27 1.27)))))'
 libs.append(s+'))')
def two(name):
 libs.append(f'(symbol "Diag:{name}" (pin_numbers (hide yes)) (pin_names (hide yes)) (in_bom yes) (on_board yes) (property "Reference" "R" (at 0 4 0) (effects (font (size 1.27 1.27)))) (property "Value" "{name}" (at 0 2 0) (effects (font (size 1.27 1.27)))) (symbol "{name}_0_1" (rectangle (start -2.54 1.27) (end 2.54 -1.27) (stroke (width 0.254) (type default)) (fill (type background)))) (symbol "{name}_1_1" (pin passive line (at -5.08 0 0) (length 2.54) (name "1" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27))))) (pin passive line (at 5.08 0 180) (length 2.54) (name "2" (effects (font (size 1.27 1.27)))) (number "2" (effects (font (size 1.27 1.27)))))))')
def sym(name,ref,x,y,value,fp,foot=True):
 hide_value = ' (hide yes)' if name in ('Probe_2','Axon_Header_5','ADS_Module_10','Diag_5V_2','UPDI_2') else ''
 parts.append(f'(symbol (lib_id "Diag:{name}") (at {x} {y} 0) (unit 1) (in_bom yes) (on_board yes) (dnp no) (uuid "{U()}") (property "Reference" "{ref}" (at {x} {y-4} 0) (effects (font (size 1.27 1.27)))) (property "Value" "{value}" (at {x} {y+4} 0) (effects (font (size 1.27 1.27)){hide_value})) (property "Footprint" "{fp}" (at {x} {y} 0) (effects (font (size 1.27 1.27)) (hide yes))) (instances (project "{project}" (path "/{root}" (reference "{ref}") (unit 1)))))')
def wire(x1,y1,x2,y2):
 parts.append(f'(wire (pts (xy {x1} {y1}) (xy {x2} {y2})) (stroke (width 0) (type default)) (uuid "{U()}"))')
def label(n,x,y):parts.append(f'(label "{n}" (at {x} {y} 0) (effects (font (size 1.27 1.27)) (justify left bottom)) (uuid "{U()}"))')
def connect(n,x,y,dx=-7.62):wire(x,y,round(x+dx,2),y);label(n,round(x+dx,2),y)
def nc(x,y):parts.append(f'(no_connect (at {x} {y}) (uuid "{U()}"))')
def junction(x,y):parts.append(f'(junction (at {x} {y}) (diameter 0) (color 0 0 0 0) (uuid "{U()}"))')
def text(n,x,y):parts.append(f'(text "{n}" (at {x} {y} 0) (effects (font (size 1.27 1.27)) (justify left)) (uuid "{U()}"))')
pinlib('ADS_Module_10',[(i,n) for i,n in enumerate(['V','G','SCL','SDA','ADDR','ALERT','A0','A1','A2','A3'],1)])
pinlib('Axon_Header_5',[(i,n) for i,n in enumerate(['3V3','GND','I2C_SCL','I2C_SDA','UART2_RX'],1)])
pinlib('ATtiny404_SOIC14',[(i,n) for i,n in enumerate(['VCC','PA4','PA5','PA6','PA7','PB3','PB2_TX','PB1','PB0','PA0_UPDI','PA1_AIN1','PA2_AIN2','PA3','GND'],1)])
pinlib('Diag_5V_2',[(1,'5V'),(2,'GND')]);pinlib('Diag_12V_2',[(1,'12V'),(2,'GND')]);pinlib('Probe_2',[(1,'SIG'),(2,'GND')]);pinlib('UPDI_2',[(1,'UPDI'),(2,'GND')]);two('Resistor');two('Capacitor')
# Regulator pin mapping is the physical L7805CV TO-220 front-view IN/GND/OUT.
libs.append('(symbol "Diag:LM7805CV" (pin_names (offset 1.27)) (in_bom yes) (on_board yes) (property "Reference" "U" (at 0 5.08 0) (effects (font (size 1.27 1.27)))) (property "Value" "LM7805CV" (at 0 -6.35 0) (effects (font (size 1.27 1.27)))) (symbol "LM7805CV_0_1" (rectangle (start -6.35 3.81) (end 6.35 -3.81) (stroke (width 0.254) (type default)) (fill (type background)))) (symbol "LM7805CV_1_1" (pin power_in line (at -10.16 0 0) (length 3.81) (name "IN" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27))))) (pin power_in line (at 0 -10.16 90) (length 6.35) (name "GND" (effects (font (size 1.27 1.27)))) (number "2" (effects (font (size 1.27 1.27))))) (pin power_out line (at 10.16 0 180) (length 3.81) (name "OUT" (effects (font (size 1.27 1.27)))) (number "3" (effects (font (size 1.27 1.27)))))))')
libs.append('(symbol "Diag:Power_Source" (in_bom no) (on_board no) (property "Reference" "#FLG" (at 0 4 0) (effects (font (size 1.27 1.27)))) (property "Value" "PWR_FLAG" (at 0 2 0) (effects (font (size 1.27 1.27)))) (symbol "Power_Source_0_1" (polyline (pts (xy -1.27 1.27) (xy 0 2.54) (xy 1.27 1.27)) (stroke (width 0.254) (type default)) (fill (type none)))) (symbol "Power_Source_1_1" (pin power_out line (at 0 0 90) (length 0) (name "PWR_FLAG" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27)))))))')
fp2='Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal';fpc='Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm';fpc_bulk='Capacitor_THT:CP_Radial_D5.0mm_P2.00mm';fpj=lambda n:f'Connector_PinHeader_2.54mm:PinHeader_1x{n:02d}_P2.54mm_Vertical'

# Layout v3: functional columns, explicit local signal paths, remote labels only
# at block boundaries. All coordinates on the 1.27 mm KiCad grid.
# Sheet A2 landscape 594 x 420 mm, separated fast and slow lanes.
def local_label(name,x,y):
    label(name,x,y)

def line(x1,y1,x2,y2):
    wire(round(x1,2),round(y1,2),round(x2,2),round(y2,2))

def branch(x,y,side_x,side_y):
    line(x,y,x,side_y)
    line(x,side_y,side_x,side_y)
    junction(x,y)

def probe(ref,name,y,first_ref,div_ref,series_ref,cap_ref,div,value):
    # Input connector -> first resistor -> optional divider -> series R -> ADC.
    # Local path is continuous; only the far ADC pin uses a remote label.
    cy=round(y+5.08,2)
    sym('Probe_2',ref,50.8,y,name+' INPUT',fpj(2))
    if div:
        line(45.72,cy,92.71,cy)
        local_label(name,81.28,cy)
        sym('Resistor',first_ref,97.79,cy,'47k 1%' if name!='AUX_0_24V' else '100k 1%',fp2)
        line(102.87,cy,142.24,cy)
    else:
        # Direct conductor replaces redundant 0R; retain the source net label.
        line(45.72,cy,142.24,cy)
        local_label(name,81.28,cy)
    if div:
        local_label('FAST_PRE'+str(int(ref[1:])-21) if ref.startswith('J2') else 'DIV'+str(int(ref[1:])-11),142.24,cy)
    if div:
        # A T-junction from the real divider node to its ground leg.
        ry=round(cy+12.7,2)
        branch(129.54,cy,142.24,ry)
        sym('Resistor',div_ref,147.32,ry,'10k 1%',fp2)
        line(152.4,ry,161.29,ry)
        local_label('GND',161.29,ry)
    line(142.24,cy,173.99,cy)
    sym('Resistor',series_ref,179.07,cy,'4.7k',fp2)
    line(184.15,cy,241.3,cy)
    ry=round(cy+12.7,2)
    branch(215.9,cy,226.06,ry)
    cap_values={'C21':'1nF','C22':'1nF','C25':'1nF','C23':'2.2nF','C24':'2.2nF','C2':'2.2nF','C3':'2.2nF','C26':'10nF','C1':'10nF','C4':'10nF'}
    sym('Capacitor',cap_ref,231.14,ry,cap_values[cap_ref],fpc)
    line(236.22,ry,245.11,ry)
    local_label('GND',245.11,ry)
    local_label('FAST_'+name if ref.startswith('J2') else 'ADS'+str(int(ref[1:])-11),241.3,cy)
    # The return is intentionally local to the input connector.
    line(45.72,round(y+10.16,2),53.34,round(y+10.16,2))
    local_label('GND',53.34,round(y+10.16,2))

text('FAST ACQUISITION  |  SIX DUT INPUTS -> ATtiny404 ADC',35.56,38.1)
text('Input and filter chains are local; remote labels only at ADC pins.',35.56,45.72)
fast=[('VS_PA7',False),('ACS_RAW',False),('V_CMD',False),('ADJ_SENSE',True),('GATE',True),('VDD_MAIN',False)]
for i,(name,div) in enumerate(fast):
    n=i+1
    probe(f'J{20+n}',name,round(55.88+i*30.48,2),f'R{60+n}',f'R{70+n}',f'R{80+n}',f'C{20+n}',div,'')

# Microcontroller sits immediately right of the fast measurement paths.
sym('ATtiny404_SOIC14','U1',322.58,66.04,'ATtiny404-SS 5V','Package_SO:SOIC-14_3.9x8.7mm_P1.27mm')
for i,n in enumerate([None,'FAST_VS_PA7','FAST_ACS_RAW','FAST_V_CMD','FAST_ADJ_SENSE',None,None,None,None,'UPDI','FAST_GATE','FAST_VDD_MAIN',None,'GND'],1):
    x,y=317.5,round(66.04+5.08*i,2)
    if n is None:
        if i not in (1,7):nc(x,y)
    else:connect(n,x,y)
text('ATtiny404: pin numbers shown in SOIC-14 symbol',298.45,53.34)
# Keep both supply capacitors directly on a common local 5V/GND pair
# beside U1; connect the 5V branch directly to U1 VCC (pin 1).
# The GND rail remains a shared power label at U1 pin14, not a remote
# standalone block. PB2 pull-up R50 is wired directly to U1 pin7.
sym('Capacitor','C10',283.21,48.26,'100nF',fpc)
sym('Capacitor','C11',283.21,60.96,'10uF',fpc_bulk)
# C10/C11 5V ends on common left rail.
line(278.13,48.26,269.24,48.26)
line(278.13,60.96,269.24,60.96)
line(269.24,48.26,269.24,71.12)
line(269.24,71.12,317.5,71.12)
junction(269.24,60.96);junction(269.24,71.12)
local_label('5V',269.24,48.26)
# GND ends on shared short rail; U1 GND uses the common ground label.
line(288.29,48.26,298.45,48.26)
line(288.29,60.96,298.45,60.96)
line(298.45,48.26,298.45,60.96)
junction(298.45,60.96)
local_label('GND',298.45,60.96)
text('C11 +5V LEFT / GND RIGHT',263.0,40.64)
# Local 12V -> 5V supply (separate lower-right functional block).
text('POWER 12V 0.5A SMPS -> LM7805CV -> DIAG 5V', 401.32, 308.28)
sym('Diag_12V_2', 'J5', 426.72, 313.36, 'EXTERNAL 12V DC / 0.5A', fpj(2))
sym('LM7805CV', 'U2', 477.52, 330, 'LM7805CV', 'Package_TO_SOT_THT:TO-220-3_Vertical')
line(421.64, 318.44, 451.0, 318.44)
sym('Power_Source', '#FLG1', 451, 330, 'PWR_FLAG', '')
line(451.0, 318.44, 451.0, 330)
line(451.0, 330, 467.36, 330)
line(421.64, 323.52, 421.64, 345.11)
local_label('GND', 421.64, 345.11)
sym('Capacitor', 'C12', 451, 347.65, '330nF (334)', fpc)
sym('Capacitor', 'C14', 451, 360.35, '10uF 50V', fpc_bulk)
line(445.92, 347.65, 441, 347.65)
line(441, 347.65, 441, 330)
line(441, 330, 451, 330)
line(445.92, 360.35, 441, 360.35)
line(441, 347.65, 441, 360.35)
line(456.08, 347.65, 464, 347.65)
line(456.08, 360.35, 464, 360.35)
line(464, 347.65, 464, 360.35)
local_label('GND', 464, 360.35)
sym('Capacitor', 'C13', 510.54, 347.65, '100nF (104)', fpc)
line(487.68, 330, 500.38, 330)
line(500.38, 330, 510.54, 330)
junction(500.38, 330)
line(505.46, 347.65, 500.38, 347.65)
line(500.38, 347.65, 500.38, 330)
line(515.62, 347.65, 523.24, 347.65)
local_label('GND', 523.24, 347.65)
line(477.52, 340.16, 477.52, 347.65)
local_label('GND', 477.52, 347.65)
sym('Power_Source', '#FLG2', 477.52, 347.65, 'PWR_FLAG', '')
local_label('5V', 510.54, 330)
sym('Diag_5V_2', 'J3', 535.94, 324.92, 'REGULATED 5V OUT', fpj(2))
line(510.54, 330, 530.86, 330)
line(530.86, 335.08, 530.86, 347.65)
local_label('GND', 530.86, 347.65)
text('7805 heat: P=(12-5)*I; verify actual load', 401.32, 376.86)
sym('UPDI_2','J4',426.72,106.68,'UPDI programming',fpj(2))
connect('UPDI',421.64,111.76);connect('GND',421.64,116.84)
# PB2 pin 7 = x317.5/y101.6. Direct wire to R50 instead of labels on both ends.
sym('Resistor','R50',285.75,101.6,'1k',fp2)
line(290.83,101.6,317.5,101.6)
local_label('UART2_RX',307.34,101.6)
line(280.67,101.6,269.24,101.6)
local_label('3V3',269.24,101.6)
text('PB2 pin7 OD TX; R50 to Axon 3V3',370.84,157.48)

text('SLOW ACQUISITION  |  FOUR DUT INPUTS -> ADS1015',35.56,249.0)
slow=[('V_SET',False),('CV_NEG',False),('CC_SET',False),('AUX_0_24V',True)]
for i,(name,div) in enumerate(slow):
    n=i+1
    probe(f'J{10+n}',name,round(264.16+i*38.1,2),f'R{n}1',f'R{n}2',f'R{n}3',f'C{n}',div,'')

sym('ADS_Module_10','J2',322.58,264.16,'HW-ADS1015 breakout OFFBOARD',fpj(10))
for i,n in enumerate(['3V3','GND','SCL','SDA','GND',None,'ADS0','ADS1','ADS2','ADS3'],1):
    x,y=317.5,round(264.16+5.08*i,2)
    if n is None:nc(x,y)
    else:connect(n,x,y)
text('ADS1015: module pullups on SCL/SDA; ADDR=GND',299.72,327.66)

text('AXON INTERFACE  |  UART2 + I2C0 (NO UART3 CHANGES)',400.05,175.26)
sym('Axon_Header_5','J1',455.93,187.96,'AXON HEADER VERIFY PINS',fpj(5))
for i,n in enumerate(['3V3','GND','SCL','SDA','UART2_RX'],1):connect(n,450.85,round(187.96+5.08*i,2))
text('J1 physical Axon pins: 1, 6, 5, 3, 11',400.05,238.76)
text('Power domains: diagnostic MCU 5V; ADS and Axon 3V3',400.05,250.19)
text('Shared GND is NOT galvanic isolation.',400.05,261.62)
text('CC_SET is a provisional alias; verify physical CC node before wiring.',400.05,273.05)
text('AUX_0_24V: provisional divider, do not attach unqualified signals.',400.05,284.48)
text('REV A2 | OFFLINE CANDIDATE | KEEP DUT DISCONNECTED UNTIL QUALIFIED',400.05,295.91)
body=f'(kicad_sch (version 20250114) (generator "eeschema") (uuid "{root}") (paper "A2") (title_block (title "Charge-05 independent diagnostic: direct local input chains") (rev "A2 - LAYOUT REVIEW")) (lib_symbols {" ".join(libs)}) {" ".join(parts)} (embedded_fonts no))\n'
out=Path(__file__).resolve().parents[1]/'docs/rev.2/analog-cc-cv/Independent-Diagnostic-A1.kicad_sch';out.write_text(body)
libpath=out.parent / 'Diag.kicad_sym'
libpath.write_text('(kicad_symbol_lib (version 20231120) (generator "kicad_symbol_editor") ' + ' '.join(libs).replace('(symbol "Diag:', '(symbol "') + ')\n')
(out.parent / 'sym-lib-table').write_text('(sym_lib_table (lib (name "Diag")(type "KiCad")(uri "${KIPRJMOD}/Diag.kicad_sym")(options "")(descr "Independent diagnostic local symbols")))\n')
print(out)
