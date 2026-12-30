"""Remember what evolve runs in this repository found, and what became of it."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # the installed skill directory stays free of build output

import report as reports  # noqa: E402
from history import RUN, TRANSITIONS, History, HistoryError  # noqa: E402


def cmd_render(args: argparse.Namespace) -> int:
    history = History()
    if args.report.resolve().parent != history.dir.resolve() or not RUN.match(args.report.stem):
        raise HistoryError(f"{args.report}: write reports to {history.dir}/<YYYYMMDD-HHMM>.json")
    try:
        report = json.loads(args.report.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"{args.report}: {e}", file=sys.stderr)
        return 2
    errors = reports.validate(report) or [
        *reports.missing_evidence(report), *history.check(args.report.stem, report)]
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


def cmd_brief(args: argparse.Namespace) -> int:
    print(History().brief())
    return 0


def cmd_record(args: argparse.Namespace) -> int:
    entry = History().record(args.event, args.candidate, commits=args.commit, guard=args.guard, note=args.note,
                             until=args.until, delegated=args.delegated)
    print(json.dumps(entry, ensure_ascii=False))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("brief", help="print what earlier runs left for this one")
    p.set_defaults(run=cmd_brief)
    p = commands.add_parser("render", help="validate a report JSON and write the HTML next to it")
    p.add_argument("report", type=Path)
    p.add_argument("--open", action="store_true", help="open the HTML in the default browser")
    p.set_defaults(run=cmd_render)
    p = commands.add_parser("record", help="append what happened to a candidate")
    p.add_argument("event", choices=TRANSITIONS)
    p.add_argument("candidate", metavar="run/id")
    p.add_argument("--commit", action="append", default=[], help="landed: each commit, oldest first; repeatable")
    p.add_argument("--guard", help="landed: repository path of the test, type or rule that prevents recurrence")
    p.add_argument("--note", help="rejected, deferred, held, recurred: the reason or the observation")
    p.add_argument("--until", help="deferred: the condition that brings it back")
    p.add_argument("--delegated", action="store_true", help="decided under delegation, not by the user")
    p.set_defaults(run=cmd_record)
    args = parser.parse_args()
    try:
        return args.run(args)
    except HistoryError as e:
        print(e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
