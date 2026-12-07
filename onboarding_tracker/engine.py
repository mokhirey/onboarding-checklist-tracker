from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta

from .models import is_contractor, parse_date


def template_applies(tpl: dict, hire: dict) -> bool:
    arrangement = (hire.get("work_arrangement") or "").lower()
    dept = hire.get("department") or ""
    laptop = (hire.get("laptop_needed") or "yes").lower() in {"yes", "true", "y", "1"}
    if tpl.get("requires_laptop") and not laptop:
        return False
    if tpl.get("fte_only") and is_contractor(hire):
        return False
    if tpl.get("contractors_only") and not is_contractor(hire):
        return False
    if tpl.get("arrangements") and arrangement not in tpl["arrangements"]:
        return False
    if tpl.get("departments") and dept not in tpl["departments"]:
        return False
    return True


def owner_email(role: str, hire: dict, config: dict) -> str:
    if role == "manager":
        return hire.get("manager_email") or ""
    if role == "buddy":
        return hire.get("buddy_email") or ""
    return config.get(f"{role}_ops_email") or config.get(f"{role}_email") or ""


def generate_tasks(hires: list[dict], rules: dict, existing: list[dict] | None = None) -> list[dict]:
    have = {t.get("task_id") for t in (existing or [])}
    config = rules["config"]
    tasks = list(existing or [])
    for hire in hires:
        start = parse_date(hire["start_date"])
        for tpl in rules["task_templates"]:
            if not template_applies(tpl, hire):
                continue
            task_id = f"{hire['employee_id']}-{tpl['id']}"
            if task_id in have:
                continue
            tasks.append(
                {
                    "task_id": task_id,
                    "employee_id": hire["employee_id"],
                    "title": tpl["title"],
                    "owner_role": tpl["owner_role"],
                    "owner_email": owner_email(tpl["owner_role"], hire, config),
                    "due_date": (start + timedelta(days=int(tpl["offset_days"]))).isoformat(),
                    "phase": tpl["phase"],
                    "status": "not_started",
                    "last_reminded": "",
                    "notes": "",
                }
            )
            have.add(task_id)
    return tasks


def _hire_blockers(hire: dict, tasks: list[dict], as_of: date, holidays: dict[str, str]) -> list[str]:
    blockers: list[str] = []
    if not hire.get("manager_email") and not hire.get("manager_name"):
        blockers.append("missing_manager")
    start_raw = hire.get("start_date") or ""
    if start_raw:
        start = parse_date(start_raw)
        holiday = holidays.get(start.isoformat())
        if holiday:
            blockers.append("holiday_start")
        if start.weekday() >= 5:
            blockers.append("weekend_start")
    hire_overdue = [
        t
        for t in tasks
        if t["employee_id"] == hire["employee_id"]
        and t.get("due_date")
        and parse_date(t["due_date"]) < as_of
        and (t.get("status") or "not_started").lower() not in {"done", "complete"}
    ]
    if hire_overdue:
        blockers.append(f"{len(hire_overdue)} overdue task(s)")
    return blockers


def build_dashboard(
    hires: list[dict],
    tasks: list[dict],
    sessions: list[dict],
    as_of: date,
    rules: dict | None = None,
) -> dict:
    holidays = ((rules or {}).get("config") or {}).get("holidays") or {}
    by_status: dict[str, int] = defaultdict(int)
    for hire in hires:
        by_status[hire.get("status") or "unknown"] += 1

    overdue = due_soon = done = open_ = blocked = 0
    for task in tasks:
        status = (task.get("status") or "not_started").lower()
        if status in {"done", "complete"}:
            done += 1
            continue
        if status == "blocked":
            blocked += 1
        open_ += 1
        if not task.get("due_date"):
            continue
        due = parse_date(task["due_date"])
        if due < as_of:
            overdue += 1
        elif (due - as_of).days <= 2:
            due_soon += 1

    readiness = []
    for hire in hires:
        mine = [t for t in tasks if t["employee_id"] == hire["employee_id"] and t.get("phase") == "pre-start"]
        finished = [t for t in mine if (t.get("status") or "").lower() in {"done", "complete"}]
        pct = "n/a" if not mine else f"{round(len(finished) / len(mine) * 100)}%"
        readiness.append(
            {
                "employee_id": hire["employee_id"],
                "name": hire.get("full_name", ""),
                "start_date": hire.get("start_date", ""),
                "readiness": pct,
                "blockers": "; ".join(_hire_blockers(hire, tasks, as_of, holidays)) or "—",
            }
        )

    missing = [s for s in sessions if not s.get("facilitator_email")]
    return {
        "as_of": as_of.isoformat(),
        "hires_by_status": dict(by_status),
        "tasks": {"open": open_, "overdue": overdue, "due_soon": due_soon, "done": done, "blocked": blocked},
        "readiness": readiness,
        "missing_facilitators": missing,
    }


def build_reminders(tasks: list[dict], hires: list[dict], as_of: date, days_ahead: int = 2) -> list[dict]:
    by_id = {h["employee_id"]: h for h in hires}
    reminders = []
    for task in tasks:
        if (task.get("status") or "not_started").lower() in {"done", "complete"}:
            continue
        if not task.get("due_date"):
            continue
        due = parse_date(task["due_date"])
        overdue = due < as_of
        if not overdue and (due - as_of).days > days_ahead:
            continue
        hire = by_id.get(task["employee_id"], {})
        when = f"overdue as of {due.isoformat()}" if overdue else f"due {due.isoformat()}"
        name = hire.get("full_name") or task["employee_id"]
        reminders.append(
            {
                "task_id": task["task_id"],
                "employee_id": task["employee_id"],
                "owner_email": task.get("owner_email", ""),
                "kind": "overdue" if overdue else "upcoming",
                "subject": f"{'OVERDUE' if overdue else 'Upcoming'}: {task['title']} — {name}",
                "body": (
                    f'This is a reminder that "{task["title"]}" for {name} is {when}.\n\n'
                    f"Owner: {task.get('owner_email') or task.get('owner_role')}\n"
                    f"Phase: {task.get('phase')}\n"
                    f"Status: {task.get('status') or 'not_started'}\n\n"
                    "DRAFT / tracker reminder. Review before acting. Not sent to a real inbox in this local demo."
                ),
            }
        )
    return reminders
