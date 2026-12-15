import contextlib
import io
import struct
import unittest
from uart_decode import crc8, frames, decode, SYNC

class UARTTest(unittest.TestCase):
    def test_crc(self):
        self.assertEqual(crc8(b"123456789"), 0xf4)
    def test_decode_and_resync(self):
        payload = struct.pack("<10H4B", 7, 20, 12980, 13000, 2000, 12345, 1200, 80, 12960, 13010, 2, 0, 9, 3)
        packet = SYNC + payload + bytes([crc8(payload)])
        bad = packet[:-1] + bytes([packet[-1] ^ 1])
        with contextlib.redirect_stderr(io.StringIO()):
            result = list(frames(io.BytesIO(b"junk\xa5" + bad + packet + packet)))
        self.assertEqual(result, [payload, payload])
        row = decode(result[0])
        self.assertEqual(row["error_mv"], -20)
        self.assertEqual(row["mode"], "HOLD")
        self.assertEqual(row["event"], ["TOUCH_SHORT", "TARGET"])
    def test_split_and_pwm_event(self):
        class Split(io.BytesIO):
            def read1(self, size):
                return self.read(1)
        payload = struct.pack("<10H4B", 1, 2, 12500, 13000, 1800, 12000, 1000, 100, 12490, 12510, 1, 0, 32, 0)
        packet = SYNC + payload + bytes([crc8(payload)])
        self.assertEqual(list(frames(Split(packet))), [payload])
        self.assertEqual(decode(payload)["event"], ["PWM"])
    def test_mixed_versions(self):
        from uart_decode import SYNC_V2
        p = struct.pack("<10H4B", 1,2,12000,0,0,9380,1530,485,12000,12000,0,0,0,0)
        q = p + struct.pack("<HHB",5075,8063,0)
        old = SYNC+p+bytes([crc8(p)])
        new = SYNC_V2+q+bytes([crc8(q)])
        bad = new[:-1]+bytes([new[-1]^1])
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(list(frames(io.BytesIO(old+bad+new+old))),[p,q,p])
        row=decode(q)
        self.assertEqual((row["vdd_mv"],row["intref_sum"],row["adc_calibrated"]),(5075,8063,False))
        self.assertIsNone(decode(p)["vdd_mv"])
        self.assertIsNone(decode(p)["current_calibration_id"])
        self.assertIsNone(row["current_calibration_id"])
        self.assertTrue(decode(p+struct.pack("<HHB",5075,8063,1))["adc_calibrated"])
    def test_v3_compact_and_host_events(self):
        import json
        from uart_decode import SYNC_V3, RecordEncoder
        def payload(seq, target, duty, ref=8048, event=0, mode=1, fault=0):
            return struct.pack("<10H4BHB", seq, 20, 12000, target, duty, 9000, 4092, 2048, 11980, 12010, mode, fault, event, 0, ref, 123)
        a, b = payload(7, 12000, 2639), payload(8, 12100, 2643, event=1)
        packets = b"".join(SYNC_V3+p+bytes([crc8(p)]) for p in (a,b))
        self.assertEqual(list(frames(io.BytesIO(packets))), [a,b])
        self.assertEqual(decode(a)["vdd_mv"], (2498*16368+4024)//8048)
        self.assertEqual(decode(a)["interval_min_mv"],11980)
        self.assertIsNone(decode(payload(9, 12100, 2643, ref=0))["vdd_mv"])
        e=RecordEncoder(); self.assertEqual(json.loads(e.encode(a))["event"],[])
        self.assertEqual(json.loads(e.encode(b))["event"],["TOUCH_SHORT","TARGET","PWM"])
        self.assertEqual(json.loads(e.encode(payload(10, 12200, 2645)))["event"],[])
        self.assertEqual(decode(payload(11, 12000, 2640, fault=1, mode=4))["effective_pwm_counts"],0)
    def test_external_profile_marker(self):
        p=struct.pack("<10H4BHB",1,20,13600,13600,2660,8000,2046,2500,
                      13590,13610,9,0,0,0xd4,8048,251)
        r=decode(p)
        self.assertTrue(r["limiting_capable"] and r["profile_external"])
        self.assertEqual((r["charge_state"],r["settled"]),("OFF",4))
        self.assertFalse(r["charge_timeout"])
        self.assertFalse(decode(p[:23]+bytes([0xc4])+p[24:])["profile_external"])

    def test_integrated_profile_telemetry(self):
        p=struct.pack("<10H4BHB",1,20,13600,13600,2660,8000,2046,2500,
                      13590,13610,9,0,0,128|48|8|4,8048,251)
        r=decode(p)
        self.assertEqual(r["wire_version"],4)
        self.assertTrue(r["profile_capable"] and r["limiting_capable"])
        self.assertEqual((r["mode"],r["charge_state"],r["settled"]),("CP","FLOAT",4))
        self.assertTrue(r["charge_timeout"])
        old=p[:23]+bytes([4])+p[24:]
        self.assertFalse(decode(old)["profile_capable"])
        self.assertIsNone(decode(old)["charge_state"])

    def test_v4_marker_and_legacy_frames(self):
        from uart_decode import SYNC_V3, SYNC_V4
        p=struct.pack("<10H4BHB",1,20,10000,10000,2500,8000,4092,2048,9980,10010,2,0,0,4,8048,251)
        old=p[:-1]+bytes([123])
        good=SYNC_V4+p+bytes([crc8(p)])
        prior=SYNC_V3+old+bytes([crc8(old)])
        wrong=SYNC_V3+p+bytes([crc8(p)])
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(list(frames(io.BytesIO(prior+wrong+good))),[old,p])
        row=decode(p)
        self.assertEqual(row["wire_version"],4)
        self.assertTrue(row["remote_capable"] and row["remote_armed"])
        self.assertIsNone(row["test_state"])
        self.assertEqual(decode(old)["wire_version"],3)
    def test_current_extension(self):
        for adc,expected in ((2048,0),(2047,-12),(2224,2101),(2088,478),(2068,239),(1872,-2101),(65535,None),(0,None),(4092,None)):
            p=struct.pack("<10H4BHHB",1,20,12000,12000,2680,9000,1600,adc,11990,12010,2,0,0,4,5090,8030,0x89)
            r=decode(p)
            self.assertIsNone(r["adj_mv"])
            self.assertEqual(r["current_adc_sum"],None if adc==65535 else adc)
            self.assertEqual(r["current_ma"],expected)
            self.assertEqual(r["power_mw"],None if expected is None else expected*12)
            self.assertTrue(r["current_calibrated"])
            self.assertEqual(r["current_calibration_id"],"s72-acs712-20261213")
            self.assertEqual(r["test_state"],"READY")
        p=struct.pack("<10H4BHHB",1,20,12000,12000,2680,9000,1600,2299,11990,12010,2,1,0,4,5090,8030,9)
        self.assertIsNone(decode(p)["current_ma"])
        self.assertIsNone(decode(p)["power_mw"])
        boot=struct.pack("<10H4BHHB",1,20,12000,12000,2680,9000,1600,2224,11990,12010,0x82,0,0,4,5090,8030,9)
        self.assertIsNone(decode(boot)["current_ma"])
        self.assertIsNone(decode(boot)["power_mw"])
    def test_ntc_extension(self):
        for raw, expected in ((2046,25000),(1364,41032),(0,None),(4092,None),(65535,None)):
            p=struct.pack("<10H4BHHB",1,20,12000,12000,2680,9000,raw,2224,11990,12010,2,0,0,4,5090,8030,25)
            row=decode(p)
            self.assertTrue(row["ntc_present"])
            self.assertIsNone(row["gate_mv"])
            self.assertEqual(row["current_ma"],2101)
            if expected is None:
                self.assertIsNone(row["temp_mc"])
            else:
                self.assertAlmostEqual(row["temp_mc"],expected,delta=1)
        self.assertFalse(decode(p[:-1]+bytes([9]))["ntc_present"])
        self.assertIsNone(decode(p[:-1]+bytes([9]))["temp_mc"])
    def test_remote_rx_error_flag(self):
        p=struct.pack("<10H4BHHB",1,20,12000,0,0,9000,4092,2048,11990,12010,0,0,0,0,5080,8048,63)
        self.assertTrue(decode(p)["remote_rx_error"])
        self.assertTrue(decode(p)["remote_capable"])
        self.assertFalse(decode(p[:-1]+bytes([59]))["remote_rx_error"])
        self.assertFalse(decode(p[:-1]+bytes([0x9f]))["remote_rx_error"])
    def test_adc_diagnostic_v5(self):
        from uart_decode import SYNC_V5, SYNC_V4
        base=struct.pack("<10H4BHB",1,20,8900,0,0,8000,65535,2048,8890,8910,0,0,0,0,8048,137)
        p=base+struct.pack("<I4H", 108400,200,512,572,10004)
        packet=SYNC_V5+p+bytes([crc8(p)])
        old=SYNC_V4+base+bytes([crc8(base)])
        self.assertEqual(list(frames(io.BytesIO(old+packet+old))),[base,p,base])
        row=decode(p)
        self.assertEqual(row["wire_version"],5)
        self.assertTrue(row["adc_diagnostic"] and row["adc_diag_valid"])
        self.assertFalse(row["remote_capable"] or row["profile_capable"])
        self.assertEqual((row["current_ma"],row["adc_diag_mean_ma"],row["adc_diag_count"]),(0,1433,200))
        self.assertEqual((row["adc_diag_min_ma"],row["adc_diag_max_ma"]),(0,2866))
        for ext in ((0,0,0,0,0),(108400,200,512,572,5000),(1,200,512,572,10004),(108400,200,0,572,10004)):
            self.assertFalse(decode(base+struct.pack("<I4H",*ext))["adc_diag_valid"])
        bad=packet[:-1]+bytes([packet[-1]^1])
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(list(frames(io.BytesIO(bad+packet))),[p])
        self.assertNotIn("adc_diagnostic",decode(base))

    def test_adc_raw_v6(self):
        from uart_decode import SYNC_V6, RAW_COUNT, SIZE_V6, FrameParser
        base=struct.pack("<10H4BHB",1,20,8900,0,0,8000,65535,65535,8890,8910,0,0,0,0,8048,137)
        codes=[400]+[512,572]*19+[512]
        p=base+b"".join(struct.pack("<HB",v,60) for v in codes)
        packet=SYNC_V6+p+bytes([crc8(p)])
        self.assertEqual(len(packet), SIZE_V6)
        parser=FrameParser()
        self.assertEqual(list(parser.feed(packet[:100])),[])
        self.assertEqual(list(parser.feed(packet[100:])),[p])
        row=decode(p)
        self.assertTrue(row["adc_diag_valid"])
        self.assertFalse(row["remote_capable"] or row["profile_capable"])
        self.assertEqual(row["adc_raw_codes"],codes)
        self.assertEqual(row["adc_raw_time_us"],list(range(60,60*(RAW_COUNT+1),60)))
        self.assertEqual(row["adc_diag_count"],39)
        self.assertEqual(row["current_adc_sum"],2168)
        self.assertEqual(row["adc_diag_min"],512)
        self.assertEqual(row["adc_diag_max"],572)
        self.assertEqual(row["adc_diag_window_us"],2280)
        self.assertEqual(row["adc_diag_mean_ma"],round((4*sum(codes[1:])/39-2048)*1000/83.75))
        bad=p[:27]+struct.pack("<HB",400,60)+struct.pack("<HB",0,60)+p[33:]
        self.assertFalse(decode(bad)["adc_diag_valid"])
        self.assertEqual(decode(bad)["adc_raw_codes"][1],0)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(list(frames(io.BytesIO(packet[:-1]+bytes([packet[-1]^1])+packet))),[p])

    def test_adc_freq_v7(self):
        from uart_decode import SYNC_V7, SIZE_V7, FrameParser
        base=struct.pack("<10H4BHB",1,20,8900,0,0,8000,65535,65535,8890,8910,0,0,0,0,8048,137)
        codes=[400]+[512,572]*19+[512]
        for mode,step in ((0,60),(1,300)):
            p=base+b"".join(struct.pack("<HB",v,step//2) for v in codes)+bytes([mode])
            packet=SYNC_V7+p+bytes([crc8(p)])
            self.assertEqual(len(packet),SIZE_V7)
            parser=FrameParser()
            self.assertEqual(list(parser.feed(packet[:100])),[])
            self.assertEqual(list(parser.feed(packet[100:])),[p])
            row=decode(p)
            self.assertTrue(row["adc_diag_valid"])
            self.assertEqual(row["wire_version"],7)
            self.assertFalse(row["remote_capable"] or row["profile_capable"])
            self.assertEqual(row["adc_raw_codes"],codes)
            self.assertEqual(row["adc_raw_time_us"],list(range(step,step*41,step)))
            self.assertEqual(row["adc_diag_window_us"],38*step)
            self.assertEqual(row["adc_raw_step_us"],step)
            self.assertEqual(row["current_adc_sum"],2168)
            self.assertFalse(decode(p[:-1]+bytes([2]))["adc_diag_valid"])
            self.assertFalse(decode(p[:-1]+bytes([1-mode]))["adc_diag_valid"])
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(list(frames(io.BytesIO(packet[:-1]+bytes([packet[-1]^1])+packet))),[p])

    def test_current_mean_extension_preserves_short_and_protocol(self):
        from uart_decode import SYNC_MEAN, SIZE_MEAN, FrameParser
        base=struct.pack("<10H4BHB",1,20,8900,0,0,8000,1928,2282,8890,8910,0,0,0,0,8048,187)
        p=base+struct.pack("<HH",2174,571)
        packet=SYNC_MEAN+p+bytes([crc8(p)])
        self.assertEqual(len(packet),SIZE_MEAN)
        parser=FrameParser()
        self.assertEqual(list(parser.feed(packet[:20])),[])
        self.assertEqual(list(parser.feed(packet[20:])),[p])
        row=decode(p)
        self.assertEqual(row["wire_version"],4)
        self.assertEqual(row["current_adc_sum"],2282)
        self.assertEqual(row["current_ma"],round((2282-2048)*1000/83.75))
        self.assertTrue(row["remote_capable"])
        self.assertTrue(row["current_mean_valid"])
        self.assertEqual(row["current_mean_samples"],128)
        self.assertEqual(row["current_mean_ma"],round((2174-2048)*1000/83.75))
        self.assertEqual(row["current_peak_ma"],round((571*4-2048)*1000/83.75))
        for mean,peak in ((65535,65535),(2285,571),(0,571),(2174,1023)):
            bad=decode(base+struct.pack("<HH",mean,peak))
            self.assertFalse(bad["current_mean_valid"])
            self.assertIsNone(bad["current_mean_ma"])
            self.assertEqual(bad["current_adc_sum"],2282)
        self.assertNotIn("current_mean_ma",decode(base))
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(list(frames(io.BytesIO(packet[:-1]+bytes([packet[-1]^1])+packet))),[p])

    def test_fault_and_sentinel(self):
        p = struct.pack("<10H4B", 0, 1, 65535, 12000, 1500, 65535, 65535, 65535, 65535, 65535, 5, 3, 16, 0)
        row = decode(p)
        self.assertIsNone(row["out_mv"])
        self.assertEqual(row["fault"], "ADC")
        self.assertEqual(row["effective_pwm_counts"], 0)
        self.assertTrue(row["frozen"])

if __name__ == "__main__":
    unittest.main()
