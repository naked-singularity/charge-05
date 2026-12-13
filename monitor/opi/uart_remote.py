"""OPI-side supervised test sequencer; MCU retains all safety limits."""
ARM, STOP = 27, 29
FIRST, LAST = 12000, 14500
KEEPALIVE, CLIENT_TIMEOUT, DATA_TIMEOUT = .30, 1.5, .75
STAGE_TIMEOUT, HOLD_SECONDS, IDLE_SECONDS = 65., 9.2, 2.5


def target_code(mv):
    if type(mv) is not int or (mv and not FIRST <= mv <= LAST) or mv % 100:
        raise ValueError("invalid target")
    return 0 if not mv else 1+(mv-FIRST)//100


def packet(code):
    if type(code) is not int or not (0 <= code <= ARM or code == STOP):
        raise ValueError("invalid command")
    return bytes((0xa6, code, code ^ 255))


class Remote:
    def __init__(self, send):
        self.send = send
        self.owner = self.last = self.stages = self.held = self.auto_state = None
        self.last_data = self.last_client = self.last_tx = float("-inf")
        self.phase, self.desired, self.index, self.since = "IDLE", 0, 0, 0.
        self.events, self.note = [], ""
        self.stop_deadline = 0.
        self.acked = False
        self.tx_count = self.tx_errors = 0
        self.last_code = None

    def fresh(self, now):
        r = self.last
        return (r is not None and now-self.last_data < DATA_TIMEOUT
                and r.get("remote_capable") and r.get("adc_calibrated")
                and not r["boot"] and r["fault"] == "NONE" and r.get("out_mv") is not None)

    def tx(self, code, now):
        self.tx_count += 1
        self.last_code = code
        if self.send(packet(code)) is False:
            self.tx_errors += 1
        self.last_tx = now

    def finish(self, reason, now, *, done=False, transmit=True):
        if self.auto_state == "RUNNING":
            self.auto_state = "DONE" if done else "FAILED"
            self.events.append("TEST_END")
        self.note = reason
        self.owner = self.stages = self.held = None
        self.desired = 0
        self.phase = "STOPPING" if transmit else "IDLE"
        self.stop_deadline = now + 1.
        if transmit:
            self.tx(STOP, now)

    def disconnect(self, owner, now):
        if owner is self.owner:
            self.finish("Controlling client disconnected", now)

    def command(self, owner, line, now):
        if line == b"PING":
            if self.owner is owner:
                self.last_client = now
            return
        if self.owner is not None and self.owner is not owner:
            self.note = "Rejected: another controller owns link"
            return
        if line == b"STOP":
            if self.fresh(now) or self.owner is owner:
                self.finish("Operator STOP", now)
            return
        parts = line.split(b" ")
        if len(parts)!=2 or parts[0] not in (b"SET", b"AUTO") or len(parts[1])!=5 or not parts[1].isdigit():
            return
        mv = int(parts[1])
        try:
            if not mv:
                raise ValueError()
            target_code(mv)
        except ValueError:
            self.note = "Rejected: invalid target"
            return
        if not self.fresh(now):
            self.note = "Rejected: MCU not ready / stale / incompatible"
            return
        if self.owner is owner and self.phase=="ACTIVE" and self.stages is None and parts[0]==b"SET":
            self.desired, self.last_client, self.last_tx = mv, now, float("-inf")
            self.since, self.acked = now, False
            self.note = f"Requested {mv} mV"
            return
        if self.phase!="IDLE" or self.last["target_mv"] or self.last["pwm_counts"] or self.last.get("remote_armed"):
            self.note = "Rejected: STOP and wait for passive IDLE first"
            return
        self.owner, self.last_client, self.phase, self.since = owner, now, "ARMING", now
        self.held, self.index, self.acked = None, 0, False
        self.stages = ([FIRST,0,FIRST,0,FIRST] + list(range(FIRST+100,mv+1,100)) + [0]
                       if parts[0]==b"AUTO" else None)
        self.desired = FIRST if self.stages is not None else mv
        self.auto_state = "RUNNING" if self.stages is not None else None
        if self.stages is not None:
            self.events.append("TEST_START")
        self.note = "Arming remote controller"
        self.tx(ARM, now)

    def poll(self, now):
        if self.phase=="STOPPING":
            if now>=self.stop_deadline:
                self.phase="IDLE"
                self.note += " | STOP not confirmed; verify output / local button"
            elif now-self.last_tx>=KEEPALIVE:
                self.tx(STOP,now)
        if self.owner is None:
            return
        if now-self.last_client>=CLIENT_TIMEOUT or not self.fresh(now):
            self.finish("Client or telemetry timeout",now)
            return
        if self.phase=="ARMING":
            if now-self.since>=2.:
                self.finish("ARM not acknowledged",now)
            elif now-self.last_tx>=KEEPALIVE:
                self.tx(ARM,now)
            return
        if not self.acked and now-self.since>=2.:
            self.finish("Target not acknowledged",now)
            return
        if self.stages is not None and now-self.since>=STAGE_TIMEOUT:
            self.finish("Stage timeout",now)
            return
        if now-self.last_tx>=KEEPALIVE:
            self.tx(target_code(self.desired),now)

    def observe(self,row,now):
        gap = now-self.last_data>=DATA_TIMEOUT
        self.last,self.last_data = row.copy(),now
        if self.phase=="STOPPING" and not row.get("remote_armed") and not row["target_mv"] and not row["pwm_counts"] and row["fault"]=="NONE" and not row["boot"]:
            self.phase="IDLE"
            self.note += " | PWM 0 confirmed"
        if self.owner is not None:
            if gap or row["boot"] or row["fault"]!="NONE" or row.get("seq_gap") or not row.get("remote_capable"):
                self.finish("MCU fault, reset or telemetry gap",now)
            elif any(x in row["event"] for x in ("TOUCH_SHORT","TOUCH_LONG")):
                self.finish("Local button took priority",now,transmit=self.phase=="ARMING")
            elif self.phase=="ARMING" and row.get("remote_armed"):
                self.phase,self.since,self.note="ACTIVE",now,"Remote armed"
                self.acked=False
                self.tx(target_code(self.desired),now)
            elif self.phase=="ACTIVE":
                if row["target_mv"]==self.desired:
                    self.acked=True
                if not row.get("remote_armed"):
                    self.finish("MCU lease ended",now,transmit=False)
                elif self.stages is not None:
                    if row["mode"]=="LIMIT":
                        self.finish("Actuator LIMIT",now)
                    else:
                        matches=(row["target_mv"]==self.desired and
                                 (row["mode"]=="HOLD" and row.get("error_mv") is not None and abs(row["error_mv"])<=45 if self.desired else
                                  row["mode"]=="IDLE" and row["pwm_counts"]==0))
                        if not matches:
                            self.held=None
                        elif self.held is None:
                            self.held=now
                        elif now-self.held >= (HOLD_SECONDS if self.desired else IDLE_SECONDS):
                            self.index+=1
                            if self.index==len(self.stages):
                                self.finish("Autotest complete",now,done=True)
                            else:
                                self.desired,self.held,self.since,self.acked=self.stages[self.index],None,now,False
                                self.note=f"Auto stage {self.index+1}/{len(self.stages)}: {self.desired} mV"
                                self.tx(target_code(self.desired),now)
        if row.get("remote_capable"):
            row["remote_host"],row["remote_note"]=self.phase,self.note
            row["remote_tx_count"],row["remote_tx_errors"],row["remote_last_code"]=self.tx_count,self.tx_errors,self.last_code
            if self.auto_state is not None:
                row["test_state"],row["test_source"]=self.auto_state,"opi"
                row["event"]=row["event"]+self.events
                self.events=[]
        return row
