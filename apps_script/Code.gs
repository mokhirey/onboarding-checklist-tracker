/**
 * Sheets-based onboarding checklist tracker.
 *
 * Import these files into a Google Apps Script bound to a spreadsheet
 * (or paste them into Extensions > Apps Script). Then run setupTracker
 * once to create the tabs. Sample rows created by loadSampleData are
 * FAKE and use @example.com addresses.
 *
 * Email sending is off unless you set send_emails to TRUE on the Config tab.
 */

var SHEETS = {
  config: 'Config',
  newHires: 'NewHires',
  tasks: 'Tasks',
  sessions: 'Sessions',
  dashboard: 'Dashboard',
  log: 'ReminderLog'
};

function onOpen() {
  SpreadsheetApp.getUi()
    .createMenu('Onboarding tracker')
    .addItem('Set up tabs', 'setupTracker')
    .addItem('Load sample (fake) data', 'loadSampleData')
    .addItem('Generate missing tasks', 'generateMissingTasks')
    .addItem('Refresh dashboard', 'refreshDashboard')
    .addItem('Send / preview reminders', 'sendDailyReminders')
    .addSeparator()
    .addItem('Install daily trigger (8am)', 'installDailyTrigger')
    .addToUi();
}

function setupTracker() {
  var ss = SpreadsheetApp.getActive();
  _ensureSheet_(ss, SHEETS.config, [
    ['key', 'value'],
    ['send_emails', 'FALSE'],
    ['reminder_days_ahead', '2'],
    ['people_ops_email', 'people-ops@example.com'],
    ['it_email', 'it@example.com'],
    ['workplace_email', 'workplace@example.com']
  ]);
  _ensureSheet_(ss, SHEETS.newHires, [[
    'employee_id', 'full_name', 'personal_email', 'work_email', 'start_date',
    'department', 'title', 'employment_type', 'work_arrangement', 'location',
    'manager_name', 'manager_email', 'buddy_name', 'buddy_email', 'laptop_needed',
    'status', 'cohort_week', 'notes'
  ]]);
  _ensureSheet_(ss, SHEETS.tasks, [[
    'task_id', 'employee_id', 'title', 'owner_role', 'owner_email', 'due_date',
    'phase', 'status', 'last_reminded', 'notes'
  ]]);
  _ensureSheet_(ss, SHEETS.sessions, [[
    'session_id', 'cohort_week', 'session_name', 'session_date', 'start_time',
    'facilitator_email', 'backup_facilitator_email', 'room', 'status'
  ]]);
  _ensureSheet_(ss, SHEETS.dashboard, [['Dashboard — run "Refresh dashboard" from the Onboarding tracker menu']]);
  _ensureSheet_(ss, SHEETS.log, [['timestamp', 'task_id', 'employee_id', 'owner_email', 'subject', 'preview']]);
  ss.toast('Tracker tabs are ready.');
}

function loadSampleData() {
  setupTracker();
  var ss = SpreadsheetApp.getActive();
  if (ss.getSheetByName(SHEETS.newHires).getLastRow() > 1) {
    ss.toast('NewHires already has data; not overwriting.');
    return;
  }
  var hires = [
    ['EMP-1001', 'Priya Shah', 'priya.shah.demo@example.com', 'priya.shah@example.com', '2026-01-12', 'Engineering', 'Software Engineer', 'full_time', 'office', 'San Francisco', 'Alex Chen', 'alex.chen@example.com', 'Samira Ortiz', 'samira.ortiz@example.com', 'yes', 'pre-arrival', '2026-01-12', 'FAKE demo row'],
    ['EMP-1002', 'Sam Okonkwo', 'sam.okonkwo.demo@example.com', 'sam.okonkwo@example.com', '2026-01-12', 'Sales', 'Account Executive', 'full_time', 'hybrid', 'New York', 'Elena Vasquez', 'elena.vasquez@example.com', 'Chris Park', 'chris.park@example.com', 'yes', 'pre-arrival', '2026-01-12', 'FAKE demo row'],
    ['EMP-1004', 'Riley Nguyen', 'riley.nguyen.demo@example.com', 'riley.nguyen@example.com', '2026-01-14', 'Engineering', 'Software Engineer', 'contractor', 'remote', '', 'Alex Chen', 'alex.chen@example.com', 'Samira Ortiz', 'samira.ortiz@example.com', 'yes', 'pre-arrival', '2026-01-12', 'FAKE contractor remote start'],
    ['EMP-1005', 'Morgan Patel', 'morgan.patel.demo@example.com', 'morgan.patel@example.com', '2026-01-20', 'Research', 'Research Assistant', 'full_time', 'office', 'San Francisco', '', '', '', '', 'yes', 'pre-arrival', '2026-01-19', 'FAKE — manager missing on purpose'],
    ['EMP-1006', 'Chris Alvarez', 'chris.alvarez.demo@example.com', 'chris.alvarez@example.com', '2026-01-19', 'Finance', 'Finance Analyst', 'full_time', 'remote', '', 'Dana Brooks', 'dana.brooks@example.com', 'Jordan Hale', 'jordan.hale@example.com', 'yes', 'pre-arrival', '2026-01-19', 'FAKE — start date is a holiday'],
    ['EMP-1007', 'Avery Brooks', 'avery.brooks.demo@example.com', 'avery.brooks@example.com', '2026-01-12', 'Engineering', 'Engineering Manager', 'full_time', 'hybrid', 'Seattle', 'Alex Chen', 'alex.chen@example.com', 'Samira Ortiz', 'samira.ortiz@example.com', 'yes', 'pre-arrival', '2026-01-12', 'FAKE demo row']
  ];
  ss.getSheetByName(SHEETS.newHires).getRange(2, 1, hires.length, hires[0].length).setValues(hires);
  var sessions = [
    ['SES-01', '2026-01-12', 'Welcome and culture', '2026-01-12', '09:20', 'people-ops@example.com', 'alex.chen@example.com', 'SF-2A', 'scheduled'],
    ['SES-02', '2026-01-12', 'Tools and security', '2026-01-12', '09:45', '', 'it@example.com', 'SF-2A', 'scheduled'],
    ['SES-03', '2026-01-19', 'Welcome and culture', '2026-01-19', '09:20', 'people-ops@example.com', '', 'Virtual', 'needs_review']
  ];
  ss.getSheetByName(SHEETS.sessions).getRange(2, 1, sessions.length, sessions[0].length).setValues(sessions);
  generateMissingTasks();
}

function generateMissingTasks() {
  var ss = SpreadsheetApp.getActive();
  var rules = getRules();
  var hires = _readObjects_(ss.getSheetByName(SHEETS.newHires));
  var tasksSheet = ss.getSheetByName(SHEETS.tasks);
  var existing = _readObjects_(tasksSheet);
  var have = {};
  existing.forEach(function(t) { have[t.task_id] = true; });
  var config = _readConfig_(ss);
  var added = [];
  hires.forEach(function(hire) {
    var templates = _templatesFor_(rules, hire);
    templates.forEach(function(tpl) {
      var taskId = hire.employee_id + '-' + tpl.id;
      if (have[taskId]) return;
      added.push([
        taskId,
        hire.employee_id,
        tpl.title,
        tpl.owner_role,
        _ownerEmail_(tpl.owner_role, hire, config),
        _addDays_(hire.start_date, tpl.offset_days),
        tpl.phase,
        'not_started',
        '',
        ''
      ]);
    });
  });
  if (added.length) {
    tasksSheet.getRange(tasksSheet.getLastRow() + 1, 1, added.length, added[0].length).setValues(added);
  }
  refreshDashboard();
  ss.toast('Added ' + added.length + ' task(s).');
}

function refreshDashboard() {
  var ss = SpreadsheetApp.getActive();
  var asOf = new Date();
  var rules = getRules();
  var model = buildDashboardModel(_readObjects_(ss.getSheetByName(SHEETS.newHires)),
                                  _readObjects_(ss.getSheetByName(SHEETS.tasks)),
                                  _readObjects_(ss.getSheetByName(SHEETS.sessions)),
                                  asOf,
                                  rules);
  var sheet = ss.getSheetByName(SHEETS.dashboard);
  sheet.clear();
  var rows = [['Onboarding dashboard'], ['Refreshed', asOf]].concat(model.rows);
  sheet.getRange(1, 1, rows.length, rows[0].length).setValues(rows);
}

/**
 * Sends reminder emails only if Config.send_emails is TRUE.
 * Otherwise writes previews to ReminderLog.
 */
function sendDailyReminders() {
  var ss = SpreadsheetApp.getActive();
  var config = _readConfig_(ss);
  var asOf = new Date();
  var tasks = _readObjects_(ss.getSheetByName(SHEETS.tasks));
  var hires = _indexBy_(_readObjects_(ss.getSheetByName(SHEETS.newHires)), 'employee_id');
  var ahead = Number(config.reminder_days_ahead || 2);
  var reminders = buildReminders(tasks, hires, asOf, ahead);
  var logSheet = ss.getSheetByName(SHEETS.log);
  var send = String(config.send_emails).toUpperCase() === 'TRUE';
  var taskSheet = ss.getSheetByName(SHEETS.tasks);
  var taskRows = _readObjects_(taskSheet);
  reminders.forEach(function(rem) {
    if (send && rem.owner_email) {
      MailApp.sendEmail(rem.owner_email, rem.subject, rem.body);
    }
    logSheet.appendRow([asOf, rem.task_id, rem.employee_id, rem.owner_email, rem.subject, rem.body]);
    taskRows.forEach(function(t, i) {
      if (t.task_id === rem.task_id) {
        taskSheet.getRange(i + 2, 9).setValue(asOf);
      }
    });
  });
  refreshDashboard();
  ss.toast((send ? 'Sent ' : 'Previewed ') + reminders.length + ' reminder(s).');
}

function installDailyTrigger() {
  ScriptApp.getProjectTriggers().forEach(function(t) {
    if (t.getHandlerFunction() === 'sendDailyReminders') {
      ScriptApp.deleteTrigger(t);
    }
  });
  ScriptApp.newTrigger('sendDailyReminders').timeBased().everyDays(1).atHour(8).create();
}

function _isContractor_(hire) {
  var emp = String(hire.employment_type || '').toLowerCase();
  return emp === 'contractor' || emp === 'contract' || emp === 'contingent';
}

function _templatesFor_(rules, hire) {
  var arrangement = String(hire.work_arrangement || '').toLowerCase();
  var dept = hire.department || '';
  var laptop = String(hire.laptop_needed || 'yes').toLowerCase();
  var laptopNeeded = laptop === 'yes' || laptop === 'true' || laptop === 'y' || laptop === '1';
  var contractor = _isContractor_(hire);
  return (rules.task_templates || []).filter(function(tpl) {
    if (tpl.requires_laptop && !laptopNeeded) return false;
    if (tpl.fte_only && contractor) return false;
    if (tpl.contractors_only && !contractor) return false;
    if (tpl.arrangements && tpl.arrangements.indexOf(arrangement) === -1) return false;
    if (tpl.departments && tpl.departments.indexOf(dept) === -1) return false;
    return true;
  });
}

function _ownerEmail_(role, hire, config) {
  if (role === 'manager') return hire.manager_email || '';
  if (role === 'buddy') return hire.buddy_email || '';
  if (role === 'people') return config.people_ops_email || '';
  if (role === 'it') return config.it_email || '';
  if (role === 'workplace') return config.workplace_email || '';
  if (role === 'finance') return config.people_ops_email || '';
  return '';
}

function _addDays_(start, offset) {
  var d = (start instanceof Date) ? new Date(start.getTime()) : new Date(start);
  d.setDate(d.getDate() + Number(offset));
  return Utilities.formatDate(d, Session.getScriptTimeZone() || 'America/Los_Angeles', 'yyyy-MM-dd');
}

function buildDashboardModel(hires, tasks, sessions, asOf, rules) {
  var holidays = ((rules || {}).config || {}).holidays || {};
  var rows = [['', ''], ['New hires by status', 'count']];
  var statusCounts = {};
  hires.forEach(function(h) {
    var s = h.status || 'unknown';
    statusCounts[s] = (statusCounts[s] || 0) + 1;
  });
  Object.keys(statusCounts).forEach(function(k) { rows.push([k, statusCounts[k]]); });

  var overdue = 0, dueSoon = 0, done = 0, open = 0, blocked = 0;
  tasks.forEach(function(t) {
    var st = (t.status || 'not_started').toLowerCase();
    if (st === 'done' || st === 'complete') { done += 1; return; }
    if (st === 'blocked') blocked += 1;
    open += 1;
    var due = t.due_date ? new Date(t.due_date) : null;
    if (due && _startOfDay_(due) < _startOfDay_(asOf)) overdue += 1;
    else if (due && _dateDiffDays_(asOf, due) <= 2) dueSoon += 1;
  });
  rows.push(['', '']);
  rows.push(['Tasks', 'count']);
  rows.push(['open', open]);
  rows.push(['overdue', overdue]);
  rows.push(['due in next 2 days', dueSoon]);
  rows.push(['done', done]);
  rows.push(['blocked', blocked]);

  rows.push(['', '']);
  rows.push(['Hire readiness (pre-start tasks done / pre-start tasks)', '']);
  rows.push(['employee_id', 'name', 'start_date', 'readiness', 'blockers']);
  hires.forEach(function(h) {
    var mine = tasks.filter(function(t) { return t.employee_id === h.employee_id && t.phase === 'pre-start'; });
    var finished = mine.filter(function(t) {
      var st = (t.status || '').toLowerCase();
      return st === 'done' || st === 'complete';
    }).length;
    var readiness = mine.length ? Math.round((finished / mine.length) * 100) + '%' : 'n/a';
    var blockers = [];
    if (!h.manager_email && !h.manager_name) blockers.push('missing_manager');
    var startKey = (h.start_date instanceof Date)
      ? Utilities.formatDate(h.start_date, Session.getScriptTimeZone() || 'America/Los_Angeles', 'yyyy-MM-dd')
      : String(h.start_date || '').slice(0, 10);
    if (holidays[startKey]) blockers.push('holiday_start');
    var startDate = h.start_date ? new Date(h.start_date) : null;
    if (startDate && startDate.getDay && (startDate.getDay() === 0 || startDate.getDay() === 6)) {
      blockers.push('weekend_start');
    }
    var hireOverdue = tasks.filter(function(t) {
      return t.employee_id === h.employee_id && t.due_date &&
        _startOfDay_(new Date(t.due_date)) < _startOfDay_(asOf) &&
        (t.status || 'not_started').toLowerCase() !== 'done' &&
        (t.status || '').toLowerCase() !== 'complete';
    }).length;
    if (hireOverdue) blockers.push(hireOverdue + ' overdue task(s)');
    rows.push([h.employee_id, h.full_name, h.start_date, readiness, blockers.join('; ') || '—']);
  });

  rows.push(['', '']);
  rows.push(['Sessions missing a facilitator', '']);
  var missing = (sessions || []).filter(function(s) { return !s.facilitator_email; });
  if (!missing.length) {
    rows.push(['none', '']);
  } else {
    missing.forEach(function(s) {
      rows.push([s.session_id || '', s.session_name + ' on ' + s.session_date]);
    });
  }
  return { rows: rows, overdue: overdue, dueSoon: dueSoon, done: done, open: open, blocked: blocked, missingFacilitators: missing.length };
}

function buildReminders(tasks, hiresById, asOf, daysAhead) {
  var reminders = [];
  tasks.forEach(function(t) {
    var st = (t.status || 'not_started').toLowerCase();
    if (st === 'done' || st === 'complete') return;
    if (!t.due_date) return;
    var due = new Date(t.due_date);
    var days = _dateDiffDays_(asOf, due);
    var overdue = _startOfDay_(due) < _startOfDay_(asOf);
    if (!overdue && days > daysAhead) return;
    var hire = hiresById[t.employee_id] || {};
    var when = overdue ? ('overdue as of ' + _iso_(due)) : ('due ' + _iso_(due));
    reminders.push({
      task_id: t.task_id,
      employee_id: t.employee_id,
      owner_email: t.owner_email,
      kind: overdue ? 'overdue' : 'upcoming',
      subject: (overdue ? 'OVERDUE: ' : 'Upcoming: ') + t.title + ' — ' + (hire.full_name || t.employee_id),
      body: 'This is a reminder that "' + t.title + '" for ' + (hire.full_name || t.employee_id) +
            ' is ' + when + '.\n\nOwner: ' + (t.owner_email || t.owner_role) +
            '\nPhase: ' + t.phase + '\nStatus: ' + (t.status || 'not_started') +
            '\n\nDRAFT / tracker reminder. Review before acting.'
    });
  });
  return reminders;
}

function _ensureSheet_(ss, name, headerAndMaybeRows) {
  var sheet = ss.getSheetByName(name);
  if (!sheet) sheet = ss.insertSheet(name);
  if (sheet.getLastRow() === 0 && headerAndMaybeRows) {
    sheet.getRange(1, 1, headerAndMaybeRows.length, headerAndMaybeRows[0].length).setValues(headerAndMaybeRows);
  }
  return sheet;
}

function _readObjects_(sheet) {
  var values = sheet.getDataRange().getValues();
  if (values.length < 2) return [];
  var headers = values[0].map(function(h) { return String(h).trim(); });
  var out = [];
  for (var i = 1; i < values.length; i++) {
    var row = values[i];
    if (!row.join('').trim()) continue;
    var obj = {};
    headers.forEach(function(h, idx) {
      var val = row[idx];
      if (val instanceof Date) {
        obj[h] = Utilities.formatDate(val, Session.getScriptTimeZone() || 'America/Los_Angeles', 'yyyy-MM-dd');
      } else {
        obj[h] = val;
      }
    });
    out.push(obj);
  }
  return out;
}

function _readConfig_(ss) {
  var rows = _readObjects_(ss.getSheetByName(SHEETS.config));
  var config = {};
  rows.forEach(function(r) { config[r.key] = r.value; });
  var defaults = getRules().config || {};
  Object.keys(defaults).forEach(function(k) {
    if (config[k] === undefined || config[k] === '') config[k] = defaults[k];
  });
  return config;
}

function _indexBy_(rows, key) {
  var out = {};
  rows.forEach(function(r) { out[r[key]] = r; });
  return out;
}

function _startOfDay_(d) {
  var x = new Date(d.getTime());
  x.setHours(0, 0, 0, 0);
  return x;
}

function _dateDiffDays_(from, to) {
  return Math.round((_startOfDay_(to) - _startOfDay_(from)) / (24 * 60 * 60 * 1000));
}

function _iso_(d) {
  return Utilities.formatDate(d, Session.getScriptTimeZone() || 'America/Los_Angeles', 'yyyy-MM-dd');
}
