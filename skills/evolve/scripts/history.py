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
# event -> the fields it must carry
REQUIRED = {
    "selected": (),
    "rejected": ("note",),
    "deferred": ("note", "until"),
    "landed": ("commits",),
    "held": ("note",),
    "recurred": ("note",),
}
OPTIONS = {"commits": "--commit", "note": "--note", "until": "--until", "guard": "--guard"}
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
        # Every worktree shares one history: in the main worktree, or in the git directory of a bare repository or
        # a submodule, whose main worktree cannot be derived from it.
        common = Path(_git("rev-parse", "--path-format=absolute", "--git-common-dir"))
        self.dir = common.parent / ".context" / "evolve" if common.name == ".git" else common / "evolve"
        self.ledger = self.dir / "ledger.jsonl"
        self.candidates: dict[str, Candidate] = {}
        self.unreadable: list[str] = []
        self.orphans: list[str] = []
        for path in sorted(self.dir.glob("*.json")):
            if not RUN.match(path.stem) or not path.is_file():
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
        # Not splitlines(): a note may hold U+2028 and other characters it treats as line ends.
        for n, line in enumerate(self.ledger.read_bytes().removesuffix(b"\n").split(b"\n"), 1):
            try:
                event = json.loads(line)
                key = event["candidate"]
                if event["event"] not in TRANSITIONS:
                    raise ValueError(f"unknown event {event['event']}")
                missing = [k for k in ("at", *REQUIRED[event["event"]]) if not event.get(k)]
                if missing:
                    raise ValueError(f"{event['event']} without {', '.join(missing)}")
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
        fields = {"commits": commits, "guard": guard, "note": note, "until": until}
        required = [*REQUIRED[event]]
        if event == "landed" and candidate.data["guard"]["kind"] != "none":
            required.append("guard")
        missing = [OPTIONS[k] for k in required if not fields[k]]
        if missing:
            raise HistoryError(f"{event} requires {', '.join(missing)}")
        shas = [_git("rev-parse", "--verify", "--quiet", "--end-of-options", f"{c}^{{commit}}") for c in commits]
        if guard and (Path(guard).is_absolute() or ".." in Path(guard).parts):
            raise HistoryError(f"--guard {guard}: must be a path inside the repository, relative to its root")
        if guard and not (self.root / guard).is_file():
            raise HistoryError(f"--guard {guard}: no such file under {self.root}")
        now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
        entry = {"at": now, "candidate": key, "event": event, **fields, "commits": shas, "delegated": delegated}
        entry = {k: v for k, v in entry.items() if v}
        # One O_APPEND write per event, so parallel worktrees cannot interleave lines.
        fd = os.open(self.ledger, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            os.write(fd, (json.dumps(entry, ensure_ascii=False) + "\n").encode())
        finally:
            os.close(fd)
        return entry

    def brief(self) -> str:
        """Facts for the next run: earlier ids, causes and outcomes, without the text of the solutions."""
        self.dir.mkdir(parents=True, exist_ok=True)
        # A later proposal under the same id replaces an earlier one that never landed.
        newest = {c.data["id"]: c for c in self.candidates.values()}
        by_state = defaultdict(list)
        for c in self.candidates.values():
            if c.state in DELIVERED or newest[c.data["id"]] is c:
                by_state[c.state].append(c)
        sections = [
            ("Awaiting a verdict: record held or recurred", ["\n".join(self._landing(c)) for c in by_state["landed"]]),
            ("Lost guards", [f"{c.key}: {c.last('landed')['guard']} is gone" for c in by_state["held"]
                             if not self._guard_present(c)]),
            ("Causes seen so far: reuse the slug when it fits", self._causes()),
            ("Files cited by more than one run", self._revisited()),
            ("Selected, not landed", [f"{c.key} [{c.data['cause']}]" for c in by_state["selected"]]),
            ("Deferred", [f"{c.key} [{c.data['cause']}] until: {c.last('deferred')['until']}"
                          for c in by_state["deferred"]]),
            ("Undecided", [f"{c.key} [{c.data['cause']}]" for c in by_state["proposed"]]),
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
            self._git("merge-base", "--is-ancestor", last, "HEAD")
        except HistoryError:
            return [*lines, f"  - landing commit {last[:9]} is not in HEAD: unmerged, rebased or squashed"]
        log = self._git("log", "--reverse", "--format=%h %s", f"{last}..HEAD", "--", *paths).splitlines() if paths else []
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
        cited = {f for c in self.candidates.values() for f in c.files}
        if not cited or not self._git("rev-list", "--all", "--max-count=1"):
            return []
        churn = Counter(self._git("log", f"--since={CHURN_WINDOW}", "--format=", "--name-only").splitlines())
        files = [(f, n) for f, n in churn.most_common() if f and f not in cited and (self.root / f).is_file()]
        return [f"{f}: {n} commits" for f, n in files[:12]]

    def _score(self) -> str:
        cs = list(self.candidates.values())
        states = Counter(c.state for c in cs)
        decided = {c.run for c in cs for e in c.events
                     if e["event"] in {"selected", "rejected", "deferred"} and not e.get("delegated")}
        return (f"runs: {len({c.run for c in cs})} ({len(decided)} decided by the user), "
                f"landed: {sum(states[s] for s in DELIVERED)}, of which held: {states['held']}, "
                f"recurred: {states['recurred']}")

    def _git(self, *args: str) -> str:
        return _git("-C", str(self.root), *args)


def _recurred(cs: list[Candidate]) -> bool:
    # check() demands "recurs" exactly when a fix for the cause had landed before the report was rendered.
    return any(c.state == "recurred" or "recurs" in c.data for c in cs)


def _git(*args: str) -> str:
    result = subprocess.run(["git", "-c", "core.quotePath=false", *args], capture_output=True, text=True,
                            errors="replace", check=False)
    if result.returncode != 0:
        raise HistoryError(f"git {' '.join(args)}: {result.stderr.strip() or 'failed'}")
    return result.stdout.strip()
