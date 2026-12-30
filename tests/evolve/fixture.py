"""A throwaway repository holding the report documented in REPORT.md."""

import copy
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "skills" / "evolve"
EVOLVE = [sys.executable, str(SKILL / "scripts" / "evolve.py")]
EXAMPLE = json.loads(re.search(r"```json\n(.*?)```", (SKILL / "report" / "REPORT.md").read_text("utf-8"), re.S)[1])


class RepositoryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name).resolve() / "repo"
        self.store = self.dir / ".context" / "evolve"
        self.store.mkdir(parents=True)
        self.report = copy.deepcopy(EXAMPLE)
        self.candidate = self.report["candidates"][0]
        self.git("init", "-q")
        for evidence in self.candidate["evidence"]:
            self.write(evidence["at"].split(":")[0], "line\n" * 100)
        self.write(".gitignore", ".context/\n")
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

    def evolve(self, *args, cwd=None):
        return subprocess.run([*EVOLVE, *args], capture_output=True, text=True, cwd=cwd or self.dir)

    def render(self, run="20261230-1200"):
        path = self.store / f"{run}.json"
        path.write_text(json.dumps(self.report), "utf-8")
        return self.evolve("render", str(path))
