from __future__ import annotations

from datetime import date, datetime


def parse_date(value: str | date) -> date:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    value = str(value).strip()
    return datetime.strptime(value[:10], "%Y-%m-%d").date()


def is_contractor(hire: dict) -> bool:
    return (hire.get("employment_type") or "").lower() in {"contractor", "contract", "contingent"}
