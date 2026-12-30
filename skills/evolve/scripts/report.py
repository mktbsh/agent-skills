"""The evolve report: its JSON contract and its standalone HTML."""

import json
import re
import subprocess
from pathlib import Path

VIEWER = Path(__file__).resolve().parent.parent / "report" / "viewer.html"
PLACEHOLDER = "/*REPORT_JSON*/"
GUARDS = {"structure", "type", "test", "lint", "none"}
STRENGTHS = {"strong", "worth-exploring", "speculative"}
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
LOCATION = re.compile(r"^(?P<path>.+?):(?P<start>\d+)(?:-(?P<end>\d+))?$")
DOUBLE_LABEL = re.compile(r"-\.[^\n|>]*[^\s.\-|>][^\n|>]*\.->[ \t]*\|")
CANDIDATE_TEXT = ("title", "problem", "solution", "invariant", "tradeoff", "verify", "before", "after")
CANDIDATE_OPTIONAL_TEXT = ("adr", "recurs", "reopens")
CANDIDATE_KEYS = {"id", "cause", "strength", "evidence", "guard", "wins", *CANDIDATE_OPTIONAL_TEXT, "requires", "conflicts", *CANDIDATE_TEXT}


def validate(report: object) -> list[str]:
    if not isinstance(report, dict):
        return ["top level must be an object"]
    errors = [f"{k}: required non-empty string" for k in ("repo", "date", "commit", "scope") if not _text(report.get(k))]
    candidates = report.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        return errors + ["candidates: required non-empty list"]
    ids = []
    for i, c in enumerate(candidates):
        at = f"candidates[{i}]"
        if not isinstance(c, dict):
            errors.append(f"{at}: must be an object")
            continue
        errors += [f"{at}.{k}: lowercase slug required" for k in ("id", "cause")
                   if not isinstance(c.get(k), str) or not SLUG.match(c[k])]
        ids.append(c.get("id"))
        errors += [f"{at}.{k}: required non-empty string" for k in CANDIDATE_TEXT if not _text(c.get(k))]
        errors += [
            f"{at}.{k}: a dotted arrow takes one label: write -.text.->, not -.leak.->|text|"
            for k in ("before", "after")
            if _text(c.get(k)) and DOUBLE_LABEL.search(c[k])
        ]
        if not _text(c.get("strength")) or c["strength"] not in STRENGTHS:
            errors.append(f"{at}.strength: one of {sorted(STRENGTHS)}")
        if not _texts(c.get("wins")) or not c["wins"]:
            errors.append(f"{at}.wins: required non-empty list of strings")
        errors += [f"{at}.{e}" for e in _validate_evidence(c.get("evidence"))]
        errors += [f"{at}.{k}: non-empty string when present" for k in CANDIDATE_OPTIONAL_TEXT
                   if k in c and not _text(c[k])]
        guard = c.get("guard")
        if not isinstance(guard, dict) or guard.keys() != {"kind", "what"} or not _text(guard["what"]) \
                or not _text(guard["kind"]) or guard["kind"] not in GUARDS:
            errors.append(f"{at}.guard: must be {{\"kind\": one of {sorted(GUARDS)}, \"what\": \"...\"}}")
        errors += [f"{at}.{k}: unknown field" for k in sorted(c.keys() - CANDIDATE_KEYS)]
    dupes = sorted({i for i in ids if isinstance(i, str) and ids.count(i) > 1})
    if dupes:
        errors.append(f"candidates: duplicate ids {dupes}")
    return errors + _validate_relations(candidates, report.get("recommended"))


def _validate_evidence(evidence: object) -> list[str]:
    if not isinstance(evidence, list) or not evidence:
        return ["evidence: required non-empty list"]
    errors = []
    for i, e in enumerate(evidence):
        if not isinstance(e, dict) or e.keys() != {"at", "saw"} or not _text(e["at"]) or not _text(e["saw"]):
            errors.append(f'evidence[{i}]: must be {{"at": "path:line", "saw": "..."}}')
            continue
        m = LOCATION.match(e["at"])
        if not m or not 1 <= int(m["start"]) <= int(m["end"] or m["start"]):
            errors.append(f"evidence[{i}].at: path:line or path:from-to required")
        elif ".." in Path(m["path"]).parts:
            errors.append(f"evidence[{i}].at: relative to the repository root, or absolute when outside it")
    return errors


def missing_evidence(report: dict) -> list[str]:
    """Cited lines of a valid report that do not exist. Separate from validate: old reports outlive their code."""
    errors = []
    has_commits = _git("rev-parse", "--verify", "--quiet", "HEAD") is not None
    if has_commits and _git("rev-parse", "--verify", "--quiet", "--end-of-options", f"{report['commit']}^{{commit}}") is None:
        errors.append(f"commit: {report['commit']} is not a commit of this repository")
    for i, c in enumerate(report["candidates"]):
        for j, e in enumerate(c["evidence"]):
            m = LOCATION.match(e["at"])
            if int(m["end"] or m["start"]) > _line_count(m["path"], report["commit"]):
                errors.append(f"candidates[{i}].evidence[{j}].at: {e['at']} does not exist "
                              f"at {report['commit']} or in the working tree")
    return errors


def _line_count(path: str, commit: str) -> int:
    root = Path(_git("rev-parse", "--show-toplevel") or ".")
    try:
        current = len((root / path).expanduser().read_bytes().splitlines())
    except OSError:
        current = 0
    committed = _git("cat-file", "blob", f"{commit}:{path}") if not commit.startswith("-") else None
    return max(current, len((committed or "").splitlines()))


def _git(*args: str) -> str | None:
    result = subprocess.run(["git", *args], capture_output=True, text=True, errors="replace", check=False)
    return result.stdout.rstrip("\n") if result.returncode == 0 else None


def _validate_relations(candidates: list, recommended: object) -> list[str]:
    errors = []
    ids = {c["id"] for c in candidates if isinstance(c, dict) and _text(c.get("id"))}
    requires, conflicts = {}, set()
    for i, c in enumerate(candidates):
        if not isinstance(c, dict) or not _text(c.get("id")):
            continue
        for k in ("requires", "conflicts"):
            v = c.get(k, [])
            if not _texts(v) or not set(v) <= ids - {c["id"]}:
                errors.append(f"candidates[{i}].{k}: list of other candidate ids")
            elif k == "requires":
                requires[c["id"]] = v
            else:
                conflicts |= {frozenset((c["id"], other)) for other in v}
    if not isinstance(recommended, dict) or not _text(recommended.get("why")):
        errors.append("recommended.why: required non-empty string")
    chosen = recommended.get("ids") if isinstance(recommended, dict) else None
    if not _texts(chosen) or not chosen or len(set(chosen)) != len(chosen) or not set(chosen) <= ids:
        return errors + ["recommended.ids: required non-empty list of distinct candidate ids"]
    for i, chosen_id in enumerate(chosen):
        errors += [f"recommended.ids: {r} must come before {chosen_id}, which requires it"
                   for r in requires.get(chosen_id, []) if r not in chosen[:i]]
        errors += [f"recommended.ids: {earlier} conflicts with {chosen_id}"
                   for earlier in chosen[:i] if frozenset((earlier, chosen_id)) in conflicts]
    return errors


def render(report: dict) -> str:
    viewer = VIEWER.read_text(encoding="utf-8")
    if viewer.count(PLACEHOLDER) != 1:
        raise SystemExit(f"{VIEWER}: expected exactly one {PLACEHOLDER}")
    data = json.dumps(report, ensure_ascii=False).replace("<", "\\u003c")
    return viewer.replace(PLACEHOLDER, data)


def _text(v: object) -> bool:
    return isinstance(v, str) and v.strip() != ""


def _texts(v: object) -> bool:
    return isinstance(v, list) and all(_text(x) for x in v)
