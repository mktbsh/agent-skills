"""Contract tests for the evolve report. Run: python3 -m unittest discover -s tests/evolve"""

import copy
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "skills" / "evolve"
RENDER = [sys.executable, str(SKILL / "scripts" / "render.py")]
EXAMPLE = json.loads(re.search(r"```json\n(.*?)```", (SKILL / "report" / "REPORT.md").read_text("utf-8"), re.S)[1])


class RenderTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name).resolve()
        self.report = copy.deepcopy(EXAMPLE)
        self.candidate = self.report["candidates"][0]

    def render(self):
        path = self.dir / "20261230-1200.json"
        path.write_text(json.dumps(self.report), "utf-8")
        return subprocess.run([*RENDER, str(path)], capture_output=True, text=True, cwd=self.dir)

    def assert_rejected(self, message):
        result = self.render()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(message, result.stderr)
        self.assertFalse((self.dir / "20261230-1200.html").exists())

    def test_documented_example_renders(self):
        result = self.render()
        self.assertEqual(result.returncode, 0, result.stderr)
        html = self.dir / "20261230-1200.html"
        self.assertEqual(result.stdout.strip(), str(html))
        self.assertNotIn("/*REPORT_JSON*/", html.read_text("utf-8"))

    def test_report_text_cannot_close_the_data_script(self):
        self.candidate["title"] = "</script><script>alert(1)"
        self.assertEqual(self.render().returncode, 0)
        self.assertNotIn("</script><script>alert(1)", (self.dir / "20261230-1200.html").read_text("utf-8"))

    def test_bad_fields_are_named(self):
        self.candidate["strength"] = "huge"
        self.candidate["tradeoff"] = ""
        self.candidate["extra"] = 1
        self.assert_rejected("candidates[0].strength")
        self.assert_rejected("candidates[0].tradeoff")
        self.assert_rejected("candidates[0].extra: unknown field")

    def test_double_labelled_arrow_is_rejected(self):
        # Mermaid failed on this line in a delivered report, and only the reader saw the error.
        self.candidate["before"] = "flowchart LR\n  Runs -.leak.->|根拠が消えている| Refill"
        self.assert_rejected("candidates[0].before: a dotted arrow takes one label")

    def test_single_labelled_arrows_are_accepted(self):
        self.candidate["before"] = "flowchart LR\n  A -.->|x| B\n  A -.x.-> B\n  A -.x.-> B -->|y| C\n  A -.-> B -.->|y| C"
        self.assertEqual(self.render().returncode, 0)

    def test_duplicate_ids_are_rejected(self):
        self.report["candidates"].append(copy.deepcopy(self.candidate))
        self.assert_rejected("duplicate ids")

    def test_top_must_name_a_candidate(self):
        self.report["top"]["id"] = "missing"
        self.assert_rejected("top.id")


if __name__ == "__main__":
    unittest.main()
