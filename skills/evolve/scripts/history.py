"""What earlier evolve runs in this repository proposed, and what became of it.

Reports are immutable. ledger.jsonl is append-only. Every state is computed from the two.
"""

import datetime
import json
import os
import re
import subprocess
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import report as reports

RUN = re.compile(r"^\d{8}-\d{4}$")
# event -> the states it may follow
TRANSITIONS = {
    "selected": {"proposed", "deferred", "rejected"},
    "rejected": {"proposed", "deferred", "selected"},
    "deferred": {"proposed", "selected"},
    "landed": {"selected"},
    "held": {"landed", "held"},
    "recurred": {"landed", "held"},
}
DELIVERED = {"landed", "held", "recurred"}
CHURN_WINDOW = "6 months ago"


class HistoryError(Exception):
    pass


@dataclass
class Candidate:
    run: str
    data: dict
    events: list[dict] = field(default_factory=list)

    @property
    def key(self) -> str:
        return f"{self.run}/{self.data['id']}"

    @property
    def state(self) -> str:
        return self.events[-1]["event"] if self.events else "proposed"

    @property
    def files(self) -> list[str]:
        return sorted({e["at"].rsplit(":", 1)[0] for e in self.data["evidence"]})

    def last(self, event: str) -> dict:
        return next((e for e in reversed(self.events) if e["event"] == event), {})


class History:
    def __init__(self) -> None:
        self.root = Path(_git("rev-parse", "--show-toplevel"))
        # Linked worktrees share one history, kept in the main worktree.
        common = Path(_git("rev-parse", "--path-format=absolute", "--git-common-dir"))
        self.dir = (common.parent if common.name == ".git" else self.root) / ".context" / "evolve"
        self.ledger = self.dir / "ledger.jsonl"
        self.candidates: dict[str, Candidate] = {}
        self.unreadable: list[str] = []
        self.orphans: list[str] = []
        for path in sorted(self.dir.glob("*.json")):
            if not RUN.match(path.stem):
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except ValueError:
                data = None
            if reports.validate(data):
                self.unreadable.append(path.name)
                continue
            for c in data["candidates"]:
                candidate = Candidate(path.stem, c)
                self.candidates[candidate.key] = candidate
        self._replay()

    def _replay(self) -> None:
        if not self.ledger.exists():
            return
        for n, line in enumerate(self.ledger.read_text(encoding="utf-8").splitlines(), 1):
            try:
                event = json.loads(line)
                key = event["candidate"]
                if event["event"] not in TRANSITIONS:
                    raise ValueError(f"unknown event {event['event']}")
                candidate = self.candidates.get(key)
                if candidate is None:
                    self.orphans.append(f"{key}: {event['event']}")
                    continue
                if candidate.state not in TRANSITIONS[event["event"]]:
                    raise ValueError(f"{event['event']} cannot follow {candidate.state}")
            except (ValueError, KeyError, TypeError) as e:
                raise HistoryError(f"{self.ledger}:{n}: unusable event: {e!r}") from e
            candidate.events.append(event)

    def before(self, run: str) -> list[Candidate]:
        return [c for c in self.candidates.values() if c.run < run]

    def check(self, run: str, report: dict) -> list[str]:
        """What earlier runs demand of a new report."""
        errors = []
        earlier = self.before(run)
        for i, c in enumerate(report["candidates"]):
            fixed = [p.key for p in earlier if p.data["cause"] == c["cause"] and p.state in DELIVERED]
            if fixed and "recurs" not in c:
                errors.append(f"candidates[{i}].recurs: {c['cause']} was already addressed by {', '.join(fixed)}; "
                              "say why that did not end it")
            if fixed and c["guard"]["kind"] == "none":
                errors.append(f"candidates[{i}].guard: a recurring cause needs a guard")
            same = [p for p in earlier if p.data["id"] == c["id"]]
            if same and same[-1].state == "rejected" and "reopens" not in c:
                errors.append(f"candidates[{i}].reopens: {same[-1].key} was rejected "
                              f"({same[-1].last('rejected')['note']}); say what changed")
        return errors

    def record(self, event: str, key: str, *, commits: list[str], guard: str | None, note: str | None,
               until: str | None, delegated: bool) -> dict:
        candidate = self.candidates.get(key)
        if candidate is None:
            raise HistoryError(f"{key}: no such candidate; use <run>/<id>")
        if candidate.state not in TRANSITIONS[event]:
            raise HistoryError(f"{key}: {event} cannot follow {candidate.state}")
        needs_guard = event == "landed" and candidate.data["guard"]["kind"] != "none"
        required = {
            "--commit": event == "landed" and not commits,
            "--guard": needs_guard and not guard,
            "--note": event in {"rejected", "deferred", "held", "recurred"} and not note,
            "--until": event == "deferred" and not until,
        }
        missing = [name for name, is_missing in required.items() if is_missing]
        if missing:
            raise HistoryError(f"{event} requires {', '.join(missing)}")
        shas = [_git("rev-parse", "--verify", "--quiet", "--end-of-options", f"{c}^{{commit}}") for c in commits]
        if guard and not (self.root / guard).is_file():
            raise HistoryError(f"--guard {guard}: no such file under {self.root}")
        now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
        entry = {"at": now, "candidate": key, "event": event, "commits": shas, "guard": guard, "note": note,
                 "until": until, "delegated": delegated}
        entry = {k: v for k, v in entry.items() if v}
        # One O_APPEND write per event, so parallel worktrees cannot interleave lines.
        fd = os.open(self.ledger, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            os.write(fd, (json.dumps(entry, ensure_ascii=False) + "\n").encode())
        finally:
            os.close(fd)
        return entry

    def brief(self) -> str:
        """Facts for the next run. Names earlier candidates and causes, never their solutions."""
        cs = list(self.candidates.values())
        by_state = defaultdict(list)
        for c in cs:
            by_state[c.state].append(c)
        # A later proposal under the same id replaces an earlier undecided one.
        newest = {c.data["id"]: c for c in cs}
        undecided = [c for c in by_state["proposed"] if newest[c.data["id"]] is c]
        sections = [
            ("Awaiting a verdict: record held or recurred", ["\n".join(self._landing(c)) for c in by_state["landed"]]),
            ("Lost guards", [f"{c.key}: {c.last('landed')['guard']} is gone" for c in by_state["held"]
                             if not self._guard_present(c)]),
            ("Causes seen so far: reuse the slug when it fits", self._causes()),
            ("Files cited by more than one run", self._revisited()),
            ("Selected, not landed", [f"{c.key} [{c.data['cause']}]" for c in by_state["selected"]]),
            ("Deferred", [f"{c.key} [{c.data['cause']}] until: {c.last('deferred')['until']}"
                          for c in by_state["deferred"]]),
            ("Undecided", [f"{c.key} [{c.data['cause']}]" for c in undecided]),
            ("Rejected", [f"{c.key}: {c.last('rejected')['note']}" for c in by_state["rejected"]]),
            ("Changed often, never cited", self._unexplored()),
            ("Reports not in the current format: read them once yourself", self.unreadable),
            ("Ledger events whose report is missing or unreadable", self.orphans),
        ]
        lines = [f"history: {self.dir}", self._score()]
        for title, items in sections:
            if items:
                lines += ["", f"## {title}", *(f"- {item}" for item in items)]
        return "\n".join(lines)

    def _guard_present(self, c: Candidate) -> bool:
        guard = c.last("landed").get("guard")
        return guard is None or (self.root / guard).is_file()

    def _landing(self, c: Candidate) -> list[str]:
        landed = c.last("landed")
        guard = landed.get("guard")
        status = "none" if guard is None else guard if self._guard_present(c) else f"{guard} (GONE)"
        lines = [f"{c.key} [{c.data['cause']}] guard: {status}; verify: {c.data['verify']}"]
        last = landed["commits"][-1]
        paths = [p for p in [*c.files, *([guard] if guard else [])] if not p.startswith(("/", "~"))]
        try:
            _git("merge-base", "--is-ancestor", last, "HEAD")
        except HistoryError:
            return [*lines, f"  - landing commit {last[:9]} is not in HEAD: unmerged, rebased or squashed"]
        log = _git("log", "--reverse", "--format=%h %s", f"{last}..HEAD", "--", *paths).splitlines() if paths else []
        lines += [f"  - later change: {entry}" for entry in log[:8]]
        if len(log) > 8:
            lines.append(f"  - and {len(log) - 8} more recent")
        return lines if log else [*lines, "  - no later change to the cited files or the guard"]

    def _causes(self) -> list[str]:
        groups = defaultdict(list)
        for c in self.candidates.values():
            groups[c.data["cause"]].append(c)
        items = []
        for cause, cs in sorted(groups.items(), key=lambda g: -len({c.run for c in g[1]})):
            mark = " RECURRING" if _recurred(cs) else ""
            items.append(f"{cause}{mark}: " + ", ".join(f"{c.key} ({c.state})" for c in cs))
        return items

    def _revisited(self) -> list[str]:
        runs = defaultdict(set)
        for c in self.candidates.values():
            for f in c.files:
                runs[f].add(c.run)
        return [f"{f}: {', '.join(sorted(r))}" for f, r in sorted(runs.items(), key=lambda x: -len(x[1])) if len(r) > 1]

    def _unexplored(self) -> list[str]:
        cited = {str(Path(f).parent) for c in self.candidates.values() for f in c.files}
        if not cited:
            return []
        churn = Counter()
        for commit in _git("log", f"--since={CHURN_WINDOW}", "--format=%x00", "--name-only").split("\0"):
            churn.update({str(Path(f).parent) for f in commit.splitlines() if f})
        dirs = [(d, n) for d, n in churn.most_common() if d != "." and d not in cited and (self.root / d).is_dir()]
        return [f"{d}: {n} commits" for d, n in dirs[:8]]

    def _score(self) -> str:
        cs = list(self.candidates.values())
        delivered = [c for c in cs if c.state in DELIVERED]
        held = sum(c.state == "held" for c in cs)
        # A run costs the user one decision, however many candidates it settles.
        decisions = {c.run for c in cs for e in c.events
                     if e["event"] in {"selected", "rejected", "deferred"} and not e.get("delegated")}
        rate = f"{held / len(decisions):.1f}" if decisions else "n/a"
        return (f"runs: {len({c.run for c in cs})}, landed: {len(delivered)}, held: {held}, "
                f"recurred: {sum(c.state == 'recurred' for c in cs)}, held per user decision: {rate}")


def _recurred(cs: list[Candidate]) -> bool:
    return any(c.state == "recurred" for c in cs) or any(
        a.state in DELIVERED and a.run < b.run for a in cs for b in cs)


def _git(*args: str) -> str:
    result = subprocess.run(["git", "-c", "core.quotePath=false", *args], capture_output=True, text=True,
                            errors="replace", check=False)
    if result.returncode != 0:
        raise HistoryError(f"git {' '.join(args)}: {result.stderr.strip() or 'failed'}")
    return result.stdout.strip()
