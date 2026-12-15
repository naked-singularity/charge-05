#!/usr/bin/env python3
"""Exclusive localhost/SSH-tunnel client for the opt-in passive FEEDBACKTEST."""
import argparse
import json
import socket
import sys
import time


def off_reported(row):
    # Commanded GPIO state and sampled telemetry, not independent readback.
    return (row.get("fixture_mask")==0 and row.get("fixture_duty")==0
            and row.get("remote_armed") is False and row.get("target_mv")==0
            and row.get("pwm_counts")==0 and row.get("mode")=="IDLE"
            and row.get("fault")=="NONE" and row.get("boot") is False
            and row.get("current_mean_valid") is True
            and type(row.get("current_mean_ma")) is int
            and abs(row["current_mean_ma"])<=225)


def run(port,log):
    buf=bytearray()
    started=sent=False
    terminal=None
    deadline=time.monotonic()+10
    next_ping=0.
    with socket.create_connection(("127.0.0.1",port),timeout=2) as conn:
        conn.settimeout(.1)
        def receive():
            try:
                chunk=conn.recv(65536)
            except socket.timeout:
                return []
            if not chunk:
                raise OSError("bridge disconnected")
            buf.extend(chunk)
            rows=[]
            while b"\n" in buf:
                line,_,rest=buf.partition(b"\n")
                buf[:]=rest
                row=json.loads(line)
                if not isinstance(row,dict):
                    raise ValueError("invalid bridge row")
                log.write(line.decode("utf-8")+"\n")
                log.flush()
                rows.append(row)
            if len(buf)>65536:
                raise ValueError("oversized bridge row")
            return rows
        try:
            while time.monotonic()<deadline:
                now=time.monotonic()
                if sent and now>=next_ping:
                    conn.sendall(b"PING\n")
                    next_ping=now+.25
                for row in receive():
                    if not sent and row.get("feedback_test_capable") is True:
                        conn.sendall(b"FEEDBACKTEST\n")
                        sent=True
                        deadline=now+5
                        next_ping=now
                        continue
                    if not sent or row.get("test_kind")!="feedback":
                        continue
                    events=row.get("event",[])
                    if "TEST_START" in events:
                        started=True
                        deadline=now+90
                    if started and row.get("test_state") in ("DONE","FAILED"):
                        terminal=row
                        break
                if terminal is not None:
                    break
            if terminal is not None and terminal.get("test_state")=="DONE" and off_reported(terminal):
                print("DONE: commanded OFF and settled passive current reported; verify physically")
                return 0
            print("FAILED: "+str(terminal.get("remote_note") if terminal else "not ready/acknowledged or timed out"),file=sys.stderr)
            return 1
        finally:
            if sent and not (terminal is not None and terminal.get("test_state")=="DONE" and off_reported(terminal)):
                confirmed=False
                try:
                    conn.sendall(b"STOP\n")
                    until=time.monotonic()+2
                    # Do not credit old buffered frames as post-STOP proof.
                    # Only accept the explicit terminal event; no hard readback.
                    while time.monotonic()<until:
                        for row in receive():
                            if ("TEST_END" in row.get("event",[]) and
                                row.get("test_kind")=="feedback" and
                                row.get("test_state")=="FAILED" and
                                row.get("remote_note")=="Operator STOP" and off_reported(row)):
                                confirmed=True
                        if confirmed:
                            break
                except (OSError,ValueError,UnicodeError):
                    pass
                print("STOP requested; "+("terminal OFF reported; verify physically" if confirmed
                      else "OFF not independently confirmed; verify/use physical cutoff"),file=sys.stderr)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--port",type=int,default=8765)
    ap.add_argument("--output",required=True,help="new JSONL file")
    ap.add_argument("--confirm-passive",action="store_true",
                    help="both channels wired, only selected qualified fused channel energized, no battery/inverter or other load, physical cutoff, supervision")
    args=ap.parse_args()
    if not args.confirm_passive or not 1<=args.port<=65535:
        ap.error("explicit safe passive bench confirmation and valid port required")
    try:
        with open(args.output,"x",encoding="utf-8") as log:
            return run(args.port,log)
    except (OSError,ValueError,UnicodeError,KeyboardInterrupt) as exc:
        print(f"Interrupted: {exc}; verify physical OFF",file=sys.stderr)
        return 1


if __name__=="__main__":
    sys.exit(main())
