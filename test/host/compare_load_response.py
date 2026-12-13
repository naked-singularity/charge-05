"""Compare identical host-only load models; reject major regressions."""
import csv
import statistics
import sys

def read(path):
    with open(path) as stream:
        return {tuple(map(int,r[:5])): tuple(map(float,r[5:])) for r in csv.reader(stream)}

old, new = map(read, sys.argv[1:])
assert old.keys() == new.keys() and len(old) == 144
for key in old:
    t0,p0,_=old[key]
    t1,p1,_=new[key]
    assert t1>0 and t1<=t0+1.0, (key,old[key],new[key])
    assert p1<=p0+50, (key,old[key],new[key])
for a in range(3):
    for direction in range(2):
        keys=[k for k in old if k[0]==a and k[4]==direction]
        before=statistics.median(old[k][0] for k in keys)
        after=statistics.median(new[k][0] for k in keys)
        print(f"load scenario={a} remove={direction}: median {before:.3f}s -> {after:.3f}s")
        assert after<=before+0.3
print("Matched load response regression PASS")
