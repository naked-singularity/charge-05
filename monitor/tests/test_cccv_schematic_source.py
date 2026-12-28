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

    def test_cc_inputs_and_diodes_direct_wired(self):
        # No detached CC_SENSE, CC_SET, CV_OUT or CC_OUT label stubs.
        for name in ("CC_SENSE", "CC_SET", "CV_OUT", "CC_OUT"):
            self.assertNotIn(f'(label "{name}"', self.sch)
        for segment in (
            "(xy 175 185) (xy 210 185)",
            "(xy 210 142.24) (xy 215.9 142.24)",
            "(xy 235 205) (xy 219.71 205)",
            "(xy 219.71 205) (xy 219.71 147.32)",
            "(xy 188.81 215) (xy 208.28 215)",
            "(xy 208.28 215) (xy 208.28 234.78)",
            "(xy 233.81 120) (xy 245 120)",
            "(xy 245 144.78) (xy 242.57 144.78)",
        ):
            self.assertIn(segment, self.sch)
        for ref in ("D2", "D3"):
            self.assertIn(f'(property "Reference" "{ref}"', self.sch)

    def test_acs_branch_and_fixed_reference(self):
        for ref, val in (("R28", "10k ACS"), ("R29", "10k ACS"),
                         ("R30", "1k"), ("R31", "10k"), ("R32", "4.7k")):
            self.assertRegex(self.sch, re.escape(f'(property "Reference" "{ref}"') + r'.{0,160}' +
                             re.escape(f'(property "Value" "{val}"'))
        self.assertIn('(label "ADC_I" (at 175 166.19', self.sch)
        self.assertIn('(label "ADC_I" (at 422 116', self.sch)
        self.assertIn('(no_connect (at 364.92 74)', self.sch)
        self.assertIn('(label "VDD_5V" (at 285 176.19', self.sch)
        self.assertIn('(wire (pts (xy 235 205) (xy 219.71 205))', self.sch)

    def test_cc_components_grouped_near_amplifiers(self):
        # A2 is large; these coordinates keep the small CC networks local
        # to U1B at (231.14,144.78), and the diode selector between CC/CV.
        for ref, x, y in (
            ("D2", 185, 215), ("D3", 230, 120),
            ("R28", 175, 170), ("R29", 175, 200),
            ("C13", 205, 200), ("R30", 235, 170),
            ("R31", 235, 190), ("R32", 235, 220),
            ("C14", 265, 220),
        ):
            pattern = rf'\(symbol \(lib_id "[^"]+"\) \(at {x} {y} 0\).*?\(property "Reference" "{ref}"'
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
