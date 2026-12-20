"""OPI-side supervised test sequencer; MCU retains local safety limits."""
import time
from collections import deque
from statistics import median
from charge_profile import ChargeProfile, ProfileConfig
from load_fixture import OFF, A, B, BOTH, LOAD_DUTIES
from battery_receipt_feedback import (PASSIVE_A, PassiveFeedbackTest, ReceiptFeedback,
                                      MAX_GAP_MS, SETTLE_MS, virtual_envelope)
from battery_surrogate import BatterySurrogate
ARM, STOP, PROFILE = 27, 29, 30
FIRST, LAST = 12000, 14500
FIRST_V4 = 10000

def first_target(version):
    return FIRST_V4 if version == 4 else FIRST
KEEPALIVE, CLIENT_TIMEOUT, DATA_TIMEOUT = .30, 1.5, .75
STAGE_TIMEOUT, HOLD_SECONDS, IDLE_SECONDS = 65., 9.2, 2.5


def target_code(mv, version=3):
    if type(mv) is not int or (mv and not first_target(version) <= mv <= LAST) or mv % 100:
        raise ValueError("invalid target")
    return mv//100 if version == 4 else 0 if not mv else 1+(mv-FIRST)//100


def packet(code, version=3):
    if version == 4:
        if type(code) is not int or not (code in (0, ARM, STOP, PROFILE) or 100 <= code <= 145):
            raise ValueError("invalid command")
        code = {ARM: 240, STOP: 241, PROFILE: 242}.get(code, code)
        return bytes((0xa7, code, code ^ 255))
    if type(code) is not int or not (0 <= code <= ARM or code == STOP):
        raise ValueError("invalid command")
    return bytes((0xa6, code, code ^ 255))


# Diagnostic host guards, NOT independent hardware protection.
LOAD_MAX_MV, LOAD_MAX_MA = 14200, 10000
LOAD_MAX_POWER_MV_MA = 105_000_000  # 105 W, 1 mV*mA = 1 uW
LOAD_ON_MA, LOAD_OFF_MA, DEBOUNCE = 500, 300, .6
LOAD_WAIT, LOAD_SETTLE = 120., 65.


def load_current_valid(row):
    return (row.get("current_calibrated") is True
            and type(row.get("current_ma")) is int
            and type(row.get("current_adc_sum")) is int
            and 0 < row["current_adc_sum"] < 4092)


def load_guard(row):
    """Shared diagnostic envelope, including pre-ACK samples."""
    if not load_current_valid(row) or row.get("out_mv") is None:
        return "Invalid current/voltage measurement"
    i,v=row["current_ma"],row["out_mv"]
    if i>LOAD_MAX_MA or i < -LOAD_ON_MA:
        return f"Current limit: {i} mA"
    if v*i>LOAD_MAX_POWER_MV_MA:
        return f"Power limit: {v*i/1000000:.3f} W"
    if v>=14700 or (row.get("interval_max_mv") or 0)>=14700:
        return "Voltage excursion: stop load test"
    if row.get("remote_rx_error") or row.get("seq_gap") or row["mode"]=="LIMIT":
        return "UART error or actuator LIMIT"
    return None


def fixture_branch_current(row):
    """Use qualified mean for load-state decisions, not for fast guards.
    Legacy frames keep their historical behavior; invalid extended data
    never falls back to the short sample.
    """
    if row.get("current_acquisition") is not None:
        if (row.get("current_acquisition") != "mean128-10ms-v1"
                or row.get("current_mean_valid") is not True
                or type(row.get("current_mean_ma")) is not int):
            return None
        return row["current_mean_ma"]
    return row.get("current_ma")


def fixture_off_current(row):
    i = fixture_branch_current(row)
    return type(i) is int and abs(i) <= LOAD_OFF_MA


def fixture_mean_guard(row):
    if row.get("current_acquisition") is None:
        return None
    mean, peak = fixture_branch_current(row), row.get("current_peak_ma")
    if type(mean) is not int or type(peak) is not int:
        return "Invalid fixture mean/observed peak"
    for i in (mean, peak):
        if i>LOAD_MAX_MA or i < -LOAD_ON_MA or row["out_mv"]*i>LOAD_MAX_POWER_MV_MA:
            return "Fixture mean/observed peak current or power guard"
    return None


class LoadTest:
    """One physical load configuration; three attach/detach cycles per voltage."""
    def __init__(self, strips, ceiling, now):
        self.strips = strips
        self.voltages = [v for v in (12000,13000,13500,14200) if v <= ceiling]
        if self.voltages[-1] != ceiling:
            self.voltages.append(ceiling)
        self.index = self.cycle = self.target = 0
        self.enter("INIT_OFF",now)

    def enter(self,phase,now):
        self.phase,self.since=phase,now
        self.detect=self.held=self.remaining=None
        self.soak_started=None
        self.recovered=False

    def duration(self):
        if self.phase=="LOADED":
            if self.strips==2 and self.index==len(self.voltages)-1 and self.cycle==2:
                return 1200.
            return 30. if self.cycle==0 else 15.
        return 2.5 if self.phase=="FINAL_IDLE" else 15. if self.phase=="UNLOADED" else 2.

    def stable(self,condition,now,duration):
        if not condition:
            self.held=None
            self.remaining=duration
            return False
        if self.held is None:
            self.held=now
        self.remaining=max(0.,duration-(now-self.held))
        return self.remaining<=0.

    def detected(self,condition,now):
        if not condition:
            self.detect=None
            return False
        if self.detect is None:
            self.detect=now
        return now-self.detect>=DEBOUNCE

    def prompt(self):
        return {
            "INIT_OFF":"Disconnect all load; waiting for passive output",
            "BASELINE":"Keep load disconnected; acquiring HOLD",
            "CONNECT":f"Connect {self.strips} heating strip(s)",
            "LOADED":"Keep load connected; measuring HOLD",
            "DISCONNECT":"Disconnect load",
            "UNLOADED":"Keep load disconnected; measuring recovery",
            "FINAL_IDLE":"Keep load disconnected; returning to passive output",
        }[self.phase]

    def observe(self,row,now):
        """Return (new target or None, failure reason or None, completed)."""
        reason=load_guard(row)
        if reason:
            return None,reason,False
        i=row["current_ma"]
        off,on=abs(i)<=LOAD_OFF_MA,i>=LOAD_ON_MA
        hold=(row["target_mv"]==self.target and row["mode"]=="HOLD"
              and row.get("error_mv") is not None and abs(row["error_mv"])<=45)
        idle=row["target_mv"]==0 and row["pwm_counts"]==0 and row["mode"]=="IDLE"
        elapsed=now-self.since
        if self.phase in ("INIT_OFF","CONNECT","DISCONNECT"):
            if elapsed>=LOAD_WAIT:
                return None,"Load connection/disconnection timeout",False
            if self.phase=="INIT_OFF" and self.detected(off and idle,now):
                self.target=self.voltages[0]
                self.enter("BASELINE",now)
                return self.target,None,False
            if self.phase=="CONNECT" and self.detected(on,now):
                self.enter("LOADED",now)
            elif self.phase=="DISCONNECT" and self.detected(off,now):
                self.enter("UNLOADED",now)
        else:
            expected=on if self.phase=="LOADED" else off
            # Once connected, use the lower threshold to tolerate PTC heating.
            if self.phase=="LOADED":
                expected=i>LOAD_OFF_MA
            if self.detected(not expected,now):
                return None,"Unexpected load change",False
            good=expected and (idle if self.phase=="FINAL_IDLE" else hold)
            self.recovered |= good
            duration=self.duration()
            if (not self.recovered and elapsed>=LOAD_SETTLE) or elapsed>=LOAD_SETTLE+duration:
                return None,"Load-stage HOLD timeout",False
            stable=self.stable(good,now,duration)
            if duration==1200.:
                # Thermal dwell measures elapsed time with connected load after
                # first HOLD; brief recovery is recorded, not another 20 min.
                if good and self.soak_started is None:
                    self.soak_started=now
                if self.soak_started is not None:
                    self.remaining=max(0.,duration-(now-self.soak_started))
                    stable=(self.remaining<=0. and self.held is not None
                            and now-self.held>=15.)
                    if not good and elapsed>=LOAD_SETTLE+duration:
                        return None,"Thermal dwell did not settle",False
            if stable:
                if self.phase=="BASELINE":
                    self.enter("CONNECT",now)
                elif self.phase=="LOADED":
                    self.enter("DISCONNECT",now)
                elif self.phase=="FINAL_IDLE":
                    return None,None,True
                else:
                    self.cycle+=1
                    if self.cycle<3:
                        self.enter("CONNECT",now)
                    else:
                        self.cycle=0
                        self.index+=1
                        if self.index==len(self.voltages):
                            self.target=0
                            self.enter("FINAL_IDLE",now)
                        else:
                            self.target=self.voltages[self.index]
                            self.enter("BASELINE",now)
                        return self.target,None,False
        return None,None,False

    def fields(self):
        return dict(test_kind="load",load_strips=self.strips,load_stage=self.phase,
                    load_voltage_mv=self.target,load_cycle=min(self.cycle+1,3),
                    load_voltage_index=min(self.index+1,len(self.voltages)),
                    load_voltage_count=len(self.voltages),load_prompt=self.prompt(),
                    load_remaining_s=None if self.remaining is None else round(self.remaining,1))


class Remote:
    def __init__(self, send, profile_config=None, fixture=None):
        self.send = send
        self.profile_config = ProfileConfig.bench() if profile_config is None else profile_config
        self.owner = self.last = self.stages = self.held = self.auto_state = None
        self.last_data = self.last_client = self.last_tx = float("-inf")
        self.phase, self.desired, self.index, self.since = "IDLE", 0, 0, 0.
        self.events, self.note = [], ""
        self.stop_deadline = 0.
        self.acked = False
        self.tx_count = self.tx_errors = 0
        self.last_code = None
        self.load = None
        self.test_kind = None
        self.load_fields = {}
        self.load_tx_start = 0
        self.version = 3
        self.profile = False
        self.profile_engine = None
        self.ping_count = 0
        self.timeout_detail = None
        self.fixture = fixture
        self.fixture_auto = False
        self.profile_mean_required = False
        self.fixture_owner = None
        self.fixture_deadline = self.fixture_ping = 0.
        self.fixture_note = ''
        self.fixture_taper_since = None
        # Dedicated passive acquisition test; no MCU ARM/SET.
        self.pwm_scan = None
        self.pwm_scan_fields = {}
        self.feedback_config = PASSIVE_A
        self.feedback_test = None
        self.feedback_owner = None
        self.feedback_ping = 0.
        self.feedback_fields = {}
        self.zero_samples = deque(maxlen=128)
        self.current_zero_ma = None
        self.zero_note = ''
        self.virtual = None
        self.virtual_fields = {}

    def virtual_readiness(self, now):
        r = self.last
        if not self.fixture_ready() or not self.fixture.single or getattr(self.fixture.pwm, 'hz', None) != 500:
            return 'Requires single-load PA5 PWM0 at 500 Hz'
        if not self.fresh(now) or now-self.last_data >= MAX_GAP_MS/1000:
            return 'Waiting for fresh calibrated telemetry'
        if not r.get('profile_external') or not r.get('profile_capable') or r.get('wire_version') != 4:
            return 'Requires compatible external-profile firmware'
        if (self.phase != 'IDLE' or self.owner is not None or self.auto_state == 'RUNNING'
                or self.fixture_owner is not None or self.fixture.mask != OFF or self.fixture.duty
                or not self.virtual_passive(r)):
            return 'Requires passive IDLE and load OFF'
        # No assumed actuator data; measured bounds are mandatory in the start command.
        if (not ReceiptFeedback.compatible(r)
                or not fixture_off_current(r) or not 8000 <= r['out_mv'] <= 10300):
            return 'Requires valid mean128 and low-voltage OFF readings'
        return load_guard(r) or fixture_mean_guard(r)

    @staticmethod
    def virtual_passive(r):
        return (r['mode'] == 'IDLE' and r.get('remote_armed') is False
                and not r['target_mv'] and not r['pwm_counts'])

    def start_virtual(self, owner, line, now):
        reason = self.virtual_readiness(now)
        if reason:
            self.note = 'Virtual battery rejected: '+reason
            return
        parts = line.split()
        try:
            if (len(parts) != 3 or not all(1 <= len(x) <= 5 and x.isdigit() for x in parts[1:])):
                raise ValueError('supply measured full-on mean and qualified peak bound (mA)')
            envelope = virtual_envelope(int(parts[1]),int(parts[2]))
            control = ReceiptFeedback(envelope,round(now*1000),model=BatterySurrogate())
            if not control.valid_receipt(self.last) or self.last['current_ma'] > envelope.peak_bound_ma:
                raise ValueError('initial telemetry outside supplied envelope')
        except ValueError as exc:
            self.note = 'Virtual battery rejected: '+str(exc)
            return
        self.virtual = dict(control=control,stage='ZERO',started=now,since=now,
                            previous_target=0,tracking_seen=False,stable=None,off_observed=False)
        self.profile_engine = ChargeProfile(ProfileConfig.bench(),bench=True)
        self.owner,self.last_client,self.version,self.profile = owner,now,4,True
        self.load_tx_start,self.ping_count,self.timeout_detail = self.tx_errors,0,None
        self.desired,self.acked = 0,False
        self.test_kind,self.auto_state,self.events = 'virtual_battery','RUNNING',['TEST_START']
        self.note = 'Virtual battery: checking OFF-current baseline'
        self.virtual_fields = {}

    def virtual_snapshot(self):
        run = self.virtual
        control = run['control']
        e = control.envelope
        return dict(**control.fields(),virtual_stage=run['stage'],
                    virtual_charge_stage=self.profile_engine.state,virtual_charge_reason=self.profile_engine.reason,
                    virtual_off_observed=run['off_observed'],virtual_tracking_seen=run['tracking_seen'],
                    feedback_receipt_ms=control.last_ms,feedback_prior_duty=run.get('prior_duty'),
                    feedback_prior_command_age_ms=run.get('prior_age_ms'),
                    feedback_requested_duty=control.duty,feedback_settled=control.settled,
                    feedback_full_on_ma=e.full_on_ma,feedback_peak_bound_ma=e.peak_bound_ma,
                    feedback_max_duty=e.max_duty,feedback_min_mv=e.min_mv,feedback_max_mv=e.max_mv)

    def finish_virtual(self, reason, now, *, done=False):
        if not done:
            self.virtual['control'].stop(reason)
        self.virtual_fields = self.virtual_snapshot()
        self.virtual = None
        self.finish(reason,now,done=done,transmit=not done)
        if not self.fixture_ready():
            self.note += ' | Fixture unavailable: verify physical cutoff'

    def poll_virtual(self, now):
        run = self.virtual
        control = run['control']
        control.poll(round(now*1000))
        stage = run['stage']
        if control.fault or now-self.last_client >= CLIENT_TIMEOUT or self.tx_errors != self.load_tx_start:
            self.finish_virtual(control.fault or ('Virtual battery: client timeout' if now-self.last_client >= CLIENT_TIMEOUT
                                                  else 'Virtual battery: UART write failed'),now)
        elif now-run['started'] >= 375 or (stage in ('ARM','FINAL_OFF') and now-run['since'] >= 2):
            self.finish_virtual('Virtual battery: timeout in '+stage,now)
        elif stage == 'CHARGE' and not self.acked and now-run['since'] >= 2:
            self.finish_virtual('Virtual battery: target not acknowledged',now)
        elif stage != 'ZERO' and now-self.last_tx >= KEEPALIVE:
            self.tx(ARM if stage == 'ARM' else STOP if stage == 'FINAL_OFF'
                    else target_code(self.desired,self.version),now)

    def observe_virtual(self, r, now):
        run = self.virtual
        control,stage = run['control'],run['stage']
        try:
            if now-self.last_client >= CLIENT_TIMEOUT or self.tx_errors != self.load_tx_start:
                raise ValueError('client lease expired or UART write failed')
            if not self.fixture_ready() or not self.fresh(now) or not r.get('profile_external') or not r.get('profile_capable'):
                raise ValueError('fixture or supervisor capability lost')
            if any(x in r['event'] for x in ('TOUCH_SHORT','TOUCH_LONG')):
                raise ValueError('local button took priority')
            reason = load_guard(r) or fixture_mean_guard(r)
            if reason or r['current_ma'] > control.envelope.peak_bound_ma:
                raise ValueError(reason or 'short-current sample exceeds supplied bound')
            passive = self.virtual_passive(r)
            if stage == 'ZERO' and not passive:
                raise ValueError('controller left passive IDLE during baseline')
            if stage == 'ARM' and (r['target_mv'] or r['pwm_counts']):
                raise ValueError('unexpected target while arming')
            expected = r['target_mv'] == self.desired or (not self.acked and r['target_mv'] == run['previous_target'])
            if stage == 'CHARGE' and (not r.get('remote_armed') or not expected):
                raise ValueError('MCU lease ended or unexpected target')
            if stage == 'FINAL_OFF' and (r['target_mv'] not in (0,self.desired)
                    or not r.get('remote_armed') and not passive):
                raise ValueError('unexpected controller state after STOP')
            enabled = stage == 'CHARGE' and (r['target_mv'] == self.desired or self.profile_engine.state == 'FLOAT')
            previous_duty = control.duty
            t = round(now*1000)
            run.update(prior_duty=previous_duty,prior_age_ms=t-control.changed_ms)
            duty = control.update(r,t,enable=enabled)
            if control.fault:
                raise ValueError(control.fault)
            if duty != self.fixture.duty:
                self.fixture.set_virtual(duty)
            if stage == 'ZERO' and control.offset_ma is not None:
                run.update(stage='ARM',since=now)
                self.phase,self.note = 'ARMING','Virtual battery: arming controller'
                self.tx(ARM,now)
            elif stage == 'ARM' and r.get('remote_armed'):
                self.desired = self.profile_engine.start(r['out_mv'],t)
                if self.profile_engine.state != 'BULK':
                    raise ValueError('expected Bulk from passive startup')
                run.update(stage='CHARGE',since=now)
                self.phase = 'ACTIVE'
                self.tx(target_code(self.desired,self.version),now)
            elif stage == 'CHARGE':
                engine = self.profile_engine
                self.acked |= r['target_mv'] == self.desired
                tracking = (control.settled and previous_duty > 0 and duty > 0 and control.target_ma > 0
                            and 0 < control.mean_ma and abs(control.mean_ma-control.target_ma) <= 75)
                if tracking and control.target_ma > engine.config.tail_ma and control.mean_ma > engine.config.tail_ma:
                    run['tracking_seen'] = True
                old_state = engine.state
                target = engine.observe(r,t,self.acked,bench_measured_mean_ma=control.mean_ma,
                                        tail_allowed=tracking and run['tracking_seen']
                                        and control.target_ma <= engine.config.tail_ma)
                if engine.reason == 'ABS_TIMEOUT' or old_state == 'FLOAT' and engine.state != 'FLOAT':
                    raise ValueError('absorption timed out without a qualified model-driven tail')
                if engine.state != old_state:
                    r['event'].append('CHARGE_STATE')
                if target != self.desired:
                    run.update(previous_target=self.desired,since=now)
                    self.desired,self.acked = target,False
                    self.tx(target_code(target,self.version),now)
                self.note = f'Virtual battery: {engine.state} | request {control.target_ma} mA | mean {control.mean_ma} mA | {duty}% | {control.status}'
                if (engine.state == 'FLOAT' and engine.reason == 'ABS_TAIL' and self.acked
                        and r['mode'] == 'HOLD' and r['target_mv'] == target
                        and abs(r['out_mv']-target) <= engine.config.band_mv
                        and duty == 0 and control.settled and control.target_ma == 0):
                    if run['stable'] is None:
                        run['stable'] = now
                    elif now-run['stable'] >= HOLD_SECONDS:
                        run.update(stage='FINAL_OFF',since=now,stable=None)
                        self.phase,self.note = 'STOPPING','Virtual battery: verifying passive OFF after STOP'
                        self.tx(STOP,now)
                else:
                    run['stable'] = None
            elif stage == 'FINAL_OFF':
                if passive and self.fixture.mask == OFF and not duty and abs(control.mean_ma) <= 75:
                    if run['stable'] is None:
                        run['stable'] = now
                    elif now-run['stable'] >= SETTLE_MS/1000:
                        run['off_observed'] = True
                        self.finish_virtual('ABS_TAIL; Float held and passive OFF observed in telemetry',now,done=True)
                else:
                    run['stable'] = None
        except (OSError,RuntimeError,ValueError) as exc:
            self.finish_virtual('Virtual battery: '+str(exc),now)

    def zero_ready(self, now):
        return bool(self.zero_samples and now-self.zero_samples[-1][0]<MAX_GAP_MS/1000
                    and self.zero_samples[-1][0]-self.zero_samples[0][0]>=2
                    and self.fixture_ready() and self.fixture.single
                    and self.fixture.mask==OFF and self.fixture.duty==0
                    and self.phase=='IDLE' and self.owner is None
                    and self.fixture_owner is None and self.auto_state!='RUNNING')

    def observe_zero(self, row, now):
        mean=row.get('current_mean_ma')
        if row.get('boot'):
            self.current_zero_ma=None
            self.zero_note='Current zero cleared by MCU boot'
        if (not self.fixture_ready() or not self.fixture.single or self.fixture.mask!=OFF
                or self.fixture.duty!=0 or self.phase!='IDLE' or self.auto_state=='RUNNING'
                or self.owner is not None or self.fixture_owner is not None
                or not self.fresh(now) or row.get('mode')!='IDLE'
                or row.get('remote_armed') or row.get('target_mv') or row.get('pwm_counts')
                or row.get('seq_gap')!=0 or row.get('remote_rx_error')
                or row.get('current_acquisition')!='mean128-10ms-v1'
                or row.get('current_mean_valid') is not True or row.get('current_calibrated') is not True
                or type(mean) is not int or abs(mean)>LOAD_OFF_MA):
            self.zero_samples.clear()
            return
        if self.zero_samples and not 0 < now-self.zero_samples[-1][0]<MAX_GAP_MS/1000:
            self.zero_samples.clear()
        self.zero_samples.append((now,mean))
        while len(self.zero_samples)>1 and self.zero_samples[1][0]<=now-2:
            self.zero_samples.popleft()
        values=[v for _,v in self.zero_samples]
        if max(values)-min(values)>50:
            self.zero_samples.clear()

    def feedback_ready(self, now):
        r = self.last
        if (self.feedback_test is not None or not self.pwm_scan_ready(now)
                or self.fixture.duty != 0 or not 0 <= now-self.last_data < MAX_GAP_MS/1000):
            return False
        # Fixed known A-channel envelope; no legacy or diagnostic fallback.
        test = PassiveFeedbackTest(self.feedback_config, round(now*1000))
        return (test.control.valid_receipt(r)
                and abs(r["current_mean_ma"]) <= 150
                and r["current_ma"] <= self.feedback_config.peak_bound_ma)

    def start_feedback(self, owner, now):
        if not self.feedback_ready(now):
            self.note = "Rejected: passive feedback requires 8.6-9.0 V, fresh mean128, both channels OFF, 500 Hz"
            return
        self.feedback_test = PassiveFeedbackTest(self.feedback_config, round(now*1000))
        self.feedback_owner, self.feedback_ping = owner, now
        self.feedback_fields = self.feedback_test.fields()
        self.test_kind, self.auto_state = "feedback", "RUNNING"
        self.events = ["TEST_START"]
        self.note = "Passive mean feedback: verifying unloaded zero"
        self.fixture_note = self.note

    def finish_feedback(self, reason, now, *, done=False):
        test = self.feedback_test
        if test is None:
            return
        if not done:
            test.control.stop(reason)
        self.feedback_test = self.feedback_owner = None
        self.fixture_off()
        if not self.fixture_ready() or self.fixture.mask != OFF or self.fixture.duty != 0:
            reason = "Feedback: final GPIO OFF failed; use physical cutoff"
            done = False
            test.control.stop(reason)
        self.feedback_fields.update(test.fields(), feedback_done=done)
        self.auto_state = "DONE" if done else "FAILED"
        self.events.append("TEST_END")
        self.note = reason
        self.fixture_note = reason

    def feedback_guard(self, row, now):
        if (not self.fixture_ready() or self.fixture.pwm is None
                or getattr(self.fixture.pwm, "hz", None) != 500
                or not self.fresh(now) or self.owner is not None
                or self.phase != "IDLE" or self.fixture_owner is not None
                or row.get("remote_armed") or row["target_mv"] or row["pwm_counts"]
                or row["mode"] != "IDLE"
                or any(x in row["event"] for x in ("TOUCH_SHORT","TOUCH_LONG"))):
            return "Feedback lost passive mode, owner or fixture"
        reason = self.fixture_manual_guard(row, self.fixture.mask or A)
        if reason:
            return reason
        e = self.feedback_config
        if row["current_ma"] > e.peak_bound_ma:
            return "Feedback short current exceeded 4 A test bound"
        return None

    def observe_feedback(self, row, now):
        test = self.feedback_test
        reason = self.feedback_guard(row, now)
        if reason:
            self.finish_feedback(reason, now)
            return
        mask = A if self.feedback_config.channel == "A" else B
        previous = test.control.duty
        if self.fixture.mask != (mask if previous else OFF) or self.fixture.duty != previous:
            self.finish_feedback("Feedback command mismatch", now)
            return
        receipt_ms = round(now*1000)
        age_ms = receipt_ms-test.control.changed_ms
        duty = test.observe(row, receipt_ms)
        if test.control.fault:
            self.finish_feedback(test.control.fault, now)
            return
        began_ns = time.monotonic_ns()
        try:
            self.fixture.set(mask if duty else OFF, duty)
        except (OSError, RuntimeError, ValueError) as exc:
            self.finish_feedback("Feedback GPIO failure: "+str(exc), now)
            return
        elapsed_us = (time.monotonic_ns()-began_ns)//1000
        self.feedback_fields = dict(test.fields(),
            feedback_receipt_ms=receipt_ms, feedback_prior_duty=previous,
            feedback_prior_command_age_ms=age_ms, feedback_requested_duty=duty,
            feedback_apply_us=elapsed_us, feedback_settled=test.control.settled)
        self.note = "Passive feedback: "+test.control.status
        self.fixture_note = self.note
        if test.done:
            self.finish_feedback("Passive feedback complete; settled OFF observed", now, done=True)

    def pwm_scan_ready(self, now):
        r = self.last
        return bool(self.fixture_ready() and self.fixture.pwm is not None
                    and not self.fixture.single
                    and getattr(self.fixture.pwm, 'hz', None) == 500
                    and self.phase == 'IDLE' and self.owner is None
                    and self.fixture_owner is None and not self.fixture_auto
                    and self.pwm_scan is None and self.feedback_test is None and self.fixture.mask == OFF
                    and r and r.get('wire_version') in (4, 6)
                    and self.fixture_fresh(now) and r.get('adc_calibrated')
                    and (not r.get('current_acquisition') or r.get('current_mean_valid'))
                    and not r.get('remote_armed') and not r['target_mv'] and not r['pwm_counts']
                    and r['mode'] == 'IDLE' and fixture_off_current(r)
                    and not self.fixture_manual_guard(r, A))

    def start_pwm_scan(self, owner, now):
        if not self.pwm_scan_ready(now):
            self.note = 'Rejected: PWM scan needs passive calibrated v4/v6, OFF, 500 Hz'
            return
        # Short supervised load steps; 5s OFF between every ON. Repeated
        # 50/100% quantify drift. Low duties explore tail/dead-zone, not
        # new operating power: one channel only at passive output.
        steps = [(OFF, 0, 5)]
        for mask in (A, B):
            for duty in (100, 75, 50, 25, 10, 5, 1, 50, 100):
                steps.extend(((mask, duty, 10), (OFF, 0, 5)))
        self.pwm_scan = dict(owner=owner, ping=now, steps=steps, index=0,
                             deadline=now+steps[0][2], version=self.last['wire_version'])
        self.pwm_scan_fields = {}
        self.test_kind, self.auto_state = 'pwm', 'RUNNING'
        self.events = ['TEST_START']
        self.note = 'Passive PWM acquisition test'
        self.update_pwm_scan_fields(now)

    def update_pwm_scan_fields(self, now):
        scan = self.pwm_scan
        if scan is None:
            return
        mask, duty, duration = scan['steps'][scan['index']]
        self.pwm_scan_fields = dict(pwm_test_index=scan['index']+1,
            pwm_test_count=len(scan['steps']), pwm_test_mask=mask,
            pwm_test_duty=duty, pwm_test_duration_s=duration,
            pwm_test_remaining_s=round(max(0,scan['deadline']-now),3))
        self.fixture_note = (f"PWM scan {scan['index']+1}/{len(scan['steps'])}: "
                             f"{ {OFF:'OFF', A:'A', B:'B'}[mask]} {duty}%")

    def finish_pwm_scan(self, reason, now, done=False):
        if self.pwm_scan is None:
            return
        self.update_pwm_scan_fields(now)
        self.pwm_scan = None
        self.fixture_off()
        # A GPIO error is never a successful completion.
        if done and (not self.fixture_ready() or self.fixture.mask != OFF):
            reason='PWM scan: final GPIO OFF failed'
            done=False
        self.auto_state = 'DONE' if done else 'FAILED'
        self.events.append('TEST_END')
        self.note = reason if not done else 'PWM acquisition test complete; loads OFF'
        self.fixture_note = self.note

    def pwm_scan_guard(self, row, now):
        scan = self.pwm_scan
        if scan is None:
            return None
        if (not self.fixture_ready() or self.fixture.pwm is None
                or getattr(self.fixture.pwm,'hz',None)!=500
                or not self.fixture_fresh(now)
                or row.get('wire_version') != scan['version']
                or row.get('remote_armed') or row['target_mv'] or row['pwm_counts']
                or row['mode']!='IDLE'
                or any(x in row['event'] for x in ('TOUCH_SHORT','TOUCH_LONG'))):
            return 'PWM scan: lost passive mode, telemetry or fixture'
        reason=self.fixture_manual_guard(row, self.fixture.mask or A)
        if reason:
            return reason
        if row.get('current_acquisition'):
            if not row.get('current_mean_valid'):
                return 'PWM scan: invalid mean window'
            for i in (row['current_mean_ma'],row['current_peak_ma']):
                if i>LOAD_MAX_MA or i < -LOAD_ON_MA or row['out_mv']*i>LOAD_MAX_POWER_MV_MA:
                    return 'PWM scan: mean/observed peak current or power guard'
        return None

    def poll_pwm_scan(self, now):
        scan = self.pwm_scan
        if scan is None:
            return
        if now-scan['ping']>=CLIENT_TIMEOUT:
            self.finish_pwm_scan('PWM scan: client timeout',now)
            return
        reason=self.pwm_scan_guard(self.last,now)
        if reason:
            self.finish_pwm_scan(reason,now)
            return
        if now>=scan['deadline']:
            index=scan['index']+1
            if index==len(scan['steps']):
                if not fixture_off_current(self.last):
                    self.finish_pwm_scan('PWM scan: final OFF current not qualified',now)
                else:
                    self.finish_pwm_scan('PWM scan complete',now,done=True)
                return
            mask,duty,duration=scan['steps'][index]
            if mask and (self.fixture.mask!=OFF or not fixture_off_current(self.last)):
                self.finish_pwm_scan('PWM scan: OFF current not qualified',now)
                return
            try:
                self.fixture.set(mask,duty)
            except (OSError,RuntimeError,ValueError) as exc:
                self.finish_pwm_scan('PWM scan GPIO failure: '+str(exc),now)
                return
            scan['index'],scan['deadline']=index,now+duration
            self.events.append('PWM_TEST_STAGE')
        self.update_pwm_scan_fields(now)

    def fixture_ready(self):
        return self.fixture is not None and not self.fixture.failed and not self.fixture.closed

    def fixture_off(self):
        self.fixture_owner = None
        self.fixture_taper_since = None
        if self.fixture_ready():
            try:
                self.fixture.set(OFF)
            except (OSError, RuntimeError) as exc:
                self.fixture_note = 'GPIO failure: '+str(exc)

    def fixture_target_limit(self, mask):
        return LAST if self.fixture.single else 12000 if mask == BOTH else LOAD_MAX_MV

    def fixture_manual_guard(self, row, mask):
        # Manual loads may coexist with leased SET from the same client.
        # The legacy independently switched A+B fixture retains its ceiling.
        reason = load_guard(row) or fixture_mean_guard(row)
        if reason:
            return reason
        if row.get('adc_diagnostic'):
            frequencies = (100,500,1000) if row.get('wire_version')==7 else (500,)
            if (not row.get('adc_diag_valid') or mask == BOTH
                    or row.get('remote_armed') or row['target_mv'] or row['pwm_counts']
                    or self.fixture.pwm is None or getattr(self.fixture.pwm,'hz',None) not in frequencies):
                return 'Diagnostic requires valid passive single-channel supported PWM frequency'
            for i in (row['adc_diag_mean_ma'],row['adc_diag_min_ma'],row['adc_diag_max_ma']):
                if i>LOAD_MAX_MA or i < -LOAD_ON_MA or row['out_mv']*i>LOAD_MAX_POWER_MV_MA:
                    return 'Diagnostic current/power guard'
        hi = row.get('interval_max_mv')
        passive = not row.get('remote_armed') and not row['target_mv'] and not row['pwm_counts']
        ceiling = 10300 if passive else self.fixture_target_limit(mask)+300
        if (type(hi) is not int or not 8000 <= row['out_mv'] <= ceiling or hi > ceiling
                or row['target_mv'] > self.fixture_target_limit(mask)):
            return 'Fixture voltage ceiling'
        return None

    def fixture_manual(self, owner, line, now):
        if line in (b'FIXTURE OFF', b'FIXTURE LOAD 0 0'):
            if self.fixture_auto:
                self.finish('Operator fixture OFF', now)
            else:
                self.fixture_off()
                if self.fixture_ready():
                    self.fixture_note = 'Manual OFF'
            return
        if (not self.fixture_ready() or self.fixture_auto or self.profile
                or self.stages is not None or self.load is not None
                or self.phase not in ('IDLE','ACTIVE')
                or (self.owner is not None and self.owner is not owner)
                or (self.fixture_owner is not None and self.fixture_owner is not owner)):
            self.fixture_note = 'Rejected: GPIO unavailable or controller busy'
            return
        parts = line.split()
        channels = {b'LOAD': BOTH} if self.fixture.single else {b'A':A,b'B':B,b'BOTH':BOTH}
        if self.fixture.single and len(parts) != 4:
            self.fixture_note = 'Rejected: use FIXTURE LOAD <duty> <seconds>'
            return
        if len(parts) not in (2,3,4) or parts[1] not in channels:
            self.fixture_note = 'Rejected: invalid fixture command'
            return
        mask=channels[parts[1]]
        allowed = LOAD_DUTIES[1:] if self.fixture.single else (25,50,75,100)
        duty=100 if len(parts)==2 else next((d for d in allowed if parts[2]==str(d).encode()),0)
        seconds=10 if len(parts)<4 else int(parts[3]) if parts[3].isdigit() and len(parts[3])<=5 else -1
        r=self.last
        if (not duty or not 0<=seconds<=86400 or (duty!=100 and self.fixture.pwm is None)
                or not self.fixture_fresh(now) or self.fixture_manual_guard(r,mask)
                or (r.get('adc_diagnostic') and not 1<=seconds<=10)
                or (self.owner is not None and (not self.acked or self.desired > self.fixture_target_limit(mask)))
                or (self.owner is None and (r.get('remote_armed') or r['target_mv'] or r['pwm_counts']))
                or (self.fixture.mask==OFF and not fixture_off_current(r))):
            self.fixture_note = 'Rejected: fixture voltage/current/lease or duration'
            return
        try:
            self.fixture.set(mask,duty)
        except (OSError,RuntimeError,ValueError) as exc:
            self.fixture_note = 'GPIO failure: '+str(exc)
            return
        self.fixture_owner,self.fixture_ping=owner,now
        self.zero_samples.clear()
        self.fixture_deadline=now+seconds if seconds else float('inf')
        self.fixture_note=f'Manual {parts[1].decode()} {duty}% / {str(seconds)+" s" if seconds else "until OFF"}'

    def fresh(self, now):
        r = self.last
        return (r is not None and now-self.last_data < DATA_TIMEOUT
                and r.get("remote_capable") and r.get("adc_calibrated")
                and not r["boot"] and r["fault"] == "NONE" and r.get("out_mv") is not None)

    def fixture_fresh(self, now):
        r=self.last
        return self.fresh(now) or bool(r and r.get('adc_diagnostic')
                and r.get('adc_diag_valid') and r.get('adc_calibrated')
                and not r['boot'] and r['fault']=='NONE'
                and r.get('out_mv') is not None and not r.get('seq_gap')
                and now-self.last_data<DATA_TIMEOUT)

    def tx(self, code, now):
        self.tx_count += 1
        self.last_code = code
        if self.send(packet(code,self.version)) is False:
            self.tx_errors += 1
        self.last_tx = now

    def finish(self, reason, now, *, done=False, transmit=True):
        self.fixture_off()
        self.fixture_auto = False
        self.profile_mean_required = False
        if self.auto_state == "RUNNING":
            self.auto_state = "DONE" if done else "FAILED"
            self.events.append("TEST_END")
        self.note = reason
        if self.load is not None:
            self.load_fields=self.load.fields()
            self.load_fields["load_prompt"]="Disconnect load safely; verify passive output"
            self.load=None
        self.owner = self.stages = self.held = None
        self.desired = 0
        self.profile = False
        self.profile_engine = None
        self.phase = "STOPPING" if transmit else "IDLE"
        self.stop_deadline = now + 1.
        if transmit:
            self.tx(STOP, now)

    def disconnect(self, owner, now):
        if self.virtual is not None and owner is self.owner:
            self.finish_virtual('Virtual battery: client disconnected',now)
            return
        if self.feedback_test is not None and owner is self.feedback_owner:
            self.finish_feedback('Feedback: client disconnected',now)
        if self.pwm_scan is not None and owner is self.pwm_scan['owner']:
            self.finish_pwm_scan('PWM scan: client disconnected',now)
        if owner is self.fixture_owner:
            self.fixture_off()
            self.fixture_note = 'Manual client disconnected'
        if owner is self.owner:
            self.finish("Controlling client disconnected", now)

    def command(self, owner, line, now):
        if self.virtual is not None:
            if line == b'PING' and owner is self.owner:
                self.last_client = now
                self.ping_count += 1
            elif line in (b'STOP',b'FIXTURE OFF'):
                self.finish_virtual('Virtual battery: operator STOP',now)
            return
        if self.feedback_test is not None:
            if line == b'PING' and owner is self.feedback_owner:
                self.feedback_ping = now
            elif line in (b'STOP', b'FIXTURE OFF'):
                self.finish_feedback('Operator STOP', now)
            return
        if line == b'FEEDBACKTEST':
            self.start_feedback(owner, now)
            return
        if self.pwm_scan is not None:
            if line == b"PING" and self.pwm_scan['owner'] is owner:
                self.pwm_scan['ping']=now
            elif line in (b"STOP",b"FIXTURE OFF"):
                self.finish_pwm_scan('Operator STOP',now)
            return
        if line == b"PWMTEST":
            self.start_pwm_scan(owner,now)
            return
        if line.split(maxsplit=1)[:1] == [b'VBATTEST']:
            self.start_virtual(owner,line,now)
            return
        if line == b'ZERO CURRENT':
            if self.zero_ready(now):
                self.current_zero_ma=round(median(v for _,v in self.zero_samples))
                self.zero_note=f'Current display zero: {self.current_zero_ma:+d} mA (raw guards unchanged)'
            else:
                self.zero_note='Zero rejected: requires at least 2 s of stable, fresh passive OFF readings'
            return
        if line == b"PING":
            if self.fixture_owner is owner:
                self.fixture_ping = now
            if self.owner is owner:
                self.last_client = now
                self.ping_count += 1
            return
        if line.startswith(b"FIXTURE "):
            self.fixture_manual(owner, line, now)
            return
        if line == b"STOP":
            self.fixture_off()
        elif self.fixture_owner is not None and (self.fixture_owner is not owner or not line.startswith(b"SET ")):
            self.note = "Rejected: switch fixture OFF before other tests"
            return
        if self.owner is not None and self.owner is not owner:
            if line == b"STOP" and self.fixture_auto:
                self.finish("Emergency fixture STOP", now)
                return
            self.note = "Rejected: another controller owns link"
            return
        if line == b"STOP":
            if self.fresh(now) or self.owner is owner:
                if self.owner is None:
                    self.version = self.last.get("wire_version",3)
                self.finish("Operator STOP", now)
            return
        fixture_auto = line == b"PROFILE GPIO"
        if fixture_auto and self.fixture_ready() and self.fixture.single:
            self.note = 'Rejected: Profile GPIO requires independent physical loads'
            return
        is_profile = line == b"PROFILE" or fixture_auto
        parts = b"SET 14200".split() if is_profile else line.split(b" ")
        is_load=len(parts)==3 and parts[0]==b"LOAD" and parts[2] in (b"1",b"2")
        if not is_load and (len(parts)!=2 or parts[0] not in (b"SET",b"AUTO")):
            return
        if len(parts[1])!=5 or not parts[1].isdigit():
            return
        mv=int(parts[1])
        if self.fixture_owner is not None and mv>self.fixture_target_limit(self.fixture.mask):
            self.note='Rejected: target exceeds manual fixture ceiling'
            return
        if is_load and (mv<FIRST or mv>LOAD_MAX_MV or not self.last or not load_current_valid(self.last)):
            self.note="Rejected: load ceiling/current measurement"
            return
        try:
            if not mv:
                raise ValueError()
            target_code(mv,self.last.get("wire_version",3) if self.last else 3)
        except ValueError:
            self.note = "Rejected: invalid target"
            return
        if not self.fresh(now) or (is_profile and (self.last.get("wire_version")!=4 or not self.last.get("profile_capable") or not load_current_valid(self.last))):
            self.note = "Rejected: MCU not ready / stale / incompatible"
            return
        if self.profile and self.owner is owner:
            self.note = "Rejected: STOP profile first"
            return
        if not is_profile and self.owner is owner and self.phase=="ACTIVE" and self.stages is None and self.load is None and parts[0]==b"SET":
            self.desired, self.last_client, self.last_tx = mv, now, float("-inf")
            self.since, self.acked = now, False
            self.note = f"Requested {mv} mV"
            return
        if self.phase!="IDLE" or self.last["target_mv"] or self.last["pwm_counts"] or self.last.get("remote_armed"):
            self.note = "Rejected: STOP and wait for passive IDLE first"
            return
        if is_profile and self.last.get("profile_external"):
            off = fixture_off_current(self.last) if fixture_auto else abs(self.last["current_ma"])<=LOAD_OFF_MA
            if not off:
                self.note = "Rejected: Profile requires qualified OFF current"
                return
        if fixture_auto and (not self.fixture_ready() or not self.last.get('profile_external')
                             or not self.profile_config.tail_ma or self.fixture.mask != OFF
                             or self.fixture.duty != 0 or fixture_mean_guard(self.last)):
            self.note = "Rejected: automatic fixture requires GPIO OFF, qualified current and adaptive external profile"
            return
        self.fixture_auto = fixture_auto
        self.profile_mean_required = fixture_auto and self.last.get("current_acquisition") is not None
        self.owner, self.last_client, self.phase, self.since = owner, now, "ARMING", now
        self.ping_count = 0
        self.timeout_detail = None
        self.held, self.index, self.acked = None, 0, False
        self.version = self.last.get("wire_version",3)
        self.profile = is_profile
        self.profile_engine = ChargeProfile(self.profile_config, bench=True, guided_start=True, fixture_start=fixture_auto) if is_profile and self.last.get('profile_external') else None
        first = first_target(self.version)
        self.stages = ([first,0,first,0,first] + list(range(first+100,mv+1,100)) + [0]
                       if parts[0]==b"AUTO" else None)
        self.load=LoadTest(int(parts[2]),mv,now) if is_load else None
        self.load_fields={}
        self.load_tx_start=self.tx_errors
        self.pwm_scan_fields={}
        self.test_kind="load" if is_load else "voltage" if self.stages is not None else "profile" if is_profile else None
        self.desired=0 if is_load else first if self.stages is not None else mv
        self.auto_state="RUNNING" if self.stages is not None or is_load or is_profile else None
        if self.auto_state=="RUNNING":
            self.events.append("TEST_START")
        self.note = "Arming remote controller"
        self.tx(ARM, now)

    def poll(self, now):
        if self.virtual is not None:
            self.poll_virtual(now)
            return
        if self.feedback_test is not None:
            test = self.feedback_test
            if now-self.feedback_ping>=CLIENT_TIMEOUT:
                self.finish_feedback('Feedback: client timeout',now)
            else:
                test.control.poll(round(now*1000))
                reason = test.control.fault or self.feedback_guard(self.last,now)
                if reason:
                    self.finish_feedback(reason,now)
            return
        if self.pwm_scan is not None:
            self.poll_pwm_scan(now)
            return
        if self.fixture_owner is not None and (now >= self.fixture_deadline
                or now-self.fixture_ping >= CLIENT_TIMEOUT or not self.fixture_fresh(now)):
            expired=now >= self.fixture_deadline
            self.fixture_off()
            self.fixture_note = 'Manual timer complete: OFF' if expired else 'Manual telemetry/client lost: OFF'
        if self.phase=="STOPPING":
            if now>=self.stop_deadline:
                self.phase="IDLE"
                self.note += " | STOP not confirmed; verify output / local button"
            elif now-self.last_tx>=KEEPALIVE:
                self.tx(STOP,now)
        if self.owner is None:
            return
        if self.profile_engine is not None and self.tx_errors!=self.load_tx_start:
            self.finish('UART write failed during profile',now)
            return
        if self.load is not None and self.tx_errors!=self.load_tx_start:
            self.finish("UART write failed during load test",now)
            return
        if now-self.last_client>=CLIENT_TIMEOUT or not self.fresh(now):
            self.timeout_detail = {
                "client_age_s": round(now-self.last_client,3),
                "telemetry_age_s": round(now-self.last_data,3),
                "ping_count": self.ping_count,
            }
            reason = ("Client PING timeout" if now-self.last_client>=CLIENT_TIMEOUT
                      else "MCU telemetry timeout" if now-self.last_data>=DATA_TIMEOUT
                      else "MCU telemetry not ready")
            self.finish(reason,now)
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
            self.tx(PROFILE if self.profile and self.profile_engine is None else target_code(self.desired,self.version),now)

    def observe(self,row,now):
        gap = now-self.last_data>=DATA_TIMEOUT
        self.last,self.last_data = row.copy(),now
        self.observe_zero(row,now)
        virtual_frame = self.virtual is not None
        if virtual_frame:
            self.observe_virtual(row,now)
        if self.feedback_test is not None:
            if gap:
                self.finish_feedback('Feedback: telemetry gap',now)
            else:
                self.observe_feedback(row,now)
        if self.pwm_scan is not None:
            reason = 'PWM scan: telemetry gap' if gap else self.pwm_scan_guard(row,now)
            if reason:
                self.finish_pwm_scan(reason,now)
        if self.fixture_owner is not None and (gap or not self.fixture_fresh(now)
                or self.fixture_manual_guard(row,self.fixture.mask)
                or (self.owner is None and (row.get('remote_armed') or row['target_mv'] or row['pwm_counts']))
                or any(x in row['event'] for x in ('TOUCH_SHORT','TOUCH_LONG'))):
            self.fixture_off()
            self.fixture_note = 'Manual fixture guard: OFF'
        if not virtual_frame and self.phase=="STOPPING" and not row.get("remote_armed") and not row["target_mv"] and not row["pwm_counts"] and row["fault"]=="NONE" and not row["boot"]:
            self.phase="IDLE"
            self.note += " | PWM 0 confirmed"
        if self.owner is not None and not virtual_frame:
            if gap or row.get("wire_version",3)!=self.version or row["boot"] or row["fault"]!="NONE" or row.get("seq_gap") or not row.get("remote_capable"):
                self.finish("MCU fault, reset or telemetry gap",now)
            elif any(x in row["event"] for x in ("TOUCH_SHORT","TOUCH_LONG")):
                self.finish("Local button took priority",now,transmit=self.phase=="ARMING")
            elif self.phase=="ARMING" and row.get("remote_armed"):
                self.phase,self.since,self.note="ACTIVE",now,"Remote armed"
                self.acked=False
                if self.profile_engine is not None:
                    reason=load_guard(row)
                    if self.fixture_auto:
                        reason = reason or fixture_mean_guard(row)
                        if self.profile_mean_required and row.get("current_acquisition")!="mean128-10ms-v1":
                            reason = reason or "Profile GPIO: mean acquisition lost"
                    off = fixture_off_current(row) if self.fixture_auto else abs(row["current_ma"])<=LOAD_OFF_MA
                    if not reason and self.profile_engine.guided_start and not off:
                        reason="Profile START: unexpected current with loads OFF"
                    if reason or not row.get("profile_external"):
                        self.finish(reason or "Supervisor capability lost",now)
                    else:
                        try:
                            self.desired=self.profile_engine.start(row["out_mv"],round(now*1000))
                        except ValueError as exc:
                            self.finish(str(exc),now)
                        else:
                            self.tx(target_code(self.desired,self.version),now)
                else:
                    self.tx(PROFILE if self.profile else target_code(self.desired,self.version),now)
            elif self.phase=="ACTIVE":
                if (row.get("charge_state") in ("BULK", "ABSORPTION", "FLOAT") if self.profile and self.profile_engine is None else row["target_mv"]==self.desired):
                    self.acked=True
                if not row.get("remote_armed"):
                    self.finish("MCU lease ended",now,transmit=False)
                elif self.load is None and (row.get("limiting_capable") or self.fixture_auto) and (reason:=load_guard(row)):
                    self.finish(reason,now)
                elif self.fixture_auto and (self.profile_mean_required and row.get("current_acquisition")!="mean128-10ms-v1"):
                    self.finish("Profile GPIO: mean acquisition lost",now)
                elif self.fixture_auto and (reason:=fixture_mean_guard(row)):
                    self.finish(reason,now)
                elif self.profile_engine is not None:
                    if not row.get("profile_external") or (self.acked and row["target_mv"]!=self.desired):
                        self.finish("Supervisor capability/target mismatch",now)
                    else:
                        old_state=self.profile_engine.state
                        try:
                            target=self.profile_engine.observe(row,round(now*1000),
                                                               self.acked and row["target_mv"]==self.desired,
                                                               tail_allowed=not self.fixture_auto or self.fixture.mask==OFF)
                        except ValueError as exc:
                            self.finish(str(exc),now)
                        else:
                            if self.fixture_auto:
                                engine = self.profile_engine
                                if old_state == 'FLOAT' and engine.state == 'BULK':
                                    self.finish('Fixture cycle complete; restart explicitly for new Bulk', now, done=True)
                                else:
                                    mask = ({'UNLOADED':OFF,'ONE':A,'TWO':BOTH,'SHED':A}[engine.start_phase]
                                            if engine.state == 'START' else A if engine.state == 'BULK'
                                            or (engine.state == 'ABSORPTION' and engine.qualified_ms < engine.config.abs_min_ms)
                                            else OFF)
                                    duty = 100
                                    if engine.state == 'ABSORPTION' and engine.qualified_ms >= engine.config.abs_min_ms and self.fixture.pwm is not None:
                                        if self.fixture_taper_since is None:
                                            self.fixture_taper_since = now
                                        elapsed = now-self.fixture_taper_since
                                        duty = 75 if elapsed < 2 else 50 if elapsed < 4 else 25 if elapsed < 6 else 0
                                        mask = A if duty else OFF
                                    try:
                                        # No new channel may be enabled outside the qualified 10 V START.
                                        if mask & ~self.fixture.mask and (engine.state != 'START'
                                                or not self.acked or row['interval_max_mv'] > 10100
                                                or row['interval_min_mv'] < 9900):
                                            raise RuntimeError('unsafe fixture enable')
                                        self.fixture.set(mask, duty)
                                    except (OSError, RuntimeError) as exc:
                                        self.finish('Fixture failure: '+str(exc), now)
                            if self.profile_engine is not None:
                                if self.profile_engine.state!=old_state:
                                    row["event"].append("CHARGE_STATE")
                                if target!=self.desired:
                                    self.desired,self.since,self.acked=target,now,False
                                    self.tx(target_code(target,self.version),now)
                                self.note="Supervisor "+self.profile_engine.state
                elif self.profile and (not row.get("profile_capable") or row.get("charge_state")=="INHIBIT" or (self.acked and row.get("charge_state") not in ("BULK","ABSORPTION","FLOAT"))):
                    self.finish("Profile inhibited or ended",now)
                elif self.load is not None:
                    # Guard even before target acknowledgment; never wait out
                    # an invalid or excessive current while sending keepalives.
                    reason=load_guard(row)
                    if reason:
                        self.finish(reason,now)
                    elif self.acked:
                        old_stage=self.load.phase
                        target,reason,done=self.load.observe(row,now)
                        if self.load.phase!=old_stage:
                            self.events.append("LOAD_"+self.load.phase)
                        if reason or done:
                            self.finish(reason or "Load autotest complete",now,done=done)
                        else:
                            self.note=self.load.prompt()
                            if target is not None:
                                self.desired,self.since,self.acked=target,now,False
                                self.tx(target_code(target,self.version),now)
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
                                self.tx(PROFILE if self.profile and self.profile_engine is None else target_code(self.desired,self.version),now)
        if row.get("remote_capable"):
            row["load_test_capable"]=True
            row["remote_host"],row["remote_note"]=self.phase,self.note
            row["remote_profile"]=self.profile
            if self.profile_engine is not None:
                row.update(self.profile_engine.fields())
            if self.test_kind is not None:
                row["test_kind"]=self.test_kind
            if self.load is not None:
                row.update(self.load.fields())
            elif self.load_fields:
                row.update(self.load_fields)
            row["remote_tx_count"],row["remote_tx_errors"],row["remote_last_code"]=self.tx_count,self.tx_errors,self.last_code
            row["remote_ping_count"]=self.ping_count
            row["remote_client_age_s"]=round(now-self.last_client,3) if self.owner is not None else None
            row["remote_timeout_detail"]=self.timeout_detail
        if self.test_kind=='feedback':
            row.update(self.feedback_fields)
            row['test_kind']='feedback'
            row['remote_note']=self.note
        if self.test_kind=='pwm':
            row.update(self.pwm_scan_fields)
            row['test_kind']='pwm'
            row['remote_note']=self.note
        if self.test_kind=='virtual_battery':
            row.update(self.virtual_snapshot() if self.virtual is not None else self.virtual_fields)
            row['test_kind']='virtual_battery'
            row['remote_note']=self.note
        if self.auto_state is not None and (row.get('remote_capable') or self.test_kind in ('pwm','virtual_battery')):
            row["test_state"],row["test_source"]=self.auto_state,"opi"
            row["event"]=row["event"]+self.events
            self.events=[]
        row['pwm_test_capable']=self.pwm_scan_ready(now)
        row['feedback_test_capable']=self.feedback_ready(now)
        virtual_reason = self.virtual_readiness(now)
        row['virtual_battery_capable'] = virtual_reason is None
        row['virtual_battery_readiness'] = virtual_reason
        row['current_zero_ready']=self.zero_ready(now)
        row['current_zero_ma']=self.current_zero_ma
        row['current_zero_note']=self.zero_note
        row['current_mean_zeroed_ma']=(row['current_mean_ma']-self.current_zero_ma
            if self.current_zero_ma is not None and row.get('current_mean_valid') is True
            and row.get('current_calibrated') is True
            and type(row.get('current_mean_ma')) is int else None)
        return self.fixture_fields(row)

    def fixture_fields(self, row):
        row['fixture_capable'] = self.fixture_ready()
        row['fixture_single'] = self.fixture_ready() and self.fixture.single
        row['fixture_manual_target_max_mv'] = LAST if row['fixture_single'] else None
        row['fixture_mask'] = self.fixture.mask if self.fixture_ready() else None
        row['fixture_pwm'] = self.fixture_ready() and self.fixture.pwm is not None
        row['fixture_duty'] = self.fixture.duty if self.fixture_ready() else None
        row['fixture_hz'] = getattr(self.fixture.pwm,'hz',None) if row['fixture_pwm'] else None
        row['fixture_manual'] = self.fixture_owner is not None
        row['fixture_auto'] = self.fixture_auto
        row['fixture_note'] = self.fixture_note
        return row
