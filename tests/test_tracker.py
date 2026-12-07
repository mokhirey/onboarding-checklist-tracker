from __future__ import annotations

import tempfile
import unittest
from datetime import date
from pathlib import Path

from onboarding_tracker.engine import (
    build_dashboard,
    build_reminders,
    generate_tasks,
    template_applies,
)
from onboarding_tracker.loaders import load_rules, read_csv, rules_from_gs
from onboarding_tracker.render import write_outputs

ROOT = Path(__file__).resolve().parent.parent
AS_OF = date(2026, 1, 9)


class RulesSyncTests(unittest.TestCase):
    def test_apps_script_rules_match_json(self):
        self.assertEqual(load_rules(ROOT / "config" / "rules.json"), rules_from_gs(ROOT / "apps_script" / "Rules.gs"))


class TaskTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = load_rules(ROOT / "config" / "rules.json")
        cls.hires = {h["employee_id"]: h for h in read_csv(ROOT / "data" / "fake_new_hires.csv")}
        cls.tasks = generate_tasks(list(cls.hires.values()), cls.rules, [])

    def _ids(self, employee_id: str) -> set[str]:
        return {t["task_id"] for t in self.tasks if t["employee_id"] == employee_id}

    def test_sample_loads_six_fake_hires(self):
        self.assertEqual(len(self.hires), 6)

    def test_engineer_gets_github_not_salesforce(self):
        ids = self._ids("EMP-1001")
        self.assertIn("EMP-1001-github", ids)
        self.assertNotIn("EMP-1001-salesforce", ids)
        self.assertIn("EMP-1001-badge_desk", ids)
        self.assertNotIn("EMP-1001-remote_kit", ids)
        self.assertIn("EMP-1001-equity_grant", ids)

    def test_sales_gets_salesforce_not_github(self):
        ids = self._ids("EMP-1002")
        self.assertIn("EMP-1002-salesforce", ids)
        self.assertNotIn("EMP-1002-github", ids)

    def test_remote_contractor_skips_equity_and_badge(self):
        ids = self._ids("EMP-1004")
        self.assertIn("EMP-1004-remote_kit", ids)
        self.assertIn("EMP-1004-contractor_agreement", ids)
        self.assertNotIn("EMP-1004-badge_desk", ids)
        self.assertNotIn("EMP-1004-equity_grant", ids)
        self.assertNotIn("EMP-1004-benefits_enroll", ids)
        self.assertNotIn("EMP-1004-payroll_setup", ids)

    def test_finance_gets_finance_systems(self):
        ids = self._ids("EMP-1006")
        self.assertIn("EMP-1006-finance_systems", ids)
        self.assertNotIn("EMP-1006-github", ids)

    def test_existing_status_is_preserved(self):
        existing = [
            {
                "task_id": "EMP-1001-confirm_start",
                "employee_id": "EMP-1001",
                "title": "Confirm start date and work location",
                "owner_role": "people",
                "owner_email": "people-ops@example.com",
                "due_date": "2026-01-02",
                "phase": "pre-start",
                "status": "done",
                "last_reminded": "",
                "notes": "",
            }
        ]
        tasks = generate_tasks([self.hires["EMP-1001"]], self.rules, existing)
        confirm = next(t for t in tasks if t["task_id"] == "EMP-1001-confirm_start")
        self.assertEqual(confirm["status"], "done")

    def test_template_filter_helper(self):
        equity = next(t for t in self.rules["task_templates"] if t["id"] == "equity_grant")
        self.assertTrue(template_applies(equity, self.hires["EMP-1001"]))
        self.assertFalse(template_applies(equity, self.hires["EMP-1004"]))


class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = load_rules(ROOT / "config" / "rules.json")
        cls.hires = read_csv(ROOT / "data" / "fake_new_hires.csv")
        existing = read_csv(ROOT / "data" / "fake_tasks.csv")
        cls.tasks = generate_tasks(cls.hires, cls.rules, existing)
        cls.sessions = read_csv(ROOT / "data" / "fake_sessions.csv")
        cls.model = build_dashboard(cls.hires, cls.tasks, cls.sessions, AS_OF, cls.rules)
        cls.reminders = build_reminders(cls.tasks, cls.hires, AS_OF, 2)

    def test_morgan_missing_manager(self):
        morgan = next(r for r in self.model["readiness"] if r["employee_id"] == "EMP-1005")
        self.assertIn("missing_manager", morgan["blockers"])

    def test_chris_holiday_start(self):
        chris = next(r for r in self.model["readiness"] if r["employee_id"] == "EMP-1006")
        self.assertIn("holiday_start", chris["blockers"])

    def test_priya_readiness_is_partial(self):
        priya = next(r for r in self.model["readiness"] if r["employee_id"] == "EMP-1001")
        self.assertNotEqual(priya["readiness"], "0%")
        self.assertNotEqual(priya["readiness"], "n/a")
        self.assertTrue(priya["readiness"].endswith("%"))
        # Four early tasks are done; later pre-start tasks can still be overdue as of Jan 9.
        self.assertIn("overdue", priya["blockers"])

    def test_overdue_tasks_exist_as_of_jan_9(self):
        self.assertGreater(self.model["tasks"]["overdue"], 0)
        self.assertTrue(any(r["kind"] == "overdue" for r in self.reminders))
        self.assertEqual(self.model["tasks"]["done"], 4)

    def test_session_missing_facilitator(self):
        ids = {s["session_id"] for s in self.model["missing_facilitators"]}
        self.assertIn("SES-02", ids)
        self.assertNotIn("SES-01", ids)

    def test_writes_dashboard_checklists_and_reminders(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = write_outputs(self.hires, self.tasks, self.sessions, AS_OF, Path(tmp), self.rules)
            dash = (out / "dashboard.md").read_text(encoding="utf-8")
            self.assertIn("Morgan Patel", dash)
            self.assertIn("holiday_start", dash)
            self.assertIn("SES-02", dash)
            rem = (out / "reminders.md").read_text(encoding="utf-8")
            self.assertIn("not sent", rem.lower())
            self.assertTrue((out / "EMP-1001" / "checklist.md").exists())
            cohort = (out / "cohort_view.md").read_text(encoding="utf-8")
            self.assertIn("Week of 2026-01-12", cohort)
            self.assertIn("Chris Alvarez", cohort)


if __name__ == "__main__":
    unittest.main()
