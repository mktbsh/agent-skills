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
DEPENDENCIES = {"in-process", "local-substitutable", "ports-and-adapters", "mock"}
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
DOUBLE_LABEL = re.compile(r"-\.[^\n|>]*[^\s.\-|>][^\n|>]*\.->[ \t]*\|")
CANDIDATE_TEXT = ("title", "problem", "solution", "invariant", "tradeoff", "before", "after")
CANDIDATE_KEYS = {"id", "strength", "dependency", "files", "wins", "adr", *CANDIDATE_TEXT}


def validate(report: object) -> list[str]:
    if not isinstance(report, dict):
        return ["top level must be an object"]
    errors = [f"{k}: required non-empty string" for k in ("repo", "date", "scope") if not _text(report.get(k))]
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
        if c.get("dependency") not in DEPENDENCIES:
            errors.append(f"{at}.dependency: one of {sorted(DEPENDENCIES)}")
        for k in ("files", "wins"):
            v = c.get(k)
            if not isinstance(v, list) or not v or not all(_text(x) for x in v):
                errors.append(f"{at}.{k}: required non-empty list of strings")
        if "adr" in c and not _text(c["adr"]):
            errors.append(f"{at}.adr: non-empty string when present")
        errors += [f"{at}.{k}: unknown field" for k in sorted(c.keys() - CANDIDATE_KEYS)]
    dupes = sorted({i for i in ids if isinstance(i, str) and ids.count(i) > 1})
    if dupes:
        errors.append(f"candidates: duplicate ids {dupes}")
    top = report.get("top")
    if not isinstance(top, dict) or not _text(top.get("why")):
        errors.append("top.why: required non-empty string")
    if not isinstance(top, dict) or top.get("id") not in ids:
        errors.append("top.id: must name a candidate id")
    return errors


def render(report: dict) -> str:
    viewer = VIEWER.read_text(encoding="utf-8")
    if viewer.count(PLACEHOLDER) != 1:
        raise SystemExit(f"{VIEWER}: expected exactly one {PLACEHOLDER}")
    data = json.dumps(report, ensure_ascii=False).replace("<", "\\u003c")
    return viewer.replace(PLACEHOLDER, data)


def _text(v: object) -> bool:
    return isinstance(v, str) and v.strip() != ""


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
