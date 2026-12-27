import datetime
import io
import json
import unittest
import tempfile
from pathlib import Path

from unittest.mock import Mock, patch
from types import SimpleNamespace
from uart_tui import (Lines, State, MAX_LINE, validate, draw, run, value_styles,
                      make_colors, PALETTE, session_path, current_text)


def row(seq=1, **changes):
    r = dict(ts="2026-12-12T08:55:48.625971+00:00", seq=seq, loop=5*seq,
             mode="HOLD", fault="NONE", event=[], boot=False, frozen=False,
             out_mv=12333, target_mv=12300, error_mv=33, pwm_counts=2632,
             pwm_pct=64.258, effective_pwm_counts=2632, adc_sum=9632,
             gate_mv=3760, adj_mv=3598, interval_min_mv=12330,
             interval_max_mv=12335, settled=3, seq_gap=0)
    r.update(changes)
    return (json.dumps(r)+"\n").encode()


class TUITest(unittest.TestCase):

    def test_cv_adc_extended_pa3_modes_accepted(self):
        import json
        base=dict(observer=True,cv_isolated=True,seq=1,cmd_mv=533,
            acs_mv=2545,adj_mv=537,gate_mv=1849,psu_mv=12568,
            vdd_mv=5089,ref_adc=503,pwm_counts=3144,
            vset_mv=2341,neg_mv=2341,echo_mv=13000,
            load_ready=False,load_pwm=False,load_pct=0,
            cv_closed_capable=False,cv_closed_load_capable=False,
            diag_errors=0,diag_discontinuities=0,
            psu_min_mv=12568,psu_max_mv=12568,psu_pp_mv=0,psu_delta_mv=0,
            cv_adc_capable=True,vset_adc=470,neg_adc=470,
            psu_adc=456,psu_min_adc=456,psu_max_adc=456,psu_slow_adc=456,
            wire='@...',bridge_monotonic_s=10.0)
        for mode in (0,53,54,69,70,77,78,85):
            data=dict(base)
            data['cv_adc']=dict(mode=mode,codes=[470]*8,
                trigger_ticks=[(mode-70)%8*512+10 if mode>=70 else 10]*8,
                min_adc=470,max_adc=470,sum_adc=3760)
            self.assertEqual(validate((json.dumps(data)+'\\n').encode())['cv_adc']['mode'],mode)
        data['cv_adc']['mode']=86
        with self.assertRaises(ValueError):
            validate((json.dumps(data)+'\\n').encode())

    def test_all_decoder_modes_and_faults_accepted(self):
        from uart_decode import MODES, FAULTS
        for mode in MODES:
            self.assertEqual(validate(row(mode=mode))["mode"],mode)
        for fault in FAULTS:
            self.assertEqual(validate(row(fault=fault))["fault"],fault)
        with self.assertRaises(ValueError):
            validate(row(mode="UNRECOGNIZED"))
        with self.assertRaises(ValueError):
            validate(row(fault="UNRECOGNIZED"))

    def test_continuous_limiting_telemetry_remains_live(self):
        s=State()
        s.link(True,"connected")
        s.ingest(row(1,mode="ADJUST"),0,None)
        for i in range(2,62):
            now=(i-1)*.06
            s.ingest(row(i,mode=("CC/CP","CC","CP")[i%3],
                         remote_capable=True,remote_armed=True),now,None)
            self.assertEqual(s.health(now),"LIVE")
        self.assertEqual(s.total,61)
        self.assertEqual(s.invalid,0)
        self.assertEqual(s.health(now+2.1),"STALE / NO DATA")

    def test_latched_test_result(self):
        s=State()
        s.link(True,"connected")
        s.ingest(row(1,test_state="RUNNING",event=["TEST_START"]),0,None)
        s.ingest(row(2,test_state="FAILED",event=["TEST_END"],remote_note="Unexpected load change",
                     load_stage="BASELINE",load_cycle=1,target_mv=13000,out_mv=12945,
                     current_ma=6949,power_mw=89955),.1,None)
        result=s.test_result
        self.assertEqual(result[:2],("FAILED","Unexpected load change"))
        self.assertIn("89.955 W",result[2])
        self.assertIn("BASELINE",result[2])
        self.assertTrue(any("AUTOTEST FAILED: Unexpected load change" in e[2] for e in s.events))
        s.ingest(row(3,test_state="FAILED",remote_note="Operator STOP",target_mv=0),.2,None)
        self.assertEqual(s.test_result,result)
        s.ingest(row(4,test_state=None),.3,None)
        self.assertEqual(s.test_result,result)
        s.ingest(row(5,test_state="RUNNING",event=["TEST_START"]),.4,None)
        self.assertIsNone(s.test_result)
        s.link(False,"closed")
        self.assertEqual(s.test_result[0],"INTERRUPTED")

    def test_chunking_and_raw(self):
        lines, state, raw = Lines(), State(), io.BytesIO()
        data = row(1)+row(2, gate_mv=3600)+row(3, out_mv=None)
        for i in range(0, len(data), 7):
            for line in lines.feed(data[i:i+7]):
                state.ingest(line, float(state.total)/20, raw)
        self.assertEqual(raw.getvalue(), data)
        self.assertEqual(state.total, 3)
        self.assertEqual(state.bounds("out_mv"), (12330, 12335))
        self.assertEqual(state.bounds("gate_mv"), (3600, 3760))
        self.assertAlmostEqual(state.rate(), 20)
        state.prune(6)
        self.assertEqual(state.bounds("out_mv"), (None, None))

    def test_events_fault_and_stale(self):
        s = State()
        s.link(True, "connected")
        s.ingest(row(), 0, None)
        self.assertEqual(s.health(1), "LIVE")
        self.assertEqual(s.health(2), "STALE / NO DATA")
        s.ingest(row(2, mode="OVERVOLT", fault="OVERVOLT", frozen=True,
                     seq_gap=4, event=["FAULT"]), 3, None)
        self.assertEqual(s.gaps, 1)
        self.assertEqual(s.events[-1][1], "error")
        self.assertIn("FAULT=OVERVOLT", s.events[-1][2])
        self.assertEqual(len(s.samples), 1)
        s.link(False, "closed")
        self.assertEqual(s.health(3), "DISCONNECTED")
        self.assertEqual(len(s.samples), 0)

    def test_invalid_and_oversize(self):
        lines, state, raw = Lines(), State(), io.BytesIO()
        for line in lines.feed(b"x"*(MAX_LINE+1)+b"\n"+b"invalid\n"+row()):
            state.ingest(line, 0, raw)
        self.assertEqual(state.invalid, 2)
        self.assertEqual(state.total, 1)
        self.assertEqual(raw.getvalue(), b"invalid\n"+row())

    def test_adc_labels_at_minimum_terminal_width(self):
        class Screen:
            def __init__(self):
                self.cells = [[' '] * 60 for _ in range(23)]
            def erase(self):
                pass
            def getmaxyx(self):
                return 23, 60
            def addnstr(self, y, x, text, limit, attr):
                for i, ch in enumerate(text[:limit]):
                    self.cells[y][x+i] = ch
            def refresh(self):
                pass
        s = State()
        s.link(True, "connected")
        colors = dict.fromkeys(PALETTE,0)
        for extra, expected in [
            (dict(vdd_mv=5084,intref_sum=8049,adc_calibrated=False),
             "INTREF_SUM 8049"),
            ({}, "INTREF_SUM --"),
        ]:
            screen = Screen()
            s.ingest(row(**extra), 0, None)
            draw(screen,s,"test",None,0,colors)
            self.assertIn("ADC_SUM 9632","".join(screen.cells[10]))
            self.assertIn(expected,"".join(screen.cells[10]))
            self.assertIn("TO HOLD:", "".join(screen.cells[7]))
            self.assertIn("CONTROL VALUES", "".join(screen.cells[8]))
            if extra:
                self.assertIn("CAL LOCK","".join(screen.cells[11]))
                self.assertIn("5.084","".join(screen.cells[11]))
    def test_current_mean_range_excludes_invalid_windows(self):
        s=State()
        s.link(True,"connected")
        for i, valid, mean in ((1,True,1530),(2,False,9000),(3,True,1550)):
            s.ingest(row(i,current_acquisition="mean128-10ms-v1",
                         current_mean_valid=valid,current_mean_ma=mean,
                         current_ma=2800,current_calibrated=True),i*.06,None)
        self.assertEqual(s.bounds("current_mean_ma"),(1530,1550))
        self.assertEqual(s.bounds("current_ma"),(2800,2800))
        self.assertEqual(current_text(dict(current_acquisition="mean128-10ms-v1",
                              current_mean_valid=False,current_mean_ma=9000,current_ma=2800)),"--")

    def test_display_pause_continues_recording(self):
        screen = Mock()
        screen.getch.side_effect = [ord("p"), -1, ord("p"), ord("q")]
        sock = Mock()
        sock.recv.side_effect = [item for i in range(1,5)
                                 for item in (row(i), BlockingIOError())]
        raw = io.BytesIO()
        args = SimpleNamespace(host="localhost",port=8765,snapshots=False)
        with patch("uart_tui.curses.curs_set"), patch("uart_tui.curses.has_colors",return_value=False), \
             patch("uart_tui.socket.create_connection",return_value=sock), patch("uart_tui.draw") as render:
            run(screen,args,None,raw)
        self.assertEqual(render.call_count,3)
        self.assertTrue(render.call_args_list[1].kwargs["paused"])
        self.assertEqual(raw.getvalue(),b"".join(row(i) for i in range(1,5)))
        sock.close.assert_called_once()

    def test_hold_timing_and_reacquisition(self):
        output = io.BytesIO()
        s = State(output)
        origin = datetime.datetime(2026, 12, 13, tzinfo=datetime.timezone.utc)
        def send(seq, ts, **kw):
            s.ingest(row(seq, ts=(origin+datetime.timedelta(seconds=ts)).isoformat(), **kw),
                     100+ts/10, None)  # deliberately different arrival clock
        send(1, 0, target_mv=0, mode="IDLE", settled=0)
        send(2, 1, target_mv=12000, mode="ADJUST", event=["TOUCH_SHORT","TARGET"])
        send(3, 2, target_mv=12100, mode="ADJUST", event=["TOUCH_SHORT","TARGET"])
        send(4, 3, target_mv=12100, mode="LIMIT")
        send(5, 4, target_mv=12100, mode="ADJUST", event=["TOUCH_SHORT"])  # ignored click
        send(6, 5, target_mv=12100, mode="HOLD")
        self.assertEqual(s.hold.primary, 3)
        send(7, 6, target_mv=12100, mode="ADJUST")
        send(8, 7, target_mv=12100, mode="HOLD")
        self.assertEqual(s.hold.primary, 3)
        self.assertEqual(s.hold.rehold, 1)
        send(9, 8, target_mv=0, mode="IDLE", event=["TOUCH_LONG"])
        self.assertIsNone(s.hold.primary)
        results = [json.loads(x) for x in output.getvalue().splitlines()]
        self.assertEqual([x["status"] for x in results], ["superseded","hold","hold"])
        self.assertEqual([x["duration_s"] for x in results], [None,3,1])
        self.assertEqual(results[-1]["reason"], "reacquire")

    def test_hold_unknown_gap_boot_fault_disconnect(self):
        origin = datetime.datetime(2026,12,13,tzinfo=datetime.timezone.utc)
        for ending in ("gap","boot","fault","disconnect","invalid","clock","long"):
            with self.subTest(ending=ending):
                output = io.BytesIO()
                s = State(output)
                def send(seq, ts, **kw):
                    s.ingest(row(seq, ts=(origin+datetime.timedelta(seconds=ts)).isoformat(), **kw), ts, None)
                send(1, 0, mode="ADJUST")
                send(2, 1, mode="HOLD")
                self.assertIsNone(s.hold.primary)  # attached mid-cycle
                send(3, 2, target_mv=12400, mode="ADJUST", event=["TOUCH_SHORT","TARGET"])
                if ending == "gap":
                    send(5, 3, target_mv=12400, mode="HOLD", seq_gap=1)
                elif ending == "boot":
                    send(4, 3, target_mv=0, mode="IDLE", boot=True)
                elif ending == "fault":
                    send(4, 3, target_mv=12400, mode="OVERVOLT", fault="OVERVOLT", frozen=True)
                elif ending == "disconnect":
                    s.link(False, "closed")
                elif ending == "invalid":
                    s.ingest(b"invalid", 3, None)
                elif ending == "clock":
                    send(4, 1, target_mv=12400, mode="HOLD")
                else:
                    send(4, 3, target_mv=0, mode="IDLE", event=["TOUCH_LONG"])
                self.assertIsNone(s.hold.active)
                self.assertIsNone(s.hold.primary)
                self.assertIsNone(json.loads(output.getvalue())["duration_s"])

    def test_hold_wrap_and_first_button(self):
        s = State()
        s.ingest(row(65535, loop=65534, mode="ADJUST", event=["TOUCH_SHORT","TARGET"]),0,None)
        s.ingest(row(0, loop=3, ts="2026-12-12T08:55:49.625971+00:00"),1,None)
        self.assertEqual(s.hold.primary,1)
        self.assertIn("TO HOLD: 1.000s",s.hold.display())

    def test_session_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"charge05-data"
            first=session_path(root=root,stamp="20261213-110000-000000")
            second=session_path(root=root,stamp="20261213-110000-000000")
            self.assertNotEqual(first.parent,second.parent)
            self.assertEqual(first.parent.parent,root)
            self.assertEqual(first.name,first.parent.name+".jsonl")
            self.assertTrue(first.parent.is_dir() and second.parent.is_dir())
            first.write_text("original")
            custom=session_path(root/"experiment.jsonl",stamp="20261213-110000-000000")
            self.assertEqual(custom.name,"experiment.jsonl")
            self.assertEqual(custom.parent.parent,root)
            self.assertNotIn(custom.parent,(first.parent,second.parent))
            self.assertEqual(first.read_text(),"original")

    def test_main_session_files_and_no_log(self):
        from uart_tui import main
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            custom=root/"experiment.jsonl"
            with patch("sys.argv",["uart_tui.py","--terminal","--log",str(custom)]), \
                 patch("uart_tui.curses.wrapper") as wrapper:
                main()
                path=wrapper.call_args.args[2]
                self.assertTrue(path.exists())
                self.assertTrue(path.with_name("experiment-hold.jsonl").exists())
                self.assertEqual(path.parent.parent,root)
                self.assertFalse(custom.exists())
            before=set(root.iterdir())
            with patch("sys.argv",["uart_tui.py","--terminal","--no-log"]), \
                 patch("uart_tui.curses.wrapper") as wrapper:
                main()
                self.assertIsNone(wrapper.call_args.args[2])
            self.assertEqual(set(root.iterdir()),before)

    def test_separate_test_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=session_path(root=Path(tmp),stamp="20261213-110000-000000")
            s=State(path=path)
            origin=datetime.datetime(2026,12,13,tzinfo=datetime.timezone.utc)
            def send(seq,**kw):
                s.ingest(row(seq,ts=(origin+datetime.timedelta(seconds=seq/10)).isoformat(),**kw),seq/10,None)
            send(1,test_state="READY",target_mv=0,mode="IDLE")
            send(2,test_state="RUNNING",target_mv=12000,mode="ADJUST",event=["TEST_START","TARGET"])
            send(3,test_state="RUNNING",target_mv=12000,mode="HOLD")
            send(4,test_state="DONE",target_mv=0,mode="IDLE",event=["TEST_END"])
            send(5,test_state="RUNNING",target_mv=12000,mode="ADJUST",event=["TEST_START","TARGET"])
            send(6,test_state="FAILED",target_mv=0,mode="IDLE",event=["TEST_END","TOUCH_LONG"])
            send(7,test_state="RUNNING",target_mv=12000,mode="ADJUST",event=["TEST_START","TARGET"])
            send(9,test_state="DONE",target_mv=0,mode="IDLE",seq_gap=1,event=["TEST_END"])
            summaries=[json.loads(p.read_text()) for p in path.parent.glob("*.summary.json")]
            self.assertCountEqual([x["status"] for x in summaries],["done","failed","telemetry gap/reset"])
            for item in summaries:
                self.assertTrue(item["raw"].endswith("-auto.jsonl"))
                self.assertTrue(item["hold"].endswith("-auto-hold.jsonl"))
                self.assertTrue((path.parent/item["raw"]).exists())
                self.assertTrue((path.parent/item["hold"]).exists())
            self.assertEqual(next(x for x in summaries if x["status"]=="done")["frames"],3)
            self.assertEqual(len(list(path.parent.glob("*-auto.summary.json"))),3)
            self.assertEqual(len(list(path.parent.glob("*-auto.jsonl"))),3)

    def test_value_styles(self):
        cases = [
            (dict(mode="IDLE",target_mv=0,error_mv=None), "text","dim","dim"),
            (dict(mode="ADJUST",error_mv=-83), "warn","warn","target"),
            (dict(mode="ADJUST",error_mv=-25), "warn","target","target"),
            (dict(mode="HOLD",error_mv=-45), "ok","target","target"),
            (dict(mode="HOLD",error_mv=46), "ok","warn","target"),
            (dict(mode="HOLD",fault="ADC",frozen=True), "error","error","dim"),
        ]
        for extra,out,error,target in cases:
            r=validate(row(**extra))
            styles=value_styles(r,True)
            self.assertEqual((styles["out"],styles["error"],styles["target"]),(out,error,target))
            self.assertEqual(set(value_styles(r,False).values()),{"dim"})
        self.assertEqual(value_styles(validate(row(test_state="FAILED")),True)["mode"],"error")

    def test_palette_fallback(self):
        import curses
        for n in (8,256):
            with patch("uart_tui.curses.has_colors",return_value=True), \
                 patch("uart_tui.curses.start_color"), patch("uart_tui.curses.use_default_colors"), \
                 patch("uart_tui.curses.COLORS",n,create=True), patch("uart_tui.curses.COLOR_PAIRS",16,create=True), \
                 patch("uart_tui.curses.init_pair") as init, patch("uart_tui.curses.color_pair",side_effect=lambda i:i<<8):
                colors=make_colors()
                self.assertEqual(set(colors),set(PALETTE))
                self.assertEqual(init.call_count,len(PALETTE))
                self.assertIn((list(PALETTE).index("warn")+1,PALETTE["warn"][n!=256],-1),
                              [c.args for c in init.call_args_list])

    def test_current_fields(self):
        self.assertEqual(current_text(validate(row(current_ma=3100,current_calibrated=False))),"3.100 A EST")
        self.assertEqual(current_text(validate(row())),"--")
        self.assertEqual(current_text(validate(row(current_ma=-100,current_calibrated=True))),"-0.100 A")
        self.assertRaises(ValueError,validate,row(current_adc_sum=4093))

    def test_scroll_and_snapshots(self):
        s = State()
        s.show_samples = True
        s.ingest(row(), 0, None)
        n = len(s.events)
        s.follow = False
        s.ingest(row(2), 0.5, None)
        self.assertEqual(len(s.events), n)
        s.ingest(row(3), 1, None)
        self.assertEqual(s.offset, 1)
        self.assertEqual(len(s.events), n+1)


if __name__ == "__main__":
    unittest.main()
