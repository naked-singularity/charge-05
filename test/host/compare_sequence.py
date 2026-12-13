"""Screen complete staircase, modelled knee and long HOLD against frozen v5."""
import csv
import sys

def read(path):
    with open(path) as f:
        return {tuple(map(int,r[:4])):tuple(map(float,r[4:])) for r in csv.reader(f)}

a,b=map(read,sys.argv[1:3])
assert a.keys()==b.keys() and len(a)==96
bad=[]
for k,x in a.items():
    y=b[k]
    # completed stages, total/max-stage groups, positive peak, faults, HOLD groups,
    # total drift groups, drift peak.
    if y[0]<x[0] or y[4]>x[4]:
        bad.append((k,"completion/fault",x,y))
    elif x[0]==16 and (y[1]>x[1]*1.10+17 or y[2]>x[2]+17 or y[3]>x[3]+50):
        bad.append((k,"staircase",x,y))
    elif x[6] and (y[6]<x[6] or y[5]<x[5]-.05*x[6] or y[7]>x[7]+50):
        bad.append((k,"drift",x,y))
print("Sequence cases",len(a),"baseline completed",sum(x[0]==16 for x in a.values()),
      "candidate completed",sum(x[0]==16 for x in b.values()),
      "baseline/candidate faults",sum(x[4] for x in a.values()),sum(x[4] for x in b.values()))
for k,x in a.items():
    if k[0]==0 and x[6]:
        y=b[k]
        print("DRIFT",k,"hold %",round(100*x[5]/x[6],2),round(100*y[5]/max(1,y[6]),2),
              "peak",x[7],y[7])
for item in bad: print("SEQUENCE_REGRESSION",item)
assert not bad,len(bad)
