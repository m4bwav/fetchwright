"""One version in every place that carries it, and a help line for every command. No network.
Run from the repository root: python tests/test_versions.py"""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "fetchwright" / "scripts"


def text(path):
    return (ROOT / path).read_text(encoding="utf-8")


class Versions(unittest.TestCase):
    def test_one_version(self):
        want = json.loads(text(".claude-plugin/plugin.json"))["version"]
        self.assertEqual(json.loads(text("plugin.json"))["version"], want)
        for skill in ("fetchwright", "fetchwright-setup"):
            self.assertEqual(json.loads(text(f"skills/{skill}/evergreen.json"))["version"], want, skill)
            said = re.search(r'^  version: "?([^"\n]+)"?$', text(f"skills/{skill}/SKILL.md"), re.M).group(1)
            self.assertEqual(said, want, skill)
        run = subprocess.run([sys.executable, str(SCRIPTS / "fetchwright.py"), "--version"], capture_output=True, text=True)
        self.assertEqual(run.stdout.strip(), "fetchwright " + want)
        self.assertIn(f"## {want} ", text("CHANGELOG.md"))


class Help(unittest.TestCase):
    def test_every_command_has_a_line(self):
        for script, commands in (("fetchwright.py", ("check", "read")), ("yt.py", ("read", "clip"))):
            out = subprocess.run([sys.executable, str(SCRIPTS / script), "--help"], capture_output=True, text=True).stdout
            for name in commands:
                # the text stands two or more spaces behind the name, or deeper on the next line
                self.assertRegex(out, rf"(?m)^ {{4}}{name}( {{2,}}|\n {{6,}})\S", f"{script} {name}")


if __name__ == "__main__":
    unittest.main()
