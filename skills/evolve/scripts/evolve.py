"""Validate and render evolve reports."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # the installed skill directory stays free of build output

import report as reports  # noqa: E402


def cmd_render(args: argparse.Namespace) -> int:
    try:
        report = json.loads(args.report.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"{args.report}: {e}", file=sys.stderr)
        return 2
    errors = reports.validate(report)
    if errors:
        print(f"{args.report}: invalid report", *errors, sep="\n  ", file=sys.stderr)
        return 1

    out = args.report.resolve().with_suffix(".html")
    tmp = out.with_suffix(".html.tmp")
    tmp.write_text(reports.render(report), encoding="utf-8")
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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("render", help="validate a report JSON and write the HTML next to it")
    p.add_argument("report", type=Path)
    p.add_argument("--open", action="store_true", help="open the HTML in the default browser")
    p.set_defaults(run=cmd_render)
    args = parser.parse_args()
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
