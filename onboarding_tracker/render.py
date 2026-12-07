from __future__ import annotations

import csv
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

from .engine import build_dashboard, build_reminders
from .models import parse_date


def render_dashboard(model: dict) -> str:
    lines = [
        "# Onboarding checklist tracker",
        "",
        "_Local demo. Sample people are fake._",
        "",
        f"As of {model['as_of']}.",
        "",
        "## New hires by status",
        "",
    ]
    for status, count in model["hires_by_status"].items():
        lines.append(f"- {status}: {count}")
    t = model["tasks"]
    lines += [
        "",
        "## Tasks",
        "",
        f"- Open: {t['open']}",
        f"- Overdue: {t['overdue']}",
        f"- Due in the next 2 days: {t['due_soon']}",
        f"- Done: {t['done']}",
        f"- Blocked: {t['blocked']}",
        "",
        "## Hire readiness (pre-start tasks)",
        "",
        "| ID | Name | Start | Readiness | Blockers |",
        "| --- | --- | --- | --- | --- |",
    ]
    for row in model["readiness"]:
        lines.append(
            f"| {row['employee_id']} | {row['name']} | {row['start_date']} | {row['readiness']} | {row['blockers']} |"
        )
    lines += ["", "## Sessions missing a facilitator", ""]
    if not model["missing_facilitators"]:
        lines.append("_None._")
    else:
        for session in model["missing_facilitators"]:
            lines.append(
                f"- {session.get('session_id')} {session.get('session_name')} on {session.get('session_date')}"
            )
    lines.append("")
    return "\n".join(lines)


def render_reminders(reminders: list[dict]) -> str:
    lines = [
        "# Reminder previews",
        "",
        "_Local demo — these were not sent._",
        "",
    ]
    if not reminders:
        lines.append("_No reminders for this planning date._\n")
        return "\n".join(lines)
    for rem in reminders:
        lines += [
            f"## {rem['subject']}",
            "",
            f"To: {rem['owner_email'] or '(no owner email)'}",
            "",
            rem["body"],
            "",
        ]
    return "\n".join(lines)


def render_checklist(hire: dict, tasks: list[dict]) -> str:
    name = hire.get("full_name") or hire["employee_id"]
    lines = [
        f"# Checklist — {name}",
        "",
        f"- ID: {hire['employee_id']}",
        f"- Start: {hire.get('start_date', '')}",
        f"- Department: {hire.get('department', '')}",
        f"- Arrangement: {hire.get('work_arrangement', '')}",
        f"- Employment type: {hire.get('employment_type', '')}",
        f"- Manager: {hire.get('manager_name') or '(none listed)'}",
        "",
        "| Due | Phase | Owner | Status | Task |",
        "| --- | --- | --- | --- | --- |",
    ]
    phase_order = {"pre-start": 0, "day-1": 1, "week-1": 2}

    def sort_key(task: dict) -> tuple:
        due = task.get("due_date") or "9999-99-99"
        return (phase_order.get(task.get("phase") or "", 9), due, task.get("owner_role") or "", task.get("title") or "")

    for task in sorted(tasks, key=sort_key):
        lines.append(
            f"| {task.get('due_date', '')} | {task.get('phase', '')} | "
            f"{task.get('owner_role', '')} | {task.get('status') or 'not_started'} | {task.get('title', '')} |"
        )
    lines.append("")
    return "\n".join(lines)


def render_cohort(hires: list[dict], tasks: list[dict], sessions: list[dict], as_of: date, rules: dict) -> str:
    groups: dict[date, list[dict]] = defaultdict(list)
    for hire in hires:
        start = parse_date(hire["start_date"])
        monday = start - timedelta(days=start.weekday())
        groups[monday].append(hire)

    lines = [
        "# Weekly cohort view",
        "",
        f"_Local demo, planned as of {as_of.isoformat()}. Sample people are fake._",
        "",
    ]
    model = build_dashboard(hires, tasks, sessions, as_of, rules)
    readiness = {row["employee_id"]: row for row in model["readiness"]}
    for monday in sorted(groups):
        lines += [f"## Week of {monday.isoformat()}", ""]
        for hire in sorted(groups[monday], key=lambda h: (h.get("start_date") or "", h.get("full_name") or "")):
            row = readiness[hire["employee_id"]]
            lines.append(
                f"- **{hire.get('full_name')}** ({hire['employee_id']}) starts {hire.get('start_date')} "
                f"— pre-start readiness {row['readiness']}; blockers: {row['blockers']}"
            )
        week_sessions = [s for s in sessions if s.get("cohort_week") == monday.isoformat()]
        if week_sessions:
            lines += ["", "Sessions:"]
            for session in week_sessions:
                fac = session.get("facilitator_email") or "NO FACILITATOR"
                lines.append(
                    f"- {session.get('session_id')} {session.get('session_name')} "
                    f"on {session.get('session_date')} ({fac})"
                )
        lines.append("")
    return "\n".join(lines)


def write_outputs(
    hires: list[dict],
    tasks: list[dict],
    sessions: list[dict],
    as_of: date,
    output: Path,
    rules: dict,
) -> Path:
    output.mkdir(parents=True, exist_ok=True)
    model = build_dashboard(hires, tasks, sessions, as_of, rules)
    reminders = build_reminders(tasks, hires, as_of, int(rules["config"].get("reminder_days_ahead", 2)))
    (output / "dashboard.md").write_text(render_dashboard(model), encoding="utf-8")
    (output / "reminders.md").write_text(render_reminders(reminders), encoding="utf-8")
    (output / "cohort_view.md").write_text(render_cohort(hires, tasks, sessions, as_of, rules), encoding="utf-8")
    if tasks:
        fieldnames = list(tasks[0].keys())
        with (output / "tasks.csv").open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(tasks)
    by_emp: dict[str, list[dict]] = defaultdict(list)
    for task in tasks:
        by_emp[task["employee_id"]].append(task)
    for hire in hires:
        folder = output / hire["employee_id"]
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "checklist.md").write_text(render_checklist(hire, by_emp[hire["employee_id"]]), encoding="utf-8")
    return output
