import unittest
import tempfile
import zipfile
from pathlib import Path
from uart_remote import Remote, LoadTest, packet, ARM, STOP, PROFILE, target_code, load_guard
from report_zip import export_session, snapshot_session


def row(target=0, armed=False, mode="IDLE", **kw):
    r=dict(remote_capable=True, remote_armed=armed, adc_calibrated=True,
           boot=False, fault="NONE", seq_gap=0, event=[], target_mv=target,
           pwm_counts=100 if target else 0, mode=mode,
           out_mv=target if target else 9920, error_mv=0 if target else None)
    r.update(kw)
    return r


class RemoteTest(unittest.TestCase):
    def setUp(self):
        self.sent=[]
        self.r=Remote(self.sent.append)
        self.a=object()
        self.r.observe(row(),0)

    def test_external_profile_uses_only_bounded_set_and_stops_on_gap(self):
        from charge_profile import ChargeProfile, ProfileConfig
        r=self.r
        def sample(target=0,armed=False,mv=8933,ma=0,**kw):
            opts=dict(wire_version=4,limiting_capable=True,profile_capable=True,
                      profile_external=True,charge_state="OFF",current_calibrated=True,
                      current_adc_sum=2048+round(ma*83.75/1000),current_ma=ma,
                      out_mv=mv,interval_min_mv=mv,interval_max_mv=mv)
            opts.update(kw)
            return row(target,armed,"HOLD" if target else "IDLE",**opts)
        r.observe(sample(),.1)
        r.command(self.a,b"PROFILE",.1)
        self.assertEqual(self.sent[-1],packet(ARM,4))
        self.assertTrue(r.profile_engine.bench)
        self.assertEqual(r.profile_engine.config.tail_ma,500)
        r.profile_engine=ChargeProfile(ProfileConfig(bulk_ms=300,abs_valid_ms=300,
                                                      abs_wall_ms=800,rebulk_ms=300))
        out=r.observe(sample(armed=True),.2)
        self.assertEqual(out["charge_state"],"BULK")
        self.assertEqual(self.sent[-1],packet(142,4))
        for n in range(3,12):
            now=n/10
            r.command(self.a,b"PING",now)
            out=r.observe(sample(r.desired,True,r.desired,1000),now)
            r.poll(now)
        self.assertEqual(out["charge_state"],"FLOAT")
        self.assertEqual(r.desired,13600)
        self.assertIn(packet(136,4),self.sent)
        self.assertNotIn(packet(PROFILE,4),self.sent)
        r.command(self.a,b"SET 12000",1.2)
        self.assertEqual(r.desired,13600)
        r.observe(sample(13600,True,13600,1000),1.5)
        self.assertEqual(r.phase,"STOPPING")
        self.assertEqual(self.sent[-1],packet(STOP,4))
        self.assertIsNone(r.profile_engine)
        self.assertIn("timing gap",r.note)

    def test_guided_profile_uses_low_voltage_until_two_strips_detected(self):
        r=self.r
        def sample(target=0,armed=False,mv=8933,ma=0):
            return row(target,armed,"HOLD" if target else "IDLE",wire_version=4,
                       profile_external=True,profile_capable=True,limiting_capable=True,
                       current_calibrated=True,current_ma=ma,
                       current_adc_sum=2048+round(ma*83.75/1000),
                       out_mv=mv,interval_min_mv=mv,interval_max_mv=mv)
        r.observe(sample(ma=4900),.1)
        r.command(self.a,b"PROFILE",.1)
        self.assertEqual(r.phase,"IDLE")
        self.assertEqual(self.sent,[])
        r.observe(sample(),.2)
        r.command(self.a,b"PROFILE",.2)
        r.observe(sample(armed=True),.3)
        self.assertEqual(r.desired,10000)
        for n in range(4,44):
            now=n/10
            ma=0 if n<16 else 2800 if n<28 else 5600
            r.command(self.a,b"PING",now)
            out=r.observe(sample(r.desired,True,r.desired,ma),now)
            r.poll(now)
        self.assertEqual(r.desired,14200)
        self.assertEqual(out["charge_state"],"BULK")
        self.assertIn(packet(100,4),self.sent)
        self.assertIn(packet(142,4),self.sent)

    def test_external_profile_refuses_bad_samples_and_disconnects(self):
        r=self.r
        opts=dict(wire_version=4,limiting_capable=True,profile_external=True,
                  profile_capable=True,charge_state="OFF",current_calibrated=True,
                  current_adc_sum=2048,current_ma=0,out_mv=8933,
                  interval_min_mv=8933,interval_max_mv=8933)
        r.observe(row(**opts),.1)
        r.command(self.a,b"PROFILE",.1)
        r.observe(row(armed=True,**opts),.2)
        self.assertEqual(self.sent[-1],packet(100,4))
        opts.update(out_mv=10000,current_ma=1000,current_adc_sum=2132,
                    interval_min_mv=None,interval_max_mv=10000)
        r.observe(row(10000,True,"HOLD",**opts),.3)
        self.assertEqual(r.phase,"STOPPING")
        self.assertIn("invalid profile",r.note)
        opts.update(out_mv=8933,current_ma=0,current_adc_sum=2048,
                    interval_min_mv=8933,interval_max_mv=8933)
        r.observe(row(**opts),.4)
        r.command(self.a,b"PROFILE",.4)
        r.observe(row(armed=True,**opts),.5)
        r.disconnect(self.a,.6)
        self.assertEqual(self.sent[-1],packet(STOP,4))
        self.assertIsNone(r.profile_engine)

    def test_explicit_profile_keepalive_and_limit_guard(self):
        r=self.r
        r.command(self.a,b"PROFILE",0)  # old firmware must not arm
        self.assertEqual(self.sent,[])
        def sample(target=0,armed=False,mode="IDLE",state="OFF",ma=0,**extra):
            return row(target,armed,mode,wire_version=4,profile_capable=True,
                       limiting_capable=True,charge_state=state,current_calibrated=True,
                       current_adc_sum=2048+round(ma*83.75/1000),current_ma=ma,**extra)
        r.observe(sample(),.1)
        r.command(self.a,b"PROFILE",.1)
        self.assertEqual(self.sent[-1],packet(ARM,4))
        r.observe(sample(armed=True),.2)
        self.assertEqual(self.sent[-1],packet(PROFILE,4))
        r.observe(sample(14200,True,"CP","BULK",6000,out_mv=12500),.3)
        self.assertTrue(r.acked)
        self.assertEqual(r.phase,"ACTIVE")
        r.command(self.a,b"SET 12000",.4)
        self.assertTrue(r.profile)
        r.command(self.a,b"PING",.5)
        r.poll(.6)
        self.assertEqual(self.sent[-1],packet(PROFILE,4))
        r.observe(sample(13600,True,"HOLD","FLOAT",1000),.7)
        self.assertTrue(r.acked)
        r.observe(sample(13600,True,"CP","FLOAT",9000),.8)
        self.assertEqual(r.phase,"STOPPING")
        self.assertEqual(self.sent[-1],packet(STOP,4))
        self.assertIn("Power limit",r.note)

    def test_manual_cc_cp_not_actuator_fault(self):
        r=self.r
        opts=dict(wire_version=4,limiting_capable=True,current_calibrated=True,
                  current_adc_sum=2048,current_ma=0)
        r.observe(row(**opts),.1)
        r.command(self.a,b"SET 14000",.1)
        r.observe(row(armed=True,**opts),.2)
        opts.update(current_adc_sum=2630,current_ma=6950)
        r.observe(row(14000,True,"CP",out_mv=12800,**opts),.3)
        self.assertEqual(r.phase,"ACTIVE")
        r.observe(row(14000,True,"LIMIT",out_mv=8933,**opts),.4)
        self.assertEqual(r.phase,"STOPPING")

    def test_distinct_timeouts_and_ping_diagnostics(self):
        r=self.r
        r.observe(row(wire_version=4),.1)
        r.command(self.a,b"AUTO 14500",.1)
        r.observe(row(armed=True,wire_version=4),.2)
        for n in range(1,11):
            now=.2+n*.1
            r.observe(row(10000,True,"ADJUST",wire_version=4),now)
            r.command(self.a,b"PING",now)
            r.poll(now)
        self.assertEqual(r.ping_count,10)
        self.assertEqual(r.phase,"ACTIVE")
        r.observe(row(10000,True,"ADJUST",wire_version=4),2.8)
        # A gap is independently caught by observe; use a new controller
        # for continuous telemetry with no client heartbeat.
        r=Remote(self.sent.append)
        r.observe(row(wire_version=4),0)
        r.command(self.a,b"AUTO 14500",0)
        r.observe(row(armed=True,wire_version=4),.1)
        for n in range(2,17):
            now=n*.1
            r.observe(row(10000,True,"ADJUST",wire_version=4),now)
            r.poll(now)
        self.assertEqual(r.note,"Client PING timeout")
        self.assertEqual(r.timeout_detail["ping_count"],0)
        self.assertGreaterEqual(r.timeout_detail["client_age_s"],1.5)
        self.assertLess(r.timeout_detail["telemetry_age_s"],.75)
        self.assertEqual(self.sent[-1],packet(STOP,4))
        r=Remote(self.sent.append)
        r.observe(row(wire_version=4),0)
        r.command(self.a,b"AUTO 14500",0)
        r.observe(row(armed=True,wire_version=4),.1)
        r.command(self.a,b"PING",.9)
        r.poll(.9)
        self.assertEqual(r.note,"MCU telemetry timeout")
        self.assertEqual(r.timeout_detail["ping_count"],1)

    def test_v4_range_and_version_isolation(self):
        r=self.r
        r.observe(row(wire_version=4),.1)
        for line in (b"SET 09900",b"SET 10001",b"SET 14600",b"LOAD 10000 1"):
            r.command(self.a,line,.1)
        self.assertEqual(self.sent,[])
        r.command(self.a,b"AUTO 14500",.1)
        self.assertEqual(self.sent[-1],bytes((0xa7,240,15)))
        self.assertEqual(r.stages,[10000,0,10000,0]+list(range(10000,14501,100))+[0])
        r.observe(row(armed=True,wire_version=4),.2)
        self.assertEqual(self.sent[-1],bytes((0xa7,100,155)))
        r.observe(row(10000,True,"HOLD",wire_version=3),.3)
        self.assertEqual(r.auto_state,"FAILED")
        self.assertEqual(self.sent[-1],bytes((0xa7,241,14)))
        self.assertIsNone(r.owner)
        for mv in range(10000,14501,100):
            self.assertEqual(packet(target_code(mv,4),4),bytes((0xa7,mv//100,(mv//100)^255)))
    def test_command_and_owner(self):
        r=self.r
        r.command(self.a,b"SET 14500",0)
        self.assertEqual(self.sent[-1],packet(ARM))
        r.observe(row(armed=True),.1)
        self.assertEqual(self.sent[-1],packet(26))
        r.command(object(),b"STOP",.2)
        self.assertEqual(self.sent[-1],packet(26))
        r.observe(row(14500,True,"HOLD"),.3)
        r.command(self.a,b"SET 13000",.4)
        r.poll(.4)
        self.assertEqual(self.sent[-1],packet(11))
        r.disconnect(self.a,.5)
        self.assertEqual(self.sent[-1],packet(STOP))
        self.assertIsNone(r.owner)
        r.observe(row(),.6)
        r.poll(.7)
        self.assertEqual(self.sent[-1],packet(STOP))

    def test_local_button_and_stale(self):
        r=self.r
        r.command(self.a,b"SET 12000",0)
        r.observe(row(armed=True),.1)
        r.observe(row(event=["TOUCH_LONG"]),.2)
        self.assertIsNone(r.owner)
        r.poll(.8)
        self.assertEqual(self.sent[-1],packet(1))
        r.observe(row(),.9)
        r.command(self.a,b"SET 12000",.9)
        r.observe(row(armed=True),1)
        r.poll(2)
        self.assertEqual(self.sent[-1],packet(STOP))

    def test_auto_sequence(self):
        r=self.r
        r.command(self.a,b"AUTO 12100",0)
        start=r.observe(row(armed=True),.1)
        self.assertIn("TEST_START",start["event"])
        self.assertEqual(start["test_source"],"opi")
        stages=[12000,0,12000,0,12000,12100,0]
        now=.1
        for target in stages:
            self.assertEqual(self.sent[-1],packet(target_code(target)))
            duration=10 if target else 3
            for _ in range(duration*5):
                now+=.2
                r.command(self.a,b"PING",now)
                last=r.observe(row(target,True,"HOLD" if target else "IDLE"),now)
                if r.desired!=target or r.phase=="STOPPING":
                    break
                r.poll(now)
        self.assertEqual(last["test_state"],"DONE")
        self.assertIn("TEST_END",last["event"])
        self.assertEqual(self.sent[-1],packet(STOP))

    def test_reject_invalid_and_legacy(self):
        r=self.r
        for line in (b"SET 15000",b"SET 11900",b"SET 12001",b"SET 00000",b"\xa6\x01\xfe",b"AUTO 20000"):
            r.command(self.a,line,0)
        self.assertEqual(self.sent,[])
        r.observe(row(remote_capable=False),.1)
        r.command(self.a,b"SET 12000",.2)
        self.assertEqual(self.sent,[])
        r.observe(row(),.3)
        r.command(self.a,b"AUTO 14500",.4)
        r.observe(row(armed=True),.5)
        end=r.observe(row(12000,True,"LIMIT"),.6)
        self.assertEqual(end["test_state"],"FAILED")
        self.assertEqual(self.sent[-1],packet(STOP))

    def test_write_failure_and_rearm_after_stop(self):
        r=self.r
        r.send=lambda packet: False
        r.command(self.a,b"SET 12000",0)
        out=r.observe(row(),.1)
        self.assertEqual((out["remote_tx_count"],out["remote_tx_errors"],out["remote_last_code"]),(1,1,ARM))
        r.command(self.a,b"STOP",.2)
        r.observe(row(),.3)
        self.assertEqual(r.phase,"IDLE")
        r.send=self.sent.append
        r.command(self.a,b"SET 12000",.4)
        self.assertEqual(self.sent[-1],packet(ARM))
        r.observe(row(armed=True),.5)
        self.assertEqual(self.sent[-1],packet(1))
        r.observe(row(12000,True,"HOLD"),.6)
        r.command(self.a,b"STOP",.7)
        r.observe(row(),.8)
        r.command(self.a,b"SET 13000",.9)
        self.assertEqual(self.sent[-1],packet(ARM))
    def test_stop_confirmation(self):
        r=self.r
        r.command(self.a,b"SET 12000",0)
        r.observe(row(armed=True),.1)
        r.observe(row(12000,True,"HOLD"),.2)
        r.command(self.a,b"STOP",.3)
        r.observe(row(0,False,"IDLE",pwm_counts=10),.4)
        self.assertEqual(r.phase,"STOPPING")
        r.poll(1.4)
        self.assertIn("STOP not confirmed",r.note)
        r.observe(row(),1.5)
        r.command(self.a,b"SET 12000",1.6)
        r.observe(row(armed=True),1.7)
        r.command(self.a,b"STOP",1.8)
        r.observe(row(),1.9)
        self.assertEqual(r.phase,"IDLE")
        self.assertIn("PWM 0 confirmed",r.note)
    def test_load_full_sequence(self):
        for strips in (1,2):
            sent=[]
            r=Remote(sent.append)
            def sample(i=0,target=0,armed=False,mode="IDLE"):
                return row(target,armed,mode,current_calibrated=True,current_adc_sum=2048+int(i/12),current_ma=i)
            r.observe(sample(),0)
            r.command(self.a,f"LOAD 14200 {strips}".encode(),0)
            now=.2
            seen=[]
            targets=set()
            for _ in range(10000):
                r.command(self.a,b"PING",now)
                if r.phase=="ARMING":
                    a=sample(armed=True)
                elif r.load is None:
                    break
                else:
                    stage=r.load.phase
                    if r.desired:
                        targets.add(r.desired)
                    if not seen or seen[-1]!=stage:
                        seen.append(stage)
                    i=2400*strips if stage in ("CONNECT","LOADED") else 0
                    a=sample(i,r.desired,True,"HOLD" if r.desired else "IDLE")
                result=r.observe(a,now)
                r.poll(now)
                now+=.2
            self.assertEqual(r.auto_state,"DONE")
            self.assertEqual(seen.count("CONNECT"),12)
            self.assertEqual(targets,{12000,13000,13500,14200})
            self.assertEqual(seen.count("DISCONNECT"),12)
            self.assertEqual(sent[-1],packet(STOP))
            self.assertEqual(result["test_kind"],"load")
            self.assertIn("TEST_END",result["event"])

    def test_load_noise_timeout_and_limits(self):
        l=LoadTest(1,12000,0)
        def sample(i,target=0,mode="IDLE",**kw):
            return row(target,True,mode,current_calibrated=True,current_adc_sum=2048+int(i/12),current_ma=i,**kw)
        l.observe(sample(179),0)
        self.assertEqual(l.observe(sample(-191),.7),(12000,None,False))
        l.enter("CONNECT",1)
        for n in range(10):
            self.assertEqual(l.observe(sample(179,12000,"HOLD"),1+n*.2),(None,None,False))
        self.assertEqual(l.phase,"CONNECT")
        self.assertIsNotNone(l.observe(sample(0,12000,"HOLD"),122)[1])
        self.assertIsNotNone(l.observe(sample(8751,12000,"HOLD"),2)[1])
        self.assertIsNotNone(l.observe(sample(2000,12000,"HOLD",interval_max_mv=14700),2)[1])
        l.enter("LOADED",0)
        self.assertIsNotNone(l.observe(row(12000,True,"HOLD"),1)[1])
        l.observe(sample(0,12000,"HOLD"),1)
        self.assertIsNotNone(l.observe(sample(0,12000,"HOLD"),1.7)[1])
        soak=LoadTest(2,14200,0)
        soak.index,soak.cycle=3,2
        soak.enter("LOADED",0)
        self.assertEqual(soak.duration(),1200.)

    def test_load_rejected_high_or_no_current_and_disconnect(self):
        r=self.r
        r.command(self.a,b"LOAD 12000 1",0)
        self.assertEqual(self.sent,[])
        r.observe(row(current_calibrated=True,current_adc_sum=2048,current_ma=0),.1)
        r.command(self.a,b"LOAD 14500 2",.1)
        self.assertEqual(self.sent,[])
        r.command(self.a,b"LOAD 14200 2",.2)
        self.assertEqual(self.sent[-1],packet(ARM))
        r.disconnect(self.a,.3)
        self.assertEqual(r.auto_state,"FAILED")
        self.assertIsNone(r.load)
        self.assertEqual(self.sent[-1],packet(STOP))

    def test_load_power_first_envelope(self):
        def sample(mv,ma):
            return row(mv,True,"HOLD",current_calibrated=True,
                       current_adc_sum=2048+int(ma/12),current_ma=ma,out_mv=mv)
        for mv,ma in ((11916,6878),(12000,8750),(10500,10000),(14000,7500)):
            self.assertIsNone(load_guard(sample(mv,ma)))
        for mv,ma in ((12000,8751),(14200,7400),(14000,7501)):
            self.assertIn("Power limit",load_guard(sample(mv,ma)))
        self.assertIn("Current limit",load_guard(sample(10182,10001)))
        self.assertIn("Voltage excursion",load_guard(sample(14700,0)))
        r=self.r
        r.observe(sample(10182,0)|dict(target_mv=0,pwm_counts=0,remote_armed=False,mode="IDLE"),.1)
        r.command(self.a,b"LOAD 14200 2",.1)
        r.observe(sample(10182,0)|dict(target_mv=0,pwm_counts=0,mode="IDLE"),.2)
        r.observe(sample(12000,9000),.3)
        self.assertEqual(r.auto_state,"FAILED")
        self.assertIn("Power limit",r.note)
        self.assertEqual(self.sent[-1],packet(STOP))

    def test_load_write_failure(self):
        r=self.r
        r.observe(row(current_calibrated=True,current_adc_sum=2048,current_ma=0),.1)
        r.send=lambda p:False
        r.command(self.a,b"LOAD 12000 1",.1)
        r.poll(.2)
        self.assertEqual(r.auto_state,"FAILED")
        self.assertIn("write failed",r.note)

    def test_zip(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            folder=root/"session"
            folder.mkdir()
            log=folder/"run.jsonl"
            log.write_text("{}\n")
            (folder/"run-hold.jsonl").write_text("{}\n")
            (folder/"run-auto.summary.json").write_text("{}\n")
            (folder/"secret.txt").write_text("ignored")
            (folder/"alias.jsonl").symlink_to(root/"missing")
            files=snapshot_session(log)
            log.write_text("{}\n{}\n")
            out=export_session(log,root/"report.zip",files)
            with zipfile.ZipFile(out) as archive:
                self.assertEqual(set(archive.namelist()),{"run.jsonl","run-hold.jsonl","run-auto.summary.json"})
                self.assertEqual(archive.testzip(),None)
                self.assertEqual(archive.read('run.jsonl'),b'{}\n')
            with self.assertRaises(FileExistsError):
                export_session(log,out)
            with self.assertRaises(ValueError):
                export_session(log,folder/"bad.zip")
