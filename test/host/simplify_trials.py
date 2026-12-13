"""Temporary host/AVR experiment. No additional firmware profiles."""
import pathlib
import subprocess
import tempfile
import re
import sys
import shutil

root=pathlib.Path(__file__).resolve().parents[2]
header=root/"include/s72_control.h"
baseline=root/"test/host/baseline-v5"
stage=header.read_text()
quant=(root/"test/host/trial-quantized.h").read_text()

def replace(s,a,b):
    if a not in s: raise ValueError(a)
    return s.replace(a,b,1)

def fixed(s):
    start=s.index("                if (dd>=8U && dv>ADAPT_NOISE_MV)")
    end=s.index("\n            }\n        } else s->flat=0;",start)
    s=s[:start]+s[end:]
    s=s.replace("    if (!s->gain) s->gain=ADAPT_GAIN_DEFAULT;\n","")
    s=s.replace(" &&\n            s->gain<=ADAPT_GAIN_DEFAULT","")
    s=s.replace("    if (mv<target && error>=1600U && s->flat>=3U && s->gain>ADAPT_GAIN_DEFAULT)\n        s->gain=ADAPT_GAIN_DEFAULT;\n","")
    s=s.replace("uint8_t gain=s->gain;","uint8_t gain=ADAPT_GAIN_DEFAULT;")
    s=s.replace("s->flat<3U","s->flat<2U")
    return s

def simple_steep(s):
    start=s.index("                if (dd>=8U && dv>ADAPT_NOISE_MV)")
    end=s.index("\n            }\n        } else s->flat=0;",start)
    return s[:start]+"""                if (dd>=8U && dv>ADAPT_NOISE_MV) {
                    /* High local response or a contradictory observation:
                       choose conservative gain until a qualified quiet pair. */
                    if (((dv-1U)>>4)>=dd ||
                        ((duty>s->prev_duty)!=(mv>s->prev_mv) && dv>ADAPT_REVERSE_MV))
                        s->gain=32U;
                    else if (s->gain>ADAPT_GAIN_DEFAULT) --s->gain;
                }"""+s[end:]

def direct_probe(s):
    # Equivalent exponent -> actual power-of-two step storage, 0=no evidence.
    s=replace(s,"if (s->boost<ADAPT_UPPER_BOOST) ++s->boost;",
              "if (s->boost<8U) s->boost=s->boost ? (uint8_t)(s->boost<<1) : (uint8_t)2U;")
    return replace(s,"uint8_t probe=(uint8_t)(1U<<s->boost);",
                   "uint8_t probe=s->boost ? s->boost : 1U;")

def simple_sched(s):
    # Keep HOLD and above-target cadence; only shorten rising 15-loop eligibility.
    return replace(s,"((mv<ADAPT_DEAD_MV || mv>=ADAPT_STEEP_END_MV) && motion<=12U)",
                   "motion<=12U")

def flat_unify(s):
    # Retain 8-count anchored upper evidence, but share pair deltas.
    s=replace(s,"    if (upper) {\n        s->flat=0;",
              "    uint16_t dv=voltage_error(mv,s->prev_mv);\n    if (upper) {\n        s->flat=0;")
    s=replace(s,"voltage_error(mv,s->prev_mv)>ADAPT_NOISE_MV) {\n            s->boost=0;",
              "dv>ADAPT_NOISE_MV) {\n            s->boost=0;")
    return replace(s,"            uint16_t dv=voltage_error(mv,s->prev_mv);\n","")

def run(args,**kw):
    return subprocess.run(args,cwd=root,**kw)

def model(inc,directory,name):
    for test in ("test_adaptive","test_load_response","test_steep_response","test_sequence_response"):
        exe=directory/test
        p=run(["gcc","-std=c11","-O2","-Wall","-Wextra","-Werror","-fsanitize=undefined","-I"+str(inc),"test/host/"+test+".c","-lm","-o",str(exe)],capture_output=True,text=True)
        if p.returncode:
            print(name,test,"compile FAIL",p.stderr,flush=True); return False
        with (directory/(test+".out")).open("w") as f:
            p=run([str(exe)],stdout=f,stderr=subprocess.PIPE,text=True)
        if p.returncode:
            print(name,test,"run FAIL",p.stderr,flush=True); return False
    return True

def gate(old,new):
    a=run([sys.executable,"test/host/compare_load_response.py",str(old/"test_load_response.out"),str(new/"test_load_response.out")],capture_output=True,text=True)
    b=run([sys.executable,"test/host/compare_simplified.py",str(old/"test_adaptive.out"),str(new/"test_adaptive.out"),str(old/"test_steep_response.out"),str(new/"test_steep_response.out")],capture_output=True,text=True)
    print(a.stdout+a.stderr+b.stdout+b.stderr,flush=True)
    c=run([sys.executable,"test/host/compare_sequence.py",str(old/"test_sequence_response.out"),str(new/"test_sequence_response.out")],capture_output=True,text=True)
    print(c.stdout+c.stderr,flush=True)
    return a.returncode==0 and b.returncode==0 and c.returncode==0

variants={
    "stage1":stage,
    "quantized-division":replace(quant,"uint16_t step=gain==ADAPT_GAIN_MIN ? error/24U :\n                  gain==64U ? error>>7 : gain==32U ? error>>6 : error>>5;","uint16_t step=error/(2U*gain);"),
    "fixed-gain":fixed(stage),
    "fixed-gain-probe":direct_probe(fixed(stage)),
    "fixed-gain-shared":flat_unify(fixed(stage)),
    "fixed-gain-scheduler":simple_sched(fixed(stage)),
    "fixed-gain-probe-scheduler":simple_sched(direct_probe(fixed(stage))),
    "two-state-gain":simple_steep(stage),
    "two-state-gain-probe":direct_probe(simple_steep(stage)),
    "shared-delta":flat_unify(stage),
    "direct-probe":direct_probe(stage),
    "simpler-scheduler":simple_sched(stage),
}
with tempfile.TemporaryDirectory() as name:
    path=pathlib.Path(name)
    old=path/"baseline"; old.mkdir()
    assert model(baseline,old,"baseline")
    try:
        for name,source in variants.items():
            print("TRIAL",name,flush=True)
            d=path/name; d.mkdir()
            (d/"s72_control.h").write_text(source)
            if not model(d,d,name) or not gate(old,d):
                print("TRIAL_RESULT",name,"MODEL_FAIL",flush=True); continue
            header.write_text(source)
            sizes=[]
            for env in ("s72-uart","s72-autotest"):
                p=run(["pio","run","-e",env],capture_output=True,text=True)
                m=re.search(r"Flash:.*used (\d+) bytes",p.stdout)
                if p.returncode or not m:
                    print(name,env,"BUILD_FAIL",(p.stdout+p.stderr)[-1600:],flush=True); break
                sizes.append(int(m[1]))
            print("TRIAL_RESULT",name,"MODEL_PASS",sizes,flush=True)
    finally:
        header.write_text(stage)
