"""Advisory field bounds, netlist audit and small-signal CV sensitivity."""
import sys,json,subprocess,xml.etree.ElementTree as ET
from pathlib import Path
import sexpdata
d=Path(sys.argv[1])
root=sexpdata.loads(next(d.glob('*.kicad_sch')).read_text())
def children(x,k):
    return [a for a in x if isinstance(a,list) and a and str(a[0])==k]
def one(x,k):
    return next(iter(children(x,k)),[])
boxes=[]
warn=[]
for sym in children(root,'symbol'):
    for p in children(sym,'property'):
        if p[1] not in ('Reference','Value') or one(p,'hide')[1:]==[sexpdata.Symbol('yes')]: continue
        e=one(p,'effects')
        if 'hide' in map(str,e): continue
        a=one(p,'at')
        if not a: continue
        x,y=a[1:3]
        angle=a[3] if len(a)>3 else 0
        size=one(one(e,'font'),'size')
        h,w=size[1:3] if size else (1.27,1.27)
        w*=len(p[2])*.85
        if (angle-one(sym,'at')[3])%180: w,h=h,w
        if angle not in (0,90): warn.append(['rotation',p[2],angle])
        if x-w/2<0 or y-h/2<0 or x+w/2>594 or y+h/2>420: warn.append(['A2 bounds',p[2]])
        for X,Y,W,H,t in boxes:
            if abs(x-X)<(w+W)/2 and abs(y-Y)<(h+H)/2: warn.append(['possible overlap',p[2],t,x,y])
        boxes.append((x,y,w,h,p[2]))
(d/'layout.json').write_text(json.dumps(warn,indent=2))
nets=[[n.get('name'),[a.get('ref')+'.'+a.get('pin') for a in n.findall('node')]] for n in ET.parse(d/'netlist.xml').findall('.//net')]
print('fields',len(boxes),'warnings',len(warn),'nets',len(nets))
for name,pins in nets:
    if any(p.startswith(('U1.','U3.','R20.','U2.')) for p in pins): print(name,pins)
if d.name=='isolated-adj': sys.exit(0)
assert any({'U3.5','R10.2','R15.1'}<=set(p) for _,p in nets) or any('U3.5' in p and {'R10','R15'}<={x.split('.')[0] for x in p} for _,p in nets)

assert any({'U2.3','U1.4','U3.1'}<=set(p) for _,p in nets)
if d.name=='CV-A2':
    for group in ('J6.1 F1.1','J7.5 J8.1 R27.1','U3.6 J8.2 R26.2','U3.1 R26.1','J8.3 R27.2 U1.11','U3.8 R21.1','U3.12 R21.2 R22.1 C10.1 R24.1','U1.3 R23.2 C11.1','R23.1 U3.5','U3.13 U1.2 R24.2 R25.1','R25.2 C12.1','U1.1 C12.2 R4.1 R12.1','C10.2 C11.2 R22.2 U1.11'):
        assert any(set(group.split())<=set(p) for _,p in nets),group
    print('CV layout',warn)
    sys.exit(0)
if d.name=='CCCV-A1':
    # KiCad-exported electrical netlist is authoritative; do not infer connections
    # from nearby text or matching label names alone.
    for group in (
        'U1.5 R28.2 R29.1 C13.1',
        'U1.6 R31.2 R32.1 C14.1',
        'U1.7 D3.2',
        'U1.1 D2.2',
        'D2.1 D3.1 R4.1 R12.1',
        'U3.3 R28.1',
        'U1.4 U2.3 U3.1',
    ):
        if not any(set(group.split())<=set(p) for _,p in nets):
            raise AssertionError('CCCV-A1 net mismatch: '+group)
    print('CCCV-A1 netlist audit complete; stability and safety not verified')
    sys.exit(0)
for group in ('U3.7 R20.1 J7.1','R20.2 J7.4','U3.2 R12.2','U3.11 R14.2','R1.2 R2.1 R4.1 R12.1'):
    assert any(set(group.split())<=set(p) for _,p in nets),group
print('field review',warn[:12])
for tau in ('0.1','1','10','50'):
    deck=f"""CV sensitivity only, assumed single pole plant; ideal op amp, no clipping
Vref ref 0 PWL(0 0 1m 0 2m 2.164)
Rsrc ref set 6k
Cset set 0 22u
Rin set neg 20k
Rz cmd z 2.2k
Cz z neg 2.2u
Ea cmd 0 pos neg 100000
Rtop out sense 10k
Rbot sense 0 2.2k
Rf sense pos 10k
Cf pos 0 100n
Vload load 0 PULSE(0 0.87 2 100u 100u 1 5)
Bplant raw 0 V=15.35-5.04*v(cmd)-v(load)
Rp raw out 1
Cp out 0 {tau}m
.control
tran 100u 4
meas tran lowest min v(out) from=2 to=3
meas tran highest max v(out) from=3 to=4
wrdata response-{tau}.dat v(out) v(cmd) v(set)
ac dec 40 0.1 100k
wrdata ac-{tau}.dat v(out)
quit
.endc
.end
"""
    deck=deck.replace('Vref ref 0 PWL','Vref ref 0 AC 1 PWL')
    (d/'model.cir').write_text(deck)
    r=subprocess.run(['ngspice','-b','model.cir'],cwd=d,capture_output=True,text=True,check=True)
    (d/f'model-{tau}.log').write_text(r.stdout+r.stderr)
    print(tau,[s for s in r.stdout.splitlines() if s.startswith(('lowest','highest'))])
    assert all((d/f'{k}-{tau}.dat').stat().st_size>100 for k in ('response','ac'))
    (d/'model.cir').rename(d/f'model-{tau}.cir')

    # Averaged PWM. High-Z disconnect at reset leaves the physical 15k bleed.
    for delay in ('0.001','0.2'):
        test=deck.replace(deck.splitlines()[0],'CV rail sensitivity; assumed powered A, no D or LRS dynamics beyond one pole')
        test=test.replace('Ea cmd 0 pos neg 100000','Ba cmd 0 V=max(0.02,min(3.5,10000*(v(pos)-v(neg))))')
        test=test.replace('Vref ref 0 AC 1 PWL(0 0 1m 0 2m 2.164)','Vref ref 0 3.60656')
        test=test.replace('Rsrc ref set 6k',f"""Venable en 0 PWL(0 0 {delay} 0 {float(delay)+0.00001} 1 2 1 2.00001 0 2.5 0 2.50001 1)
Sdrive ref pin en 0 drive
.model drive SW(Ron=0.1 Roff=1e12 Vt=0.5 Vh=0.01)
Rsrc pin set 10k
Rbleed set 0 15k""")
        test=test.replace('PULSE(0 0.87 2 100u 100u 1 5)','0')
        test=test[:test.index('.control')]+""".control
tran 100u 4 uic
let above = v(out) gt 12
let excess = (v(out)-12)*above
meas tran timeabove integ above from=0 to=1.99
meas tran voltseconds integ excess from=0 to=1.99
meas tran startpeak max v(out) from=0 to=1.99
meas tran settled find v(out) at=1.99
meas tran resetpeak max v(out) from=2 to=4
meas tran recovered find v(out) at=3.99
quit
.endc
.end
"""
        name=f'rails-{tau}-{delay}'
        (d/(name+'.cir')).write_text(test)
        run=subprocess.run(['ngspice','-b',name+'.cir'],cwd=d,capture_output=True,text=True)
        (d/(name+'.log')).write_text(run.stdout+run.stderr)
        vals=[line for line in run.stdout.splitlines() if line.startswith(('timeabove ','voltseconds ','startpeak ','settled ','resetpeak ','recovered '))]
        print(name,vals,run.stderr[-250:])
        assert len(vals)==6 and not run.returncode
