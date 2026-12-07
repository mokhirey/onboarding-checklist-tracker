# Onboarding checklist tracker

A small Python tool — and a matching Google Apps Script for Sheets — that turns a new-hire list into checklists, a status dashboard, and reminder previews.

The people in `data/` are made up. This does not talk to a real HRIS, Slack, or inbox.

## Problem

When several people start in the same week, the work lives in a few different places: a laptop that still needs to ship, a session with no facilitator, a start date that landed on a holiday. It is easy to miss one of those until Monday morning.

I wanted one place I could open mid-week, see what is still open, and notice the blockers before they stall someone's first day.

## What it does

It reads a new-hire CSV (the kind you export from an HRIS like Rippling), plus an optional task list and a session list, and then:

- Builds a role-aware checklist for each person — full-time vs contractor, office vs remote, Engineering vs Sales vs Finance
- Opens the usual pre-start work: Google Workspace and Slack, a laptop in MDM when one is needed, a badge or a remote kit, and department tools such as GitHub or Salesforce
- Flags blockers I actually care about: a missing manager, a weekend or holiday start, overdue tasks, and a session with no facilitator
- Writes a dashboard, reminder previews (not sent), a weekly cohort view, and a checklist file per person

The Apps Script in `apps_script/` is the same logic for a Google Sheet. Email sending stays off unless you flip a flag on the Config tab.

It is not connected to a production system. It just writes files you can read.

## How to run

Python 3.11+ is enough. No third-party packages.

```bash
cd onboarding-checklist-tracker

# Bundled synthetic demo (plans as of 2026-01-09)
python3 -m onboarding_tracker demo

# Or point it at your own folder and a planning date
python3 -m onboarding_tracker run \
  --data data \
  --output output \
  --as-of 2026-01-09

python3 -m unittest discover -s tests -v
```

Output lands in `output/`. Start with `output/dashboard.md` and `output/cohort_view.md`, then open a folder like `output/EMP-1001/`.

To try the Sheet version: copy `apps_script/` into a spreadsheet-bound Apps Script project, run **Set up tabs**, then **Load sample (fake) data**. Leave `send_emails` set to FALSE until you are comfortable with the reminder previews.

If you swap in a real export, keep it out of git and match the column names in `data/README.md`.

## Result

I ran the bundled demo as of January 9, 2026 against six fake January hires and a small session list. This is what the tool actually produced — not a production metric:

- 112 tasks across the six people, with checklists that differ in the ways they should (the contractor does not get equity or benefits enrollment; Sales gets Salesforce instead of GitHub; remote hires get a ship kit instead of a badge)
- Priya Shah already has four early pre-start tasks marked done, so her readiness is 33% rather than zero. Three later pre-start tasks still show as overdue
- 22 tasks are overdue as of January 9, and the reminder file drafts 45 notes to the owners — still not sent
- Morgan Patel is flagged for a missing manager
- Chris Alvarez is set to start on Martin Luther King Jr. Day (January 19, 2026)
- Session SES-02 ("Tools and security" on January 12) has a backup facilitator but no primary, so it appears on the dashboard and in the weekly cohort view

If you install the Apps Script and load the sample data, you should see the same structure in the Dashboard tab.
