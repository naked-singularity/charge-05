"""A3 wire regression: no independent ACS712 acquisition; v2 remains decodable."""
import struct
import unittest
from monitor.opi.independent_diag_wire import Decoder, Cycle, CYCLE_MUX_V3, crc16

class WireV3(unittest.TestCase):
    def test_v3_and_corruption(self):
        body=struct.pack('<BHIH',3,17,200,0)+struct.pack('<14H',*range(14))
        frame=b'\xa5\x5a'+body+struct.pack('<H',crc16(body))
        d=Decoder()
        self.assertEqual(d.feed(frame[:6]),[])
        self.assertEqual(d.feed(frame[6:]),[Cycle(17,200,0,tuple(zip(CYCLE_MUX_V3,range(14))))])
        self.assertNotIn(5,[ch for ch,_ in d.feed(frame)[0].samples])
        broken=frame[:-1]+bytes([frame[-1]^1])
        self.assertEqual(d.feed(broken),[])
        self.assertGreaterEqual(d.crc_errors,1)
if __name__=='__main__':unittest.main()
