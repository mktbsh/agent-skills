"""The loop across runs: brief, record, and what history demands of a new report."""

import unittest

from fixture import RepositoryTest

FIRST, SECOND = "20261213-1200", "20261219-1200"


class HistoryTest(RepositoryTest):
    def setUp(self):
        super().setUp()
        self.id = self.candidate["id"]
        self.key = f"{FIRST}/{self.id}"
        self.ok(self.render(FIRST))

    def ok(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def fails(self, result, message):
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(message, result.stderr)

    def record(self, event, *args, **kwargs):
        return self.evolve("record", event, self.key, *args, **kwargs)

    def brief(self):
        return self.ok(self.evolve("brief"))

    def rename(self, id):
        self.candidate["id"] = id
        self.report["recommended"]["ids"] = [id]

    def land(self):
        self.write("guard_test.go", "test\n")
        commit = self.commit()
        self.ok(self.record("selected"))
        self.ok(self.record("landed", "--commit", commit, "--guard", "guard_test.go"))

    def test_empty_history_is_not_an_error(self):
        (self.store / f"{FIRST}.json").unlink()
        self.assertIn("runs: 0", self.brief())

    def test_brief_names_candidates_without_their_solutions(self):
        out = self.brief()
        self.assertIn(self.key, out)
        self.assertNotIn(self.candidate["solution"], out)

    def test_brief_lists_later_changes_to_a_landed_candidate(self):
        self.land()
        self.assertIn("no later change", self.brief())
        self.write("internal/http/orders.go", "changed\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "fix the discount again")
        self.assertIn("later change:", self.brief())
        self.assertIn("fix the discount again", self.brief())

    def test_brief_reports_a_guard_that_disappeared(self):
        self.land()
        self.ok(self.record("held", "--note", "no regressions"))
        self.assertNotIn("Lost guards", self.brief())
        (self.dir / "guard_test.go").unlink()
        self.assertIn("guard_test.go is gone", self.brief())

    def test_brief_says_when_a_landing_is_not_in_head(self):
        self.git("checkout", "-qb", "side")
        self.land()
        self.git("checkout", "-q", "-")
        self.assertIn("is not in HEAD", self.brief())

    def test_recurring_cause_needs_an_explanation_and_a_guard(self):
        self.land()
        self.rename("another-entry-point")
        self.candidate["guard"] = {"kind": "none", "what": "x"}
        self.fails(self.render(SECOND), "candidates[0].recurs")
        self.candidate["recurs"] = "Only HTTP was covered."
        self.fails(self.render(SECOND), "a recurring cause needs a guard")
        self.candidate["guard"] = {"kind": "type", "what": "x"}
        self.ok(self.render(SECOND))
        self.assertIn(f"{self.candidate['cause']} RECURRING", self.brief())

    def test_open_cause_is_not_a_recurrence(self):
        self.rename("another-entry-point")
        self.ok(self.render(SECOND))
        self.assertNotIn("RECURRING", self.brief())

    def test_rejected_candidate_needs_a_reason_to_return(self):
        self.fails(self.record("rejected"), "requires --note")
        self.ok(self.record("rejected", "--note", "one caller only"))
        self.fails(self.render(SECOND), "one caller only")
        self.candidate["reopens"] = "A second caller exists."
        self.ok(self.render(SECOND))

    def test_rerendering_a_run_ignores_its_own_outcome(self):
        self.land()
        self.ok(self.render(FIRST))

    def test_landing_needs_a_commit_and_its_guard(self):
        self.fails(self.record("landed", "--commit", "HEAD"), "cannot follow proposed")
        self.ok(self.record("selected"))
        self.fails(self.record("landed"), "requires --commit, --guard")
        self.fails(self.record("landed", "--commit", "nope", "--guard", "internal/http/orders.go"), "git rev-parse")
        self.fails(self.record("landed", "--commit", "HEAD", "--guard", "nope.go"), "no such file")

    def test_unknown_candidate_is_rejected(self):
        self.key = f"{FIRST}/nope"
        self.fails(self.record("selected"), "no such candidate")

    def test_linked_worktrees_share_the_history(self):
        linked = self.dir.parent / "linked"
        self.git("worktree", "add", "-q", str(linked))
        self.ok(self.record("selected", cwd=linked))
        self.assertIn("Selected, not landed", self.brief())
        stray = linked / f"{SECOND}.json"
        stray.write_text("{}")
        self.fails(self.evolve("render", str(stray), cwd=linked), f"write reports to {self.store}")

    def test_damaged_ledger_is_reported_by_line(self):
        self.ok(self.record("selected"))
        with (self.store / "ledger.jsonl").open("a") as f:
            f.write("{broken\n")
        self.fails(self.evolve("brief"), "ledger.jsonl:2")

    def test_delegated_runs_do_not_count_as_user_decisions(self):
        self.rename("other")
        self.ok(self.render(SECOND))
        self.ok(self.record("selected"))
        self.key = f"{SECOND}/other"
        self.ok(self.record("selected", "--delegated"))
        self.assertIn("runs: 2 (1 decided by the user)", self.brief())

    def test_brief_is_the_same_from_a_subdirectory(self):
        self.land()
        self.write("internal/http/orders.go", "changed\n")
        self.git("commit", "-qam", "fix the discount again")
        self.assertEqual(self.ok(self.evolve("brief", cwd=self.dir / "internal")), self.brief())

    def test_notes_may_hold_any_text(self):
        self.ok(self.record("rejected", "--note", "a\u2028b\u0085c\nd"))
        self.brief()

    def test_guard_must_be_inside_the_repository(self):
        (self.dir.parent / "outside.go").write_text("x\n")
        self.ok(self.record("selected"))
        for guard in ("../outside.go", str(self.dir.parent / "outside.go")):
            self.fails(self.record("landed", "--commit", "HEAD", "--guard", guard), "inside the repository")

    def test_proposal_older_than_the_landing_is_not_a_recurrence(self):
        self.rename("before-landing")
        self.ok(self.render(SECOND))
        self.land()
        self.assertNotIn("RECURRING", self.brief())

    def test_newer_run_of_the_same_id_replaces_an_open_one(self):
        self.ok(self.record("deferred", "--note", "x", "--until", "y"))
        self.ok(self.render(SECOND))
        self.key = f"{SECOND}/{self.id}"
        self.land()
        self.assertNotIn("## Deferred", self.brief())

    def test_repository_without_commits(self):
        self.git("update-ref", "-d", "HEAD")
        self.ok(self.render(FIRST))
        self.brief()

    def test_worktrees_of_a_bare_repository_share_the_history(self):
        bare = self.dir.parent / "bare.git"
        self.git("clone", "-q", "--bare", str(self.dir), str(bare))
        places = set()
        for name in ("a", "b"):
            tree = self.dir.parent / name
            self.git("-C", str(bare), "worktree", "add", "-q", str(tree), "-b", name)
            places.add(self.ok(self.evolve("brief", cwd=tree)).splitlines()[0])
        self.assertEqual(len(places), 1)

    def test_damaged_files_are_reported_without_a_traceback(self):
        ledger = self.store / "ledger.jsonl"
        for damage in (b"\xff\n", b"[]\n", b'{"candidate": [], "event": "selected"}\n',
                       f'{{"candidate": "{self.key}", "event": "rejected"}}\n'.encode()):
            ledger.write_bytes(damage)
            result = self.evolve("brief")
            self.fails(result, "ledger.jsonl")
            self.assertNotIn("Traceback", result.stderr)
        ledger.unlink()
        (self.store / "20260102-0000.json").mkdir()
        self.brief()

    def test_brief_points_at_changed_areas_no_run_has_cited(self):
        self.write("internal/http/refunds.go", "x\n")
        self.commit()
        section = self.brief().split("## Changed often, never cited")[1]
        self.assertIn("internal/http/refunds.go", section)
        self.assertNotIn("internal/http/orders.go", section)

    def test_events_of_a_missing_report_do_not_block_the_rest(self):
        self.ok(self.record("selected"))
        (self.store / f"{FIRST}.json").unlink()
        self.assertIn(f"{self.key}: selected", self.brief())

    def test_old_format_reports_are_listed_not_fatal(self):
        (self.store / "20260101-0000.json").write_text('{"top": {}}')
        self.assertIn("20260101-0000.json", self.brief())


if __name__ == "__main__":
    unittest.main()
