-- Seva Tracker database schema (SQLite, open source)
-- Created automatically on first run by app.py.

CREATE TABLE IF NOT EXISTS satsangis (
    hazri_id       INTEGER PRIMARY KEY AUTOINCREMENT,   -- the satsangi's Hazri ID from satsangis.csv
    username       TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    password_hash  TEXT    NOT NULL,          -- password (YYYY-MM-DD) is stored hashed, never in plain text
    is_admin       INTEGER NOT NULL DEFAULT 0, -- 1 = admin; copied from satsangis.csv
    branch         TEXT    NOT NULL DEFAULT 'Noida', -- set by import_satsangis.py
    created_at     TEXT    NOT NULL,
    login_token    TEXT                        -- which device is signed in; empty when signed out
);

CREATE TABLE IF NOT EXISTS seva_sessions (
    record_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    hazri_id       INTEGER NOT NULL REFERENCES satsangis(hazri_id),
    seva_type      TEXT    NOT NULL CHECK (seva_type IN ('Seva at Home', 'SH (Satsang Hall)')),
    seva_details   TEXT,                       -- optional
    start_time     TEXT    NOT NULL,           -- ISO format, local time
    end_time       TEXT,                       -- NULL while seva is in progress
    hours_of_seva  REAL                        -- filled when Stop Seva is pressed
);

CREATE INDEX IF NOT EXISTS idx_sessions_user ON seva_sessions(hazri_id);

-- Handy views for reporting
CREATE VIEW IF NOT EXISTS v_seva_hours_by_user AS
SELECT u.hazri_id,
       u.username,
       COUNT(s.record_id)                 AS sessions,
       ROUND(COALESCE(SUM(s.hours_of_seva), 0), 2) AS total_hours,
       ROUND(COALESCE(SUM(CASE WHEN s.seva_type = 'Seva at Home'      THEN s.hours_of_seva END), 0), 2) AS home_hours,
       ROUND(COALESCE(SUM(CASE WHEN s.seva_type = 'SH (Satsang Hall)' THEN s.hours_of_seva END), 0), 2) AS sh_hours
FROM satsangis u
LEFT JOIN seva_sessions s ON s.hazri_id = u.hazri_id AND s.end_time IS NOT NULL
GROUP BY u.hazri_id, u.username;
