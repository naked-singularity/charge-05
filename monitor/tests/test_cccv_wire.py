"""Offline protocol and current-reference arithmetic regression tests."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'opi'))
from cccv_wire import command_packet,cc_duty_counts,crc8


class CCCVWireTests(unittest.TestCase):
    def test_crc_known_vectors(self):
        self.assertEqual(crc8(b'123456789'),0xf4)
        for kind,value,opcode in [('cv',10000,0xa5),('cv',12000,0xa5),('cv',14200,0xa5),
                                  ('cc',0,0xa6),('cc',2500,0xa6),('cc',5000,0xa6)]:
            packet=command_packet(kind,value)
            self.assertEqual(len(packet),4)
            self.assertEqual(packet[0],opcode)
            self.assertEqual(int.from_bytes(packet[1:3],'big'),value)
            self.assertEqual(crc8(packet[:3]),packet[3])

    def test_invalid_setpoints(self):
        for kind,value in [('cv',9999),('cv',14201),('cc',-1),('cc',5001),
                           ('cc',True),('cv',12000.0),('invalid',0)]:
            with self.subTest(kind=kind,value=value),self.assertRaises(ValueError):
                command_packet(kind,value)

    def test_pwm_monotonic_and_endpoints(self):
        self.assertEqual(cc_duty_counts(0),380)
        self.assertEqual(cc_duty_counts(5000),2095)
        last=-1
        for current in range(5001):
            counts=cc_duty_counts(current)
            self.assertGreaterEqual(counts,last)
            self.assertLessEqual(counts,4095)
            last=counts
        for invalid in (-1,5001,True,1.5):
            with self.assertRaises(ValueError):cc_duty_counts(invalid)


if __name__=='__main__':unittest.main()
