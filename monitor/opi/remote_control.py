"""Supervised host-side S72 control. Regulation and fault latch remain on MCU."""
from collections import deque
import re

def packet(code):
    if not (0 <= code <= 26 or code == 127):
        raise ValueError("command code")
    return bytes((0xa6, code, 255-code))

def target_code(mv):
    if mv == 0:
        return 0
    if not 12000 <= mv <= 14500 or (mv-12000)%100:
        raise ValueError("target")
    return 1+(mv-12000)//100

class Supervisor:
    def __init__(self, send):
        self.send=send
        self.owner=None
        self.latest={}
        self.last_frame=float("-inf")
        self.last_client=self.last_tx=self.sent_at=0.0
        self.expected=None
        self.acked=False
        self.hold_since=None
        self.steps=None
        self.test_state=None
        self.started=False
        self.events=[]
        self.notice="Read only until command-capable MCU is ready"
        self.stop_pending=False

    def ready(self, now):
        r=self.latest
        return (now-self.last_frame<2 and r.get("remote_capable")
                and r.get("adc_calibrated") and not r.get("boot")
                and r.get("fault")=="NONE" and r.get("out_mv") is not None)

    def tx(self, code, now):
        self.send(packet(code))
        self.last_tx=now

    def set_target(self, mv, now):
        self.tx(target_code(mv),now)
        self.expected=mv
        self.sent_at=now
        self.acked=False
        self.hold_since=None
        self.notice=f"Requested {mv/1000:.1f} V; awaiting MCU" if mv else "Requested IDLE; awaiting MCU"

    def finish(self, reason, now, stop=False, done=False):
        if stop and self.latest.get("remote_capable"):
            self.tx(0,now)
            self.stop_pending=True
        if self.steps is not None:
            self.test_state="DONE" if done else "FAILED"
            if self.started:
                self.events.append("TEST_END")
        self.owner=None
        self.expected=None
        self.steps=None
        self.started=False
        self.acked=False
        self.hold_since=None
        self.notice=reason

    def drop(self, client, now):
        if self.owner is client:
            self.finish("Owner disconnected; STOP requested",now,stop=True)

    def command(self, client, line, now):
        if line==b"PING":
            if self.owner is client:
                self.last_client=now
            return
        if line==b"STOP":
            self.finish("STOP requested; verify IDLE" if self.ready(now) else
                        "STOP unconfirmed; MCU lease expires",now,stop=self.ready(now))
            return
        match=re.fullmatch(rb"(SET|AUTO) ([0-9]{5})",line)
        if not match:
            return
        mv=int(match[2])
        try:
            if not mv:
                raise ValueError("zero target")
            target_code(mv)
        except ValueError:
            self.notice="Rejected: target outside 12.0–14.5 V / 0.1 V step"
            return
        if not self.ready(now):
            self.notice="Rejected: MCU not ready or RX unsupported"
            return
        if self.owner is not None and self.owner is not client:
            self.notice="Rejected: another client owns control"
            return
        if self.steps is not None or self.stop_pending:
            self.notice="Rejected: test or STOP in progress"
            return
        if self.owner is None and self.latest.get("remote_active"):
            self.notice="Rejected: previous lease active; wait or STOP"
            return
        if match[1]==b"AUTO":
            if self.latest["target_mv"] or self.latest["mode"]!="IDLE":
                self.notice="Rejected: start autotest from IDLE"
                return
            self.steps=deque([12000,0,12000,0,12000,*range(12100,mv+1,100),0])
            self.test_state="RUNNING"
            self.started=False
            mv=self.steps.popleft()
        else:
            self.test_state=None
        self.owner=client
        self.last_client=now
        self.set_target(mv,now)

    def tick(self, now):
        if self.owner is None:
            return
        if now-self.last_client>=2:
            self.finish("Client lease expired; STOP requested",now,stop=True)
        elif now-self.last_frame>=2:
            self.finish("Telemetry timeout; STOP requested",now,stop=True)
        elif not self.acked and now-self.sent_at>=2:
            self.finish("Command not acknowledged; STOP requested",now,stop=True)
        elif self.steps is not None and now-self.sent_at>=61:
            self.finish("Stage timeout; STOP requested",now,stop=True)
        elif self.expected and now-self.last_tx>=.4:
            self.tx(127,now)

    def observe(self, row, now):
        elapsed=now-self.last_frame
        self.latest=row
        self.last_frame=now
        if not row.get("remote_capable"):
            if self.owner is not None:
                self.finish("MCU changed or RX unavailable",now)
            return row
        if self.stop_pending and (row["fault"]!="NONE" or
                (not row["target_mv"] and not row["effective_pwm_counts"] and not row["remote_active"])):
            self.stop_pending=False
            self.notice+=" | fault latched" if row["fault"]!="NONE" else " | IDLE confirmed"
        if self.owner is not None:
            if {"TOUCH_SHORT","TOUCH_LONG"}.intersection(row["event"]):
                self.finish("Local button took control; host released",now)
            elif row["boot"] or row["fault"]!="NONE":
                self.finish("MCU boot or fault; host released",now)
            elif elapsed>=2 or row.get("seq_gap") or row.get("out_mv") is None or not row.get("adc_calibrated"):
                self.finish("Invalid or missing telemetry; STOP requested",now,stop=True)
            elif row["mode"]=="LIMIT":
                self.finish("LIMIT; STOP requested",now,stop=True)
            else:
                match=(row["target_mv"]==self.expected and
                       bool(row["remote_active"])==bool(self.expected) and
                       (self.expected or row["effective_pwm_counts"]==0))
                if match and not self.acked:
                    self.acked=True
                    self.notice=f"MCU accepted {self.expected/1000:.1f} V" if self.expected else "MCU accepted IDLE"
                    if self.steps is not None and not self.started:
                        self.started=True
                        self.events.append("TEST_START")
                elif self.acked and not match:
                    self.finish("MCU target/lease changed; host released",now)
                if self.steps is not None and self.acked:
                    stable=(row["mode"]=="HOLD" and row.get("error_mv") is not None
                            and abs(row["error_mv"])<=45) if self.expected else row["mode"]=="IDLE"
                    if not stable:
                        self.hold_since=None
                    elif self.hold_since is None:
                        self.hold_since=now
                    elif now-self.hold_since>=(9.2 if self.expected else 2.45):
                        if self.steps:
                            self.set_target(self.steps.popleft(),now)
                        else:
                            self.finish("Autotest completed; IDLE confirmed",now,done=True)
        row["remote_status"]=self.notice
        if self.test_state is not None:
            row["test_state"]=self.test_state
            row["test_source"]="opi"
        if self.events:
            row["event"]=row["event"]+self.events
            self.events=[]
        return row
