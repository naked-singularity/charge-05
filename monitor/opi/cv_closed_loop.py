"""Bounded, opt-in CV-A2 connected-loop measurement sequencer.

This is NOT a hardware interlock. Physical protection remains mandatory.
Timing refers to bridge receipt; ADC windows are not oscilloscope samples.
"""
from statistics import median

NO_LOAD = "cv_closed_no_load"
LOAD = "cv_closed_load"
TRANSIENT = "cv_closed_transient"
LOADED_SETPOINT = "cv_closed_loaded_setpoint"
PASSIVE_LOAD = "cv_passive_load"
PASSIVE_TRANSIENT = "cv_passive_transient"
PASSIVE_KINDS = (PASSIVE_LOAD, PASSIVE_TRANSIENT)
NO_LOAD_STEPS = [(12000, 8.0), (11000, 8.0), (13000, 8.0), (12000, 8.0)]
# Single PWM0 load, including the intermediate 75% duty and final recovery.
LOAD_STEPS = [(0, 6.0), (20, 7.0), (50, 7.0), (75, 7.0), (100, 7.0), (0, 7.0)]
TRANSIENT_STEPS = [(0, 4.0), (50, 3.0), (0, 4.0), (50, 3.0), (0, 4.0), (100, 3.0), (0, 5.0)]
# (target mV, PWM duty %, duration s). Voltage changes occur while load remains on.
LOADED_SETPOINT_STEPS = [(12000, 0, 4.0), (12000, 50, 5.0), (11000, 50, 5.0), (12000, 50, 5.0), (12000, 0, 5.0)]
MAX_GAP_S = 0.5


def describe_step(values, target, start):
    """Descriptive statistics, no arbitrary pass/fail settling threshold."""
    if not values:
        return dict(frames=0, settled_after_s=None, conclusion="no valid frames")
    y = [x["psu_mv"] for x in values]
    low = [x["psu_min_mv"] for x in values]
    high = [x["psu_max_mv"] for x in values]
    t = [x["bridge_monotonic_s"] for x in values]
    tail = [x for x in values if x["bridge_monotonic_s"] >= t[-1]-2.0]
    tail_y = [x["psu_mv"] for x in tail]
    baseline = median(tail_y)
    # Post-hoc observed final-window envelope, not a specification or trip.
    a, b = min(tail_y), max(tail_y)
    settling = next((round(t[k]-start, 4) for k in range(len(y))
                     if all(a <= z <= b for z in y[k:])), None)
    # Sampled successive excursions only; does not infer unsampled waveform.
    deviations = [abs(z-baseline) for z in y]
    first_half = deviations[:max(1, len(y)//2)]
    second_half = deviations[len(y)//2:]
    trend = ("decreasing" if second_half and median(second_half)<median(first_half)
             else "increasing" if second_half and median(second_half)>median(first_half)
             else "unchanged")
    # Approximate sampled error exposure by left-hold integration. Receipt stamps
    # do not establish the physical crossing instant or bound unsampled spikes.
    positive_ms = negative_ms = positive_area = negative_area = 0.0
    for k in range(1,len(t)):
        dt = t[k]-t[k-1]
        if dt<=0:
            continue
        delta=y[k-1]-target
        if delta>0:
            positive_ms+=dt*1000
            positive_area+=delta*dt
        elif delta<0:
            negative_ms+=dt*1000
            negative_area-=delta*dt
    signs=[1 if v>baseline else -1 if v<baseline else 0 for v in y]
    nonzero=[s for s in signs if s]
    crossings=sum(x!=z for x,z in zip(nonzero,nonzero[1:]))
    tail_crossings=sum(x!=z for x,z in zip(
        [s for s in signs[len(signs)//2:] if s],
        [s for s in signs[len(signs)//2:] if s][1:]))
    other={}
    for key in ("vset_mv","neg_mv","cmd_mv","adj_mv","gate_mv","vdd_mv","acs_mv"):
        observed=[x[key] for x in values if isinstance(x.get(key),int)]
        if observed:
            tail_observed=[x[key] for x in tail if isinstance(x.get(key),int)]
            other[key]=dict(min=min(observed),max=max(observed),median=median(observed),
                            final_2s_median=median(tail_observed) if tail_observed else None,
                            final_2s_range=[min(tail_observed),max(tail_observed)]
                            if tail_observed else None)
    return dict(frames=len(values), target_mv=target, measured_median_mv=median(y),
                static_error_mv=median(y)-target if target else None,
                received_mean_min_mv=min(y), received_mean_max_mv=max(y),
                adc_window_min_mv=min(low), adc_window_max_mv=max(high),
                minimum_deviation_mv=min(y)-target if target else None,
                maximum_deviation_mv=max(y)-target if target else None,
                final_window_median_mv=baseline,
                final_window_range_mv=[a,b],
                settling_to_observed_final_envelope_s=settling,
                sampled_excursion_trend=trend,
                sampled_baseline_crossings=crossings,
                sampled_late_crossings=tail_crossings,
                sampled_sustained_oscillation_candidate=bool(
                    crossings>=4 and tail_crossings>=2 and trend!="decreasing"),
                oscillation_classification="heuristic only; quantization/aliasing possible; no pass threshold",
                sampled_positive_duration_ms=round(positive_ms,2),
                sampled_negative_duration_ms=round(negative_ms,2),
                sampled_positive_error_area_mV_s=round(positive_area,4),
                sampled_negative_error_area_mV_s=round(negative_area,4),
                observed_channels_mv=other,
                observed_duration_s=round(t[-1]-t[0], 4),
                earliest_frame_delay_s=round(t[0]-start, 4),
                max_interframe_gap_s=round(max([0]+[v-u for u,v in zip(t,t[1:])]), 4),
                raw_adc_window_min=min(x["psu_min_adc"] for x in values),
                raw_adc_window_max=max(x["psu_max_adc"] for x in values),
                raw_adc_mean_counts=round(sum(x["psu_adc"] for x in values)/len(values),3),
                evidence_limitation="ADC 64-conversion min/max per frame, blind between windows; timestamps are bridge receive times")


class ConnectedCVTrial:
    def __init__(self, kind, client, first, now, set_voltage, fixture=None):
        if kind not in (NO_LOAD, LOAD, TRANSIENT, LOADED_SETPOINT, *PASSIVE_KINDS):
            raise ValueError("unknown CV trial")
        self.kind, self.client, self.set_voltage, self.fixture = kind,client,set_voltage,fixture
        self.started = self.since = self.ping = self.last = now
        self.errors, self.gaps = first["diag_errors"], first["diag_discontinuities"]
        self.errors_final, self.gaps_final = self.errors, self.gaps
        self.previous_seq = first["seq"]
        self.steps = {NO_LOAD: NO_LOAD_STEPS, LOAD: LOAD_STEPS,
                      TRANSIENT: TRANSIENT_STEPS, LOADED_SETPOINT: LOADED_SETPOINT_STEPS,
                      PASSIVE_LOAD: LOAD_STEPS, PASSIVE_TRANSIENT: TRANSIENT_STEPS}[kind]
        self.index, self.samples = 0, []
        self.history, self.commands = [], []
        self.status, self.finished = "running", None
        self.j2_position = "OPEN (operator declaration; not electrically sensed)" if kind in PASSIVE_KINDS else "CLOSED (operator declaration; not electrically sensed)"
        self.announced_start = self.announced_end = False
        self.terminal_report = None
        self.ack_time = None
        self.overvoltage_since = None
        self.expected = 12000
        if kind==NO_LOAD:
            self.command_voltage(12000, now, "start")
        else:
            self.event(now,"baseline",target_mv=12000,assumed_echo=first.get("echo_mv"))
            self.ack_time=now

    def event(self, now, name, **kw):
        self.commands.append(dict(t_bridge_s=round(now,6), elapsed_s=round(now-self.started,6),
                                  event=name, **kw))

    def command_voltage(self, mv, now, why):
        self.event(now, "command_sent", command="CV", target_mv=mv, reason=why)
        try:
            ok = self.set_voltage(mv)
        except OSError:
            ok = False
        if not ok:
            self.finish("command write failed", now)
        return bool(ok)

    def finish(self, reason, now):
        if self.finished is not None:
            return
        self.status = reason
        self.finished = now
        self.event(now, "test_end", reason=reason)
        self.client = None
        if self.fixture is not None:
            try:
                self.fixture.set(0)
                self.event(now,"load_off_command",physical_off_confirmed=False)
            except (OSError,RuntimeError,ValueError) as exc:
                self.status = "fixture OFF failed: "+str(exc)
                self.event(now,"fixture_off_failure",error=str(exc))

    def ready_next(self, now):
        step = self.steps[self.index]
        if self.kind==NO_LOAD:
            return self.command_voltage(step[0],now,"step")
        if self.kind==LOADED_SETPOINT:
            target, value, _ = step
            if target != self.expected:
                self.expected = target
                if not self.command_voltage(target, now, "loaded step"):
                    return False
        else:
            value = step[0]
        try:
            self.fixture.set_virtual(value)
        except (OSError,RuntimeError,ValueError) as exc:
            self.finish("load command failed: "+str(exc),now)
            return False
        self.event(now,"load_command",duty_pct=value,physical_state_confirmed=False)
        return True

    def observe(self, row, now):
        if self.finished is not None:
            return
        seq_delta = (row["seq"]-self.previous_seq)%65536
        crc_delta = row.get("diag_errors", self.errors_final)-self.errors_final
        gap_delta = row.get("diag_discontinuities", self.gaps_final)-self.gaps_final
        bad = (not row.get("cv_isolated") or not row.get("cv_adc_capable")
               or row.get("diag_errors")!=self.errors
               or row.get("diag_discontinuities")!=self.gaps
               or seq_delta != 1 or now-self.last>MAX_GAP_S)
        if bad:
            self.errors_final=row.get("diag_errors",self.errors_final)
            self.gaps_final=row.get("diag_discontinuities",self.gaps_final)
            # Capture the first failing frame before aborting. Do not relax
            # CRC/sequence/heartbeat protection or infer physical load state.
            recent_load = next((event for event in reversed(self.commands)
                                if event["event"]=="load_command"), None)
            self.event(now, "telemetry_failure_diagnostic",
                       previous_seq=self.previous_seq, received_seq=row["seq"],
                       seq_delta=seq_delta, crc_errors_delta=crc_delta,
                       discontinuities_delta=gap_delta,
                       crc_errors_total=row.get("diag_errors"),
                       discontinuities_total=row.get("diag_discontinuities"),
                       interframe_gap_s=round(now-self.last, 6),
                       cv_isolated=row.get("cv_isolated"),
                       cv_adc_capable=row.get("cv_adc_capable"),
                       requested_load_pct=(recent_load or {}).get("duty_pct"),
                       seconds_since_load_command=(round(now-recent_load["t_bridge_s"], 6)
                                                   if recent_load else None),
                       reported_load_pct=row.get("load_pct"),
                       psu_mv=row.get("psu_mv"), psu_min_mv=row.get("psu_min_mv"),
                       psu_max_mv=row.get("psu_max_mv"),
                       vdd_mv=row.get("vdd_mv"),
                       note="bridge receive timing; not ADC aperture or proof of PWM conduction")
            self.finish("telemetry/CRC/sequence discontinuity",now)
            return
        self.errors_final=row.get("diag_errors",self.errors_final)
        self.gaps_final=row.get("diag_discontinuities",self.gaps_final)
        self.previous_seq, self.last = row["seq"], now
        if self.kind!=NO_LOAD and (self.fixture is None or self.fixture.failed or self.fixture.closed):
            self.finish("load fixture unavailable",now)
            return
        if row["echo_mv"] != self.expected:
            if now-self.since>2.0:
                self.finish("setpoint echo timeout or unexpected command",now)
            return
        if self.ack_time is None:
            self.ack_time=now
            self.event(now,"echo_confirmed",target_mv=self.expected,
                       firmware_echo_only=True,physical_response_confirmed=False)
        # Record isolated ADC-window peaks without treating one sample as a
        # sustained output excursion. Keep a sustained mean-voltage stop; this
        # is a diagnostic guard, not the PSU's independent OVP.
        if row["psu_max_mv"] >= 14700:
            self.event(now, "adc_window_peak", peak_mv=row["psu_max_mv"],
                       mean_mv=row["psu_mv"])
        if row["psu_mv"] >= 14700:
            if self.overvoltage_since is None:
                self.overvoltage_since = now
            elif now - self.overvoltage_since >= 0.5:
                self.finish("sustained 14.7 V mean-voltage guard", now)
                return
        else:
            self.overvoltage_since = None
        self.samples.append(dict(row))
        duration=self.steps[self.index][-1]
        if now-self.ack_time<duration:
            return
        result=describe_step(self.samples,self.expected,self.ack_time)
        result.update(index=self.index+1,load_duty_pct=0 if self.kind==NO_LOAD else (self.steps[self.index][1] if self.kind==LOADED_SETPOINT else self.steps[self.index][0]),
                      start_bridge_s=self.ack_time,end_bridge_s=now)
        self.history.append(result)
        self.event(now,"step_end",index=self.index+1)
        self.index+=1
        if self.index>=len(self.steps):
            self.finish("complete",now)
            return
        self.since=now
        self.ack_time=None
        self.samples=[]
        if self.kind==NO_LOAD:
            self.expected=self.steps[self.index][0]
        if not self.ready_next(now):
            return
        if self.kind in (LOAD, TRANSIENT, *PASSIVE_KINDS) or (self.kind==LOADED_SETPOINT and self.expected==self.steps[self.index-1][0]):
            # No voltage change: GPIO write timestamp starts the step.
            self.ack_time=now
            self.event(now,"echo_confirmed",target_mv=self.expected,firmware_echo_only=True)

    def poll(self, now):
        if self.finished is None and (now-self.last>MAX_GAP_S or now-self.ping>1.5):
            self.finish("telemetry/heartbeat timeout",now)

    def report(self, now):
        if self.terminal_report is not None:
            return self.terminal_report
        result=dict(kind=self.kind,run_id=self.started,status=self.status,
                    j2_position=self.j2_position,
                    j2_electrically_verified=False,
                    step=min(self.index+1,len(self.steps)),step_count=len(self.steps),
                    seconds=round(now-self.started,3),commands=self.commands,
                    steps=self.history,crc_errors_initial=self.errors,
                    crc_errors_final=self.errors_final,seq_gaps_initial=self.gaps,
                    seq_gaps_final=self.gaps_final,
                    physical_off_verified=False,psu_power_disconnected=False,
                    adc_continuous=False,oscilloscope_equivalent=False,
                    safety_assessment="NOT a substitute for independent physical cutoff/current limit")
        if self.kind==NO_LOAD and self.history:
            result["headroom_analysis"]=analyze_cv_headroom(self.history)
        if self.finished is not None:
            self.terminal_report=result
        return result



def analyze_cv_headroom(steps):
    """Explain tracking at commanded plateaus; never infer an actuator rail."""
    plateaus = []
    for step in steps:
        target = step.get("target_mv")
        measured = step.get("measured_median_mv")
        if not isinstance(target, (int, float)) or not isinstance(measured, (int, float)):
            continue
        channels = step.get("observed_channels_mv") or {}
        # CV-A2: R10=10k / R15=2.2k feeds VS_PA7 -> R23=10k
        # -> CV_POS. At steady state the AZ324 input bias causes negligible
        # R23 drop. This is an estimate, NOT an independent CV_POS ADC.
        def settled(name):
            item = channels.get(name) or {}
            value = item.get("final_2s_median")
            return value if isinstance(value, (int, float)) else None

        psu = step.get("final_window_median_mv")
        neg, vset, cmd, adj = (settled(key) for key in
                               ("neg_mv", "vset_mv", "cmd_mv", "adj_mv"))
        cv_pos = round(psu * 2.2 / 12.2, 2) if isinstance(psu, (int, float)) else None
        differential = round(cv_pos-neg, 2) if cv_pos is not None and neg is not None else None
        plateaus.append(dict(target_mv=target, measured_median_mv=measured,
                             tracking_error_mv=round(measured-target, 3),
                             observed_channels_mv=channels,
                             cv_pos_est_mv=cv_pos,
                             cv_input_diff_est_mv=differential,
                             cv_neg_minus_vset_mv=round(neg-vset, 2)
                             if neg is not None and vset is not None else None,
                             adj_minus_cmd_mv=round(adj-cmd, 2)
                             if adj is not None and cmd is not None else None,
                             cv_pos_est_source="CV-A2 nominal R10=10k/R15=2.2k, PSU settled median; not measured separately",
                             sample_count=step.get("frames"),
                             actuator_saturation_proven=False))
    upper = [p for p in plateaus if p["target_mv"] >= 13000]
    return dict(plateaus=plateaus,
                upper_setpoint_tracking_shortfall_mv=(
                    round(max(0, max(p["target_mv"]-p["measured_median_mv"]
                                     for p in upper)), 3) if upper else None),
                conclusion=("Setpoint shortfall is measured; actuator headroom "
                            "or saturation cannot be established from these channels alone."),
                physical_actuator_limit_verified=False,
                evidence="post-hoc sampled medians; no extra energized trial")
