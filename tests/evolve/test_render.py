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
RENDER = [sys.executable, str(SKILL / "scripts" / "evolve.py"), "render"]
EXAMPLE = json.loads(re.search(r"```json\n(.*?)```", (SKILL / "report" / "REPORT.md").read_text("utf-8"), re.S)[1])


class RenderTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name).resolve()
        self.report = copy.deepcopy(EXAMPLE)
        self.candidate = self.report["candidates"][0]
        self.git("init", "-q")
        for evidence in self.candidate["evidence"]:
            self.write(evidence["at"].split(":")[0], "line\n" * 100)
        self.report["commit"] = self.commit()

    def git(self, *args):
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
        return subprocess.run(["git", *identity, *args], cwd=self.dir, check=True, capture_output=True, text=True).stdout.strip()

    def write(self, path, text):
        (self.dir / path).parent.mkdir(parents=True, exist_ok=True)
        (self.dir / path).write_text(text, "utf-8")

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "change")
        return self.git("rev-parse", "HEAD")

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

    def test_evidence_must_point_at_existing_lines(self):
        for at in ("internal/http/orders.go", "internal/http/orders.go:101", "missing.go:1", "internal/http/orders.go:9-3"):
            self.candidate["evidence"] = [{"at": at, "saw": "x"}]
            self.assert_rejected("candidates[0].evidence[0].at")

    def test_evidence_survives_later_edits_and_covers_uncommitted_files(self):
        (self.dir / "internal/http/orders.go").unlink()
        self.write("new.go", "one\n")
        self.candidate["evidence"].append({"at": "new.go:1", "saw": "x"})
        self.assertEqual(self.render().returncode, 0)

    def test_duplicate_ids_are_rejected(self):
        self.report["candidates"].append(copy.deepcopy(self.candidate))
        self.assert_rejected("duplicate ids")

    def add(self, id, **fields):
        self.report["candidates"].append({**copy.deepcopy(self.candidate), "id": id, **fields})

    def test_recommended_must_name_candidates(self):
        self.report["recommended"]["ids"] = ["missing"]
        self.assert_rejected("recommended.ids: required")

    def test_recommended_set_contains_prerequisites_in_order(self):
        first = self.candidate["id"]
        self.add("next", requires=[first])
        self.report["recommended"]["ids"] = ["next"]
        self.assert_rejected(f"{first} must come before next")
        self.report["recommended"]["ids"] = ["next", first]
        self.assert_rejected(f"{first} must come before next")
        self.report["recommended"]["ids"] = [first, "next"]
        self.assertEqual(self.render().returncode, 0)

    def test_recommended_set_has_no_conflicts_whichever_side_declares_them(self):
        first = self.candidate["id"]
        self.add("rival", conflicts=[first])
        for ids in ([first, "rival"], ["rival", first]):
            self.report["recommended"]["ids"] = ids
            self.assert_rejected("conflicts with")

    def test_relations_must_name_other_candidates(self):
        self.candidate["requires"] = [self.candidate["id"]]
        self.assert_rejected("candidates[0].requires")


if __name__ == "__main__":
    unittest.main()
