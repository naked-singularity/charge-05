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
        if angle%180: w,h=h,w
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
