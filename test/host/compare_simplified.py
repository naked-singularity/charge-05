"""Matched synthetic ramp, plateau and steep-load gates versus frozen v5.
No physical limits are changed; tolerances are engineering screening only."""
import csv
import re
import sys

def ramps(path):
    lines=open(path).read().splitlines()
    r={}
    for line in lines:
        if line.startswith("tau="):
            m=re.fullmatch(r"tau=(\S+) shift=(\S+) load=(\S+) noise=(\S+) variable=([\d.]+)s peak=([\d.]+)mV .*", line)
            assert m, line
            r[("ramp",*m.groups()[:4])]=tuple(map(float,m.groups()[4:]))
        elif line.startswith("upper "):
            m=re.fullmatch(r"upper scenario=(\d+) mode=(\d+) time=([\d.]+)s duty=(\d+) V=([\d.]+) settled=(\d+) .*", line)
            assert m,line
            if m[2]=="2":
                r[("upper",m[1])]=(float(m[3]),float(m[5]),int(m[4]),int(m[6]))
    assert len(r)==27,len(r)
    return r

def steep(path):
    with open(path) as f:
        return {tuple(map(int,row[:4])):tuple(map(float,row[4:])) for row in csv.reader(f)}

a,b=map(ramps,sys.argv[1:3])
assert a.keys()==b.keys()
for k in a:
    assert b[k][0]<=a[k][0]+1.0,(k,a[k],b[k])
    assert b[k][1]<=a[k][1]+50,(k,a[k],b[k])
    if k[0]=="upper":
        assert (a[k][2]==4096)==(b[k][2]==4096),(k,a[k],b[k])
        assert (a[k][3]>=4)==(b[k][3]>=4),(k,a[k],b[k])
print("Matched ramp/upper: cases",len(a),"max delay",round(max(b[k][0]-a[k][0] for k in a),3),"s")
a,b=map(steep,sys.argv[3:5])
assert a.keys()==b.keys() and len(a)==80
base_fail=sum(x[-1]!=2 or x[3] for x in a.values())
new_fail=sum(x[-1]!=2 or x[3] for x in b.values())
print("Wider steep repeated-load model: baseline failures",base_fail,"candidate failures",new_fail)
bad=[]
for k in a:
    x,y=a[k],b[k]
    if y[3]>x[3] or y[2]>x[2]+50 or y[-1]<x[-1] or y[4]>x[4]+2:
        bad.append((k,x,y))
    elif x[-1]==2 and (y[0]>x[0]+1.0 or y[1]>x[1]+1.0):
        bad.append((k,x,y))
for item in bad: print("STEPPED REGRESSION",item)
assert not bad, len(bad)
print("Wider repeated-load model PASS")
