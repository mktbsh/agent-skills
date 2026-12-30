"""Validate an evolve report JSON and render it into a standalone HTML next to it."""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

VIEWER = Path(__file__).resolve().parent.parent / "report" / "viewer.html"
PLACEHOLDER = "/*REPORT_JSON*/"
STRENGTHS = {"strong", "worth-exploring", "speculative"}
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
LOCATION = re.compile(r"^(?P<path>.+?):(?P<start>\d+)(?:-(?P<end>\d+))?$")
DOUBLE_LABEL = re.compile(r"-\.[^\n|>]*[^\s.\-|>][^\n|>]*\.->[ \t]*\|")
CANDIDATE_TEXT = ("title", "problem", "solution", "invariant", "tradeoff", "verify", "before", "after")
CANDIDATE_KEYS = {"id", "strength", "evidence", "wins", "adr", "requires", "conflicts", *CANDIDATE_TEXT}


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
        if not isinstance(c.get("id"), str) or not SLUG.match(c["id"]):
            errors.append(f"{at}.id: lowercase slug required")
        ids.append(c.get("id"))
        errors += [f"{at}.{k}: required non-empty string" for k in CANDIDATE_TEXT if not _text(c.get(k))]
        errors += [
            f"{at}.{k}: a dotted arrow takes one label: write -.text.->, not -.leak.->|text|"
            for k in ("before", "after")
            if _text(c.get(k)) and DOUBLE_LABEL.search(c[k])
        ]
        if c.get("strength") not in STRENGTHS:
            errors.append(f"{at}.strength: one of {sorted(STRENGTHS)}")
        if not _texts(c.get("wins")) or not c["wins"]:
            errors.append(f"{at}.wins: required non-empty list of strings")
        errors += [f"{at}.{e}" for e in _validate_evidence(c.get("evidence"), report.get("commit"))]
        if "adr" in c and not _text(c["adr"]):
            errors.append(f"{at}.adr: non-empty string when present")
        errors += [f"{at}.{k}: unknown field" for k in sorted(c.keys() - CANDIDATE_KEYS)]
    dupes = sorted({i for i in ids if isinstance(i, str) and ids.count(i) > 1})
    if dupes:
        errors.append(f"candidates: duplicate ids {dupes}")
    return errors + _validate_relations(candidates, report.get("recommended"))


def _validate_evidence(evidence: object, commit: object) -> list[str]:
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
        elif int(m["end"] or m["start"]) > _line_count(m["path"], commit):
            errors.append(f"evidence[{i}].at: {e['at']} does not exist at {commit} or in the working tree")
    return errors


def _line_count(path: str, commit: object) -> int:
    root = Path(_git("rev-parse", "--show-toplevel") or ".")
    try:
        current = len((root / path).expanduser().read_bytes().splitlines())
    except OSError:
        current = 0
    committed = _git("show", f"{commit}:{path}") if _text(commit) and not str(commit).startswith("-") else None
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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--open", action="store_true", help="open the HTML in the default browser")
    args = parser.parse_args()

    try:
        report = json.loads(args.report.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        print(f"{args.report}: {e}", file=sys.stderr)
        return 2
    errors = validate(report)
    if errors:
        print(f"{args.report}: invalid report", file=sys.stderr)
        for e in errors:
            print(f"  {e}", file=sys.stderr)
        return 1

    out = args.report.resolve().with_suffix(".html")
    tmp = out.with_suffix(".html.tmp")
    tmp.write_text(render(report), encoding="utf-8")
    tmp.replace(out)
    print(out)
    if args.open:
        opener = "open" if sys.platform == "darwin" else "xdg-open"
        try:
            subprocess.run([opener, str(out)], check=False)
        except OSError as e:
            # Headless hosts have no opener; the report itself was written.
            print(f"could not open the report: {e}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
