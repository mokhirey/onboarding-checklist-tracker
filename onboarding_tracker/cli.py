from __future__ import annotations

import argparse
import sys
from datetime import date, datetime
from pathlib import Path

from .engine import build_dashboard, build_reminders, generate_tasks
from .loaders import load_rules, read_csv
from .render import write_outputs

PACKAGE_ROOT = Path(__file__).resolve().parent.parent
DATA = PACKAGE_ROOT / "data"
DEFAULT_OUTPUT = PACKAGE_ROOT / "output"
RULES_PATH = PACKAGE_ROOT / "config" / "rules.json"


def _parse_date(value: str) -> date:
    return datetime.strptime(value, "%Y-%m-%d").date()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Build onboarding checklists, a status dashboard, and reminder previews from a new-hire CSV."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run_p = sub.add_parser("run", help="Read CSVs and write the dashboard to an output folder.")
    run_p.add_argument("--data", type=Path, default=DATA, help="Folder with fake_new_hires.csv and optional task/session files.")
    run_p.add_argument("--output", "-o", type=Path, default=DEFAULT_OUTPUT)
    run_p.add_argument(
        "--as-of",
        type=_parse_date,
        default=None,
        help="Planning date (YYYY-MM-DD). Defaults to today. Use a fixed date for demos and tests.",
    )
    run_p.add_argument("--rules", type=Path, default=RULES_PATH)

    demo_p = sub.add_parser("demo", help="Run the bundled synthetic sample and print a short summary.")
    demo_p.add_argument("--output", "-o", type=Path, default=DEFAULT_OUTPUT)

    return parser


def _execute(data_dir: Path, output_path: Path, as_of: date, rules_path: Path) -> int:
    hires_path = data_dir / "fake_new_hires.csv"
    if not hires_path.exists():
        print(f"Input not found: {hires_path}", file=sys.stderr)
        return 1
    rules = load_rules(rules_path)
    hires = read_csv(hires_path)
    sessions_path = data_dir / "fake_sessions.csv"
    sessions = read_csv(sessions_path) if sessions_path.exists() else []
    existing_path = data_dir / "fake_tasks.csv"
    existing = read_csv(existing_path) if existing_path.exists() else []
    tasks = generate_tasks(hires, rules, existing)
    write_outputs(hires, tasks, sessions, as_of, output_path, rules)
    model = build_dashboard(hires, tasks, sessions, as_of, rules)
    reminders = build_reminders(
        tasks, hires, as_of, int(rules["config"].get("reminder_days_ahead", 2))
    )
    blockers = sum(1 for row in model["readiness"] if row["blockers"] != "—")
    print(f"Loaded {len(hires)} new hire(s), {len(tasks)} task(s), {len(sessions)} session(s).")
    print(f"Planned as of {as_of.isoformat()}")
    print(f"Tasks: {model['tasks']}")
    print(f"People with blockers: {blockers}")
    print(f"Reminder previews: {len(reminders)} (not sent)")
    print(f"Sessions missing a facilitator: {len(model['missing_facilitators'])}")
    print(f"Wrote {output_path / 'dashboard.md'}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "demo":
        return _execute(DATA, args.output, date(2026, 1, 9), RULES_PATH)
    as_of = args.as_of or date.today()
    return _execute(args.data, args.output, as_of, args.rules)


if __name__ == "__main__":
    raise SystemExit(main())
