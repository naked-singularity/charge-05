"""Electrical source regressions for independent CCCV-A1 and CCCV-A2.

Use KiCad's exported netlist rather than fragile drawing coordinates.
These are topology checks, not analog-loop stability or hardware qualification.
"""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2] / "docs/rev.2/analog-cc-cv"


def netlist(name):
    with tempfile.TemporaryDirectory() as tmp:
        output = Path(tmp) / "netlist.xml"
        subprocess.run(
            ["kicad-cli", "sch", "export", "netlist", "--format", "kicadxml",
             "--output", str(output), str(ROOT / name)],
            check=True, capture_output=True, text=True)
        root = ET.parse(output).getroot()
    nets = [set(n.get("ref") + "." + n.get("pin") for n in net.findall("node"))
            for net in root.findall(".//nets/net")]
    values = {c.get("ref"): c.findtext("value")
              for c in root.findall(".//components/comp")}
    return nets, values


def connected(nets, *pins):
    return any(set(pins) <= net for net in nets)


class CCCVSourceTests(unittest.TestCase):
    def test_original_cv_and_independent_schematics(self):
        cv = (ROOT / "CV-A2.kicad_sch").read_text()
        a1 = (ROOT / "CCCV-A1.kicad_sch").read_text()
        a2 = (ROOT / "CCCV-A2.kicad_sch").read_text()
        self.assertIn('(title "AZ324 CV - REVIEW ONLY', cv)
        self.assertIn('(title "AZ324 CC/CV - REVIEW ONLY', a1)
        self.assertNotEqual(cv, a1)
        self.assertNotEqual(a1, a2)
        for source in (a1, a2):
            ids = re.findall(r'\(uuid "([^"]+)"\)', source)
            self.assertEqual(len(ids), len(set(ids)))

    def test_a1_actual_electrical_groups(self):
        nets, values = netlist("CCCV-A1.kicad_sch")
        for pins in (
            ("U4.5", "R28.1", "R11.1"),
            ("U1.5", "R28.2", "R29.1", "C13.1"),
            ("U1.6", "R31.2", "R32.1", "C14.1"),
            ("U1.7", "D3.2"),
            ("U1.1", "D2.2"),
            ("D2.1", "D3.1", "R4.1", "R12.1"),
            ("U3.9", "R11.2", "C9.1"),
        ):
            self.assertTrue(connected(nets, *pins), pins)
        self.assertEqual(values["R29"], "10k ACS")
        self.assertEqual(values["C13"], "1u CC LPF")

    def test_a2_dual_pwm_and_reference(self):
        nets, values = netlist("CCCV-A2.kicad_sch")
        for pins in (
            ("U4.5", "R28.1", "R11.1"),
            ("U1.5", "R28.2", "R29.1", "C13.1"),
            ("U1.6", "R30.2", "R31.2", "R32.1", "C14.1"),
            ("U1.7", "D3.2"),
            ("D2.1", "D3.1", "R4.1", "R12.1"),
            ("U3.3", "R11.2", "C9.1"),
            ("U3.9", "R31.1", "R33.1"),
            ("R30.1", "U3.1"),
            ("R33.2", "R32.2", "C14.2"),
        ):
            self.assertTrue(connected(nets, *pins), pins)
        for ref, expected in {
            "R28": "10k ACS", "R29": "20k ACS", "C13": "470n CC LPF",
            "R30": "20k", "R31": "40k (2x20k)", "R32": "12.2k (10k+2.2k)",
            "C14": "10u SET", "R33": "1k PWM pull-down",
        }.items():
            self.assertEqual(values[ref], expected, ref)

    def test_a2_compensation_is_not_present_yet(self):
        # This explicitly documents the missing closed-loop feedback:
        # U1B output (pin 7) must NOT be mistaken for compensated CC.
        nets, _ = netlist("CCCV-A2.kicad_sch")
        output = next(net for net in nets if "U1.7" in net)
        self.assertEqual(output, {"U1.7", "D3.2"})
        self.assertFalse(connected(nets, "U1.7", "U1.6"))


if __name__ == "__main__":
    unittest.main()
