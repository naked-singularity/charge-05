"""CCCV-A1 source and local layout regression; netlist/ERC are checked separately."""
from pathlib import Path
import re
import unittest
import sexpdata

ROOT = Path(__file__).resolve().parents[2]
SCHEMATIC = ROOT / "docs/rev.2/analog-cc-cv/CCCV-A1.kicad_sch"
CV = ROOT / "docs/rev.2/analog-cc-cv/CV-A2.kicad_sch"

def child(node, key):
    return next((x for x in node if isinstance(x, list) and x and str(x[0]) == key), None)

class CCCVSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = SCHEMATIC.read_text()
        cls.root = sexpdata.loads(cls.text)

    def test_original_cv_unchanged(self):
        self.assertIn('(title "AZ324 CV - REVIEW ONLY', CV.read_text())
        self.assertIn('(title "AZ324 CC/CV - REVIEW ONLY', self.text)

    def test_local_component_groups(self):
        components = {}
        for item in self.root:
            if not isinstance(item, list) or str(item[0]) != "symbol":
                continue
            ref = next((p[2] for p in item if isinstance(p, list) and
                        str(p[0]) == "property" and p[1] == "Reference"), None)
            if ref:
                components[ref] = child(item, "at")[1:3]
        for ref, pos in {
            "D2": [225, 234.78], "D3": [420, 340],
            "R28": [335, 335], "R29": [335, 365], "C13": [365, 365],
            "R30": [455, 335], "R31": [455, 355],
            "R32": [455, 385], "C14": [485, 385],
        }.items():
            self.assertEqual(components[ref], pos, ref)

    def test_direct_wires_and_junctions(self):
        for a, b in [
            ((208.28, 234.78), (221.19, 234.78)),
            ((402.62, 340), (416.19, 340)),
            ((335, 350), (365, 350)),
            ((365, 337.46), (379.76, 337.46)),
            ((455, 370), (375, 370)),
            ((375, 342.54), (383.57, 342.54)),
        ]:
            self.assertIn(f"(xy {a[0]:g} {a[1]:g}) (xy {b[0]:g} {b[1]:g})", self.text)
        for x, y in ((335,350),(365,350),(455,370),(485,370)):
            self.assertIn(f"(junction (at {x} {y})", self.text)
        for name in ("CC_SENSE", "CC_SET", "CV_OUT", "CC_OUT"):
            self.assertNotIn(f'(label "{name}"', self.text)

    def test_unique_uuid(self):
        ids = re.findall(r'\(uuid "([^"]+)"\)', self.text)
        self.assertEqual(len(ids), len(set(ids)))

if __name__ == "__main__":
    unittest.main()
