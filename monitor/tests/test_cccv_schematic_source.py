"""Static regression for the experimental CCCV-A1 KiCad source.

These checks do not substitute for KiCad ERC or an electrical netlist.
"""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCHEMATIC = ROOT / "docs/rev.2/analog-cc-cv/CCCV-A1.kicad_sch"
BASELINE = ROOT / "docs/rev.2/analog-cc-cv/CV-A2.kicad_sch"


class CCCVSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sch = SCHEMATIC.read_text(encoding="utf-8")
        cls.cv = BASELINE.read_text(encoding="utf-8")

    def test_distinct_schematic_and_unchanged_cv_symbols(self):
        self.assertIn('(title "AZ324 CC/CV - REVIEW ONLY', self.sch)
        self.assertIn('(title "AZ324 CV - REVIEW ONLY', self.cv)
        for ref in ("U1", "U2", "U3", "R8", "R24", "C10", "C12"):
            self.assertIn(f'(property "Reference" "{ref}"', self.sch)

    def test_cc_pin_labels(self):
        self.assertIn('(label "CC_SENSE" (at 215.9 142.24', self.sch)
        self.assertIn('(label "CC_SET" (at 219.71 147.32', self.sch)
        self.assertIn('(label "CC_OUT" (at 242.57 144.78', self.sch)
        self.assertNotIn('(label "B_FOLLOW"', self.sch)

    def test_diode_or_anodes_cathodes(self):
        for ref in ("D2", "D3"):
            self.assertIn(f'(property "Reference" "{ref}"', self.sch)
        for y in (235, 190):
            self.assertIn(f'(wire (pts (xy 231.19 {y}) (xy 225 {y}))', self.sch)
            self.assertIn(f'(wire (pts (xy 238.81 {y}) (xy 250 {y}))', self.sch)
        self.assertEqual(len(re.findall(r'\(label "V_CMD" \(at 225 (235|190) 0', self.sch)), 2)

    def test_acs_branch_and_fixed_reference(self):
        for ref, val in (("R28", "10k ACS"), ("R29", "10k ACS"),
                         ("R30", "1k"), ("R31", "10k"), ("R32", "4.7k")):
            self.assertRegex(self.sch, re.escape(f'(property "Reference" "{ref}"') + r'.{0,160}' +
                             re.escape(f'(property "Value" "{val}"'))
        self.assertIn('(label "ADC_I" (at 175 166.19', self.sch)
        self.assertIn('(label "ADC_I" (at 422 116', self.sch)
        self.assertIn('(no_connect (at 364.92 74)', self.sch)
        self.assertIn('(label "VDD_5V" (at 285 176.19', self.sch)
        self.assertIn('(label "CC_SET" (at 285 215', self.sch)

    def test_cc_components_grouped_near_amplifiers(self):
        # A2 is large; these coordinates keep the small CC networks local
        # to U1B at (231.14,144.78), and the diode selector between CC/CV.
        for ref, x, y in (
            ("D2", 235, 235), ("D3", 235, 190),
            ("R28", 175, 170), ("R29", 175, 200),
            ("C13", 205, 200), ("R30", 285, 180),
            ("R31", 285, 200), ("R32", 285, 230),
            ("C14", 315, 230),
        ):
            pattern = rf'\\(symbol \\(lib_id "[^"]+"\\) \\(at {x} {y} 0\\).*?\\(property "Reference" "{ref}"'
            self.assertRegex(self.sch, pattern, msg=f"{ref} must stay in its local CC/CV group")
        self.assertNotIn('(at 440 320 0)', self.sch)
        self.assertNotIn('(at 510 305 0)', self.sch)

    def test_no_duplicate_symbol_ids(self):
        uuids = re.findall(r'\(uuid "(b28c2026-cc05-4000-8000-[^"]+)"\)', self.sch)
        self.assertEqual(len(uuids), len(set(uuids)))

    def test_balanced_parentheses_outside_strings(self):
        depth = 0
        quoted = escaped = False
        for ch in self.sch:
            if escaped:
                escaped = False
            elif ch == "\\" and quoted:
                escaped = True
            elif ch == '"':
                quoted = not quoted
            elif not quoted and ch == "(":
                depth += 1
            elif not quoted and ch == ")":
                depth -= 1
                self.assertGreaterEqual(depth, 0)
        self.assertEqual(depth, 0)
        self.assertFalse(quoted)


if __name__ == "__main__":
    unittest.main()
