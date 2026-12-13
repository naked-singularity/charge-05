import struct
import unittest
from uart_decode import decode

class AutoEvents(unittest.TestCase):
    def test_manual_and_test_status(self):
        body=struct.pack("<10H4B", *([0]*10),0,0,64,0)
        for flags,state in ((1,None),(0x81,"READY"),(0x83,"RUNNING"),(0x85,"DONE"),(0x87,"FAILED")):
            row=decode(body+struct.pack("<HHB",5080,8048,flags))
            self.assertEqual(row["test_state"],state)
            self.assertTrue(row["adc_calibrated"])
            self.assertIn("TEST_START",row["event"])
        self.assertIsNone(decode(body)["test_state"])
