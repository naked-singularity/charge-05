"""Exercise the installer without modifying host systemd or filesystem."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/install-opi-monitor.sh"


class InstallOpiTest(unittest.TestCase):
    def run_installer(self, mode="", active=False, overlay=False):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Only bypass the root guard; all side-effecting commands are mocked.
            source = SCRIPT.read_text()
            guard = 'if [[ $EUID != 0 ]]; then echo "Run with sudo" >&2; exit 1; fi'
            self.assertIn(guard, source)
            script = root / "installer.sh"
            script.write_text(source.replace(guard, ":"))
            envfile = root / "mock.sh"
            envfile.write_text(r'''
systemctl() {
    echo "$*" >> "$CALLS"
    case "$1" in
        is-active)
            if [[ -f "$CALLS.started" ]]; then
                [[ "$MODE" != inactive ]]
            else
                [[ "$WAS_ACTIVE" == yes ]]
            fi ;;
        enable)
            [[ "$MODE" != fail ]] || return 1
            touch "$CALLS.started" ;;
        *) return 0 ;;
    esac
}
install() { :; }
getent() { :; }
armbian-add-overlay() { echo overlay >> "$CALLS"; }
test() { return 0; }
grep() { return 1; }
''')
            calls = root / "calls"
            env = dict(os.environ, BASH_ENV=str(envfile), CALLS=str(calls),
                       MODE=mode, WAS_ACTIVE="yes" if active else "no")
            cmd = ["bash", str(script)] + (["--install-overlay"] if overlay else [])
            result = subprocess.run(cmd, env=env, capture_output=True, text=True)
            return result, calls.read_text().splitlines()

    def test_fresh_install_and_reinstall(self):
        for active in (False, True):
            with self.subTest(active=active):
                result, calls = self.run_installer(active=active)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("enabled and running", result.stdout)
                self.assertEqual("stop charge05-fb-monitor.service" in calls, active)
                self.assertLess(calls.index("daemon-reload"),
                                calls.index("enable --now charge05-fb-monitor.service"))
                self.assertEqual(calls[-1], "is-active --quiet charge05-fb-monitor.service")

    def test_start_failure_and_inactive(self):
        for mode in ("fail", "inactive"):
            with self.subTest(mode=mode):
                result, calls = self.run_installer(mode=mode)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("startup failed", result.stderr)
                self.assertIn("status --no-pager charge05-fb-monitor.service", calls)

    def test_overlay_does_not_start(self):
        result, calls = self.run_installer(overlay=True, active=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("overlay", calls)
        self.assertIn("not started", result.stdout)
        self.assertFalse(any(c.startswith("enable") for c in calls))
