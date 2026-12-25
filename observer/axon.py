"""Receive only. No GPIO or PWM ownership."""
import sys
import json
import re
import serial

def decode(line, vdd):
    if not re.fullmatch(rb'@[0-9]{1,5}(,[0-9]{1,4}){5}\n', line):
        return
    seq, cmd, current, adj, psu, gate = map(int, line[1:].split(b','))
    if seq > 65535 or max(cmd,current,adj,psu,gate)>1023:
        return
    k = vdd / 1024
    return dict(seq=seq, cmd_mv=round(cmd*k), acs_mv=round(current*k),
                adj_mv=round(adj*k), psu_mv=round(psu*k*133/33),
                gate_mv=round(gate*k), vdd_assumed_mv=vdd)

if __name__ == '__main__':
    with serial.Serial(sys.argv[1],9600,timeout=2,exclusive=True) as port:
        port.reset_input_buffer()
        while True:
            line=port.read_until(size=48)
            if not line:
                raise SystemExit('UART timeout')
            row=decode(line,int(sys.argv[2]))
            if row:
                print(json.dumps(row),flush=True)
