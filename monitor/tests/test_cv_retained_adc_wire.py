"""CV-A2 retained ACS/voltage wire marker and legacy decoder isolation."""
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path[:0]=[str(Path(__file__).resolve().parents[1]),str(Path(__file__).resolve().parents[1]/'opi')]
from uart_bridge import make_observer_parser
from uart_tui import validate

def packet(marker=True):
    fields=[100,0,500,0,470,0,460,465,471,502,2048,0,0,12000]
    if marker:fields.append(77)
    body=('@'+','.join(map(str,fields))).encode()
    crc=0
    for b in body:
        crc^=b
        for _ in range(8):crc=((crc<<1)^(7 if crc&128 else 0))&255
    return body+b','+str(crc).encode()+b'\n'

class RetainedADC(unittest.TestCase):
    @patch.dict(os.environ,CHARGE05_OBSERVER='1',CHARGE05_DIAG='1')
    def test_retained_adc(self):
        parser=make_observer_parser()
        row,=parser(packet())
        self.assertTrue(row['retained_adc_mode'])
        self.assertFalse(row.get('cv_adc_capable',False))
        self.assertEqual(row['acs_mv'],round(500*2500/502))
        self.assertEqual(row['psu_mv'],round(470*2500*61/(502*11)))
        self.assertEqual(row['vset_mv'],0)
        self.assertTrue(validate(json.dumps(row))['retained_adc_mode'])
        self.assertEqual(list(parser(packet().replace(b',77,',b',78,'))),[])
        legacy,=parser(packet(False))
        self.assertFalse(legacy['retained_adc_mode'])
if __name__=='__main__':unittest.main()
