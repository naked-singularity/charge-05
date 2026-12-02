import ast
import importlib.util
import json
from pathlib import Path
import re
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]

def number(expr):
    node = ast.parse(expr.strip(), mode='eval')
    allowed = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Add, ast.Sub,
               ast.Mult, ast.Div, ast.UAdd, ast.USub, ast.Constant)
    if any(not isinstance(n, allowed) or
           (isinstance(n, ast.Constant) and type(n.value) not in (int, float))
           for n in ast.walk(node)):
        raise ValueError('not pure arithmetic: ' + expr)
    return eval(compile(node, '<calibration>', 'eval'), {'__builtins__': {}}, {})

class ContractTest(unittest.TestCase):
    def test_calibration_agrees(self):
        source = (ROOT / 'src/main.cpp').read_text()
        d = {}
        for key in ('VOLTAGE_FACTOR', 'VCC_FACTOR', 'AMP_OFFSET', 'AMP_DELIMITER', 'AMP_FACTOR'):
            expr = re.search(r'^#define\s+' + key + r'\s+([^\n]+)', source, re.M).group(1)
            d[key] = number(expr.split('//')[0])
        spec = importlib.util.spec_from_file_location('charge05_monitor', ROOT / 'monitor/monitor.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for v, i in [(0, 0), (8330, 4860), (10230, 10230), (7401, 4279)]:
            row = module.parse_t1(f'T1,0,0,{v},{i},25,25,0,0,0,0')
            self.assertAlmostEqual(row['voltage_v'], v/10*d['VOLTAGE_FACTOR']/d['VCC_FACTOR'], delta=0.00001)
            self.assertAlmostEqual(row['sensor_current_a'], (i/10*d['VOLTAGE_FACTOR']/d['AMP_FACTOR']-d['AMP_OFFSET'])/d['AMP_DELIMITER'], delta=0.00001)
    def test_schematic(self):
        doc = json.loads((ROOT / 'hardware/schematic/Charge-05_Rev1_EasyEDA.json').read_text())
        self.assertEqual(str(doc['head']['docType']), '1')
        self.assertTrue(doc['shape'])
        svg = ET.parse(ROOT / 'hardware/schematic/Charge-05_Rev1.svg').getroot()
        self.assertTrue(svg.tag.endswith('svg'))
        net = (ROOT / 'hardware/netlist.txt').read_text()
        self.assertIn('BAT-:', net)
        self.assertIn('GND:', net)
        self.assertIn('U1.D3', net)
    def test_default_board(self):
        ini = (ROOT / 'platformio.ini').read_text()
        self.assertRegex(ini, r'(?m)^board\s*=\s*pro8MHzatmega328\s*$')
        self.assertRegex(ini, r'(?m)^upload_protocol\s*=\s*custom\s*$')
        self.assertNotIn('/dev/ttyUSB', ini)
