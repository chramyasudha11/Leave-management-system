CREATE TABLE IF NOT EXISTS employees (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'employee' CHECK (role IN ('admin', 'manager', 'employee')),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS leave_types (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    annual_days INTEGER NOT NULL CHECK (annual_days >= 0),
    description TEXT DEFAULT '',
    policy_version INTEGER NOT NULL DEFAULT 1 CHECK(policy_version >= 1),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
);

CREATE TABLE IF NOT EXISTS leave_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_id INTEGER NOT NULL REFERENCES employees(id),
    leave_type_id INTEGER NOT NULL REFERENCES leave_types(id),
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    total_days INTEGER NOT NULL CHECK (total_days > 0),
    reason TEXT NOT NULL,
    resubmitted_from_id INTEGER REFERENCES leave_requests(id) ON DELETE SET NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected', 'cancelled')),
    manager_comment TEXT DEFAULT '',
    reviewed_by INTEGER REFERENCES employees(id),
    reviewed_at TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (end_date >= start_date)
);

CREATE INDEX IF NOT EXISTS idx_leave_employee ON leave_requests(employee_id);
CREATE INDEX IF NOT EXISTS idx_leave_status ON leave_requests(status);
CREATE INDEX IF NOT EXISTS idx_leave_dates ON leave_requests(start_date, end_date);

CREATE TABLE IF NOT EXISTS notifications (id INTEGER PRIMARY KEY AUTOINCREMENT, employee_id INTEGER NOT NULL REFERENCES employees(id) ON DELETE CASCADE, title TEXT NOT NULL, message TEXT NOT NULL, target_url TEXT NOT NULL DEFAULT '', is_read INTEGER NOT NULL DEFAULT 0 CHECK (is_read IN (0,1)), created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS idx_notifications_employee ON notifications(employee_id, is_read, created_at);

CREATE TABLE IF NOT EXISTS holidays (id INTEGER PRIMARY KEY AUTOINCREMENT, holiday_date TEXT NOT NULL UNIQUE, name TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS idx_holidays_date ON holidays(holiday_date);

CREATE TABLE IF NOT EXISTS audit_logs (id INTEGER PRIMARY KEY AUTOINCREMENT, actor_id INTEGER REFERENCES employees(id) ON DELETE SET NULL, action TEXT NOT NULL, entity_type TEXT NOT NULL, entity_id INTEGER, details TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_logs(created_at);

CREATE TABLE IF NOT EXISTS teams (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 name TEXT NOT NULL UNIQUE COLLATE NOCASE,
 manager_id INTEGER NOT NULL REFERENCES employees(id),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS team_members (
 team_id INTEGER NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
 employee_id INTEGER NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
 assigned_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(team_id,employee_id)
);
CREATE INDEX IF NOT EXISTS idx_team_members_employee ON team_members(employee_id);

CREATE TABLE IF NOT EXISTS approval_delegations (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 manager_id INTEGER NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
 delegate_id INTEGER NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
 starts_on TEXT NOT NULL,
 ends_on TEXT NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CHECK (ends_on >= starts_on),
 CHECK (manager_id <> delegate_id),
 UNIQUE(manager_id,delegate_id,starts_on,ends_on)
);
CREATE INDEX IF NOT EXISTS idx_delegations_active ON approval_delegations(delegate_id,starts_on,ends_on);

CREATE TABLE IF NOT EXISTS leave_blackout_periods (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 name TEXT NOT NULL,
 start_date TEXT NOT NULL,
 end_date TEXT NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CHECK(end_date >= start_date)
);
CREATE INDEX IF NOT EXISTS idx_blackout_dates ON leave_blackout_periods(start_date,end_date);

CREATE TABLE IF NOT EXISTS leave_type_limits (
 leave_type_id INTEGER PRIMARY KEY REFERENCES leave_types(id) ON DELETE CASCADE,
 min_days INTEGER NOT NULL DEFAULT 1 CHECK(min_days >= 1),
 max_days INTEGER NOT NULL DEFAULT 365 CHECK(max_days >= min_days)
);

CREATE TABLE IF NOT EXISTS leave_balance_adjustments (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 employee_id INTEGER NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
 leave_type_id INTEGER NOT NULL REFERENCES leave_types(id) ON DELETE CASCADE,
 balance_year INTEGER NOT NULL,
 adjustment_days INTEGER NOT NULL CHECK(adjustment_days <> 0),
 reason TEXT NOT NULL,
 created_by INTEGER REFERENCES employees(id),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_balance_adjustments_employee_year ON leave_balance_adjustments(employee_id,leave_type_id,balance_year);


CREATE TABLE IF NOT EXISTS leave_cancellation_requests (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 leave_request_id INTEGER NOT NULL REFERENCES leave_requests(id) ON DELETE CASCADE,
 employee_id INTEGER NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
 reason TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected')),
 reviewer_comment TEXT NOT NULL DEFAULT '',
 reviewed_by INTEGER REFERENCES employees(id),
 reviewed_at TEXT,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_cancellation_requests_status ON leave_cancellation_requests(status,created_at);
CREATE INDEX IF NOT EXISTS idx_cancellation_requests_employee ON leave_cancellation_requests(employee_id,created_at);


CREATE TABLE IF NOT EXISTS leave_carry_forward_runs (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 source_year INTEGER NOT NULL,
 target_year INTEGER NOT NULL,
 carry_forward_cap INTEGER NOT NULL CHECK(carry_forward_cap >= 0),
 created_by INTEGER REFERENCES employees(id),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(source_year,target_year),
 CHECK(target_year=source_year+1)
);


CREATE TABLE IF NOT EXISTS leave_type_request_rules (
 leave_type_id INTEGER PRIMARY KEY REFERENCES leave_types(id) ON DELETE CASCADE,
 minimum_notice_days INTEGER NOT NULL DEFAULT 0 CHECK(minimum_notice_days BETWEEN 0 AND 365),
 maximum_advance_days INTEGER NOT NULL DEFAULT 3650 CHECK(maximum_advance_days BETWEEN 1 AND 3650)
);


CREATE TABLE IF NOT EXISTS leave_escalations (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 leave_request_id INTEGER NOT NULL UNIQUE REFERENCES leave_requests(id) ON DELETE CASCADE,
 escalated_by INTEGER REFERENCES employees(id),
 status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','resolved')),
 admin_comment TEXT NOT NULL DEFAULT '',
 resolved_by INTEGER REFERENCES employees(id),
 resolved_at TEXT,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_leave_escalations_status ON leave_escalations(status,created_at);


CREATE TABLE IF NOT EXISTS leave_blackout_rules (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 name TEXT NOT NULL,
 start_date TEXT NOT NULL,
 end_date TEXT NOT NULL,
 leave_type_id INTEGER REFERENCES leave_types(id) ON DELETE CASCADE,
 team_id INTEGER REFERENCES teams(id) ON DELETE CASCADE,
 created_by INTEGER REFERENCES employees(id),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CHECK(end_date >= start_date),
 CHECK(length(trim(name)) > 0)
);
CREATE INDEX IF NOT EXISTS idx_targeted_blackout_dates ON leave_blackout_rules(start_date,end_date,leave_type_id,team_id);


CREATE TABLE IF NOT EXISTS leave_request_comments (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 leave_request_id INTEGER NOT NULL REFERENCES leave_requests(id) ON DELETE CASCADE,
 author_id INTEGER REFERENCES employees(id) ON DELETE SET NULL,
 body TEXT NOT NULL CHECK(length(trim(body)) BETWEEN 1 AND 1000),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_leave_request_comments ON leave_request_comments(leave_request_id,created_at,id);


CREATE TABLE IF NOT EXISTS team_coverage_policies (
 team_id INTEGER PRIMARY KEY REFERENCES teams(id) ON DELETE CASCADE,
 max_concurrent_leave INTEGER NOT NULL CHECK(max_concurrent_leave BETWEEN 1 AND 100),
 updated_by INTEGER REFERENCES employees(id),
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);


CREATE TABLE IF NOT EXISTS company_working_days (
 weekday INTEGER PRIMARY KEY CHECK(weekday BETWEEN 0 AND 6),
 updated_by INTEGER REFERENCES employees(id),
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);


CREATE TABLE IF NOT EXISTS team_approval_sla (
 team_id INTEGER PRIMARY KEY REFERENCES teams(id) ON DELETE CASCADE,
 max_wait_days INTEGER NOT NULL CHECK(max_wait_days BETWEEN 1 AND 30),
 updated_by INTEGER REFERENCES employees(id),
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);


CREATE TABLE IF NOT EXISTS leave_request_attachments (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 leave_request_id INTEGER NOT NULL REFERENCES leave_requests(id) ON DELETE CASCADE,
 uploaded_by INTEGER REFERENCES employees(id) ON DELETE SET NULL,
 original_name TEXT NOT NULL,
 stored_name TEXT NOT NULL UNIQUE,
 content_type TEXT NOT NULL,
 file_size INTEGER NOT NULL CHECK(file_size BETWEEN 1 AND 5242880),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_leave_attachments_request ON leave_request_attachments(leave_request_id,created_at,id);


CREATE TABLE IF NOT EXISTS leave_policy_acknowledgements (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 employee_id INTEGER NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
 leave_type_id INTEGER NOT NULL REFERENCES leave_types(id) ON DELETE CASCADE,
 policy_version INTEGER NOT NULL CHECK(policy_version >= 1),
 acknowledged_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(employee_id,leave_type_id,policy_version)
);
CREATE INDEX IF NOT EXISTS idx_policy_ack_employee ON leave_policy_acknowledgements(employee_id,leave_type_id,policy_version);


CREATE TABLE IF NOT EXISTS leave_request_handovers (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 leave_request_id INTEGER NOT NULL UNIQUE REFERENCES leave_requests(id) ON DELETE CASCADE,
 employee_id INTEGER NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
 backup_employee_id INTEGER NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
 notes TEXT NOT NULL CHECK(length(trim(notes)) BETWEEN 5 AND 1000),
 status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','accepted','declined')),
 response_note TEXT NOT NULL DEFAULT '',
 responded_at TEXT,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CHECK(employee_id <> backup_employee_id)
);
CREATE INDEX IF NOT EXISTS idx_leave_handovers_backup ON leave_request_handovers(backup_employee_id,status,created_at);
