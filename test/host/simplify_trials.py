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


def shared_evidence(s):
    # valid=1: flat-pair count; valid=2: upper probe exponent.
    # If valid=0 evidence is inactive; clearing it at saturation is inert.
    s=replace(s,"uint8_t settled, gain, flat, valid, boost;","uint8_t settled, gain, flat, valid;")
    s=replace(s,"return (mv<ADAPT_DEAD_MV", "return (s->valid==1U && mv<ADAPT_DEAD_MV")
    s=replace(s,"(target>=ADAPT_UPPER_MV && error<=250U && s->boost);","(s->valid==2U && target>=ADAPT_UPPER_MV && error<=250U && s->flat);")
    s=replace(s,"s->flat=s->valid=s->boost=0;","s->flat=s->valid=0;")
    s=replace(s,"    if (upper) {\n        s->flat=0;\n","    if (upper) {\n")
    s=replace(s,"    } else {\n        s->boost=0;\n        /* One unchanged-duty","    } else {\n        /* One unchanged-duty")
    s=replace(s,"} else { s->valid=0; s->boost=0; }","} else { s->valid=s->flat=0; }")
    return s.replace("s->boost","s->flat")

def evidence_probe(s):
    s=replace(s,"if (s->flat<ADAPT_UPPER_BOOST) ++s->flat;",
              "if (s->flat<8U) s->flat=s->flat ? (uint8_t)(s->flat<<1) : (uint8_t)2U;")
    return replace(s,"uint8_t probe=(uint8_t)(1U<<s->flat);",
                   "uint8_t probe=s->flat ? s->flat : 1U;")

def shared_evidence_delta(s):
    s=replace(s,"    if (upper) {\n        if (s->valid", "    uint16_t dv=voltage_error(mv,s->prev_mv);\n    if (upper) {\n        if (s->valid")
    s=replace(s,"voltage_error(mv,s->prev_mv)>ADAPT_NOISE_MV) {\n            s->flat=0;","dv>ADAPT_NOISE_MV) {\n            s->flat=0;")
    return replace(s,"            uint16_t dv=voltage_error(mv,s->prev_mv);\n","")

def exact_arithmetic(s):
    s=replace(s,"(dv+dd-1U)/dd","(dv-1U)/dd+1U")
    return replace(s,"error/(2U*gain)","(error>>1)/gain")

def inline_error(s):
    return replace(s,"static __attribute__((noinline)) uint16_t voltage_error","static inline uint16_t voltage_error")

def separate_scheduler(s):
    return replace(s,"static inline uint8_t control_due","static __attribute__((noinline)) uint8_t control_due")

def separate_controller(s):
    return replace(s,"static __attribute__((unused)) uint16_t auto_next","static __attribute__((noinline,unused)) uint16_t auto_next")

def gain_helper(s):
    start=s.index("                        uint16_t estimate=")
    end=s.index("\n                    } else if",start)
    block=s[start:end]
    # Isolate the division and bounded asymmetric update to reduce live registers.
    helper="""static __attribute__((noinline)) uint8_t update_gain(uint8_t gain,uint16_t dv,uint16_t dd)
{
    uint16_t estimate=(dv+dd-1U)/dd;
    if (estimate>ADAPT_GAIN_MAX) estimate=ADAPT_GAIN_MAX;
    if (estimate<ADAPT_GAIN_MIN) estimate=ADAPT_GAIN_MIN;
    if (estimate>gain) return (uint8_t)estimate;
    return gain>estimate ? gain-1U : gain;
}

"""
    s=s[:start]+"                        s->gain=update_gain(s->gain,dv,dd);"+s[end:]
    return replace(s,"static __attribute__((unused)) uint16_t auto_next",helper+"static __attribute__((unused)) uint16_t auto_next")

def fast_cap(s):
    # Skip division when error<=100; same step and probe handling.
    return replace(s,"uint16_t step=error/(2U*gain);","uint16_t step=error<=100U ? 1U : error/(2U*gain);")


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
    "evidence":shared_evidence(stage),
    "evidence-delta":shared_evidence_delta(shared_evidence(stage)),
    "evidence-probe":evidence_probe(shared_evidence(stage)),
    "evidence-arithmetic":exact_arithmetic(shared_evidence(stage)),
    "arithmetic":exact_arithmetic(stage),
    "evidence-inline-error":inline_error(shared_evidence(stage)),
    "evidence-separate-scheduler":separate_scheduler(shared_evidence(stage)),
    "evidence-separate-controller":separate_controller(shared_evidence(stage)),
    "gain-helper":gain_helper(stage),
    "evidence-gain-helper":gain_helper(shared_evidence(stage)),
    "evidence-fast-cap":fast_cap(shared_evidence(stage)),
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
