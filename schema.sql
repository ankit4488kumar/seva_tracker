-- Seva Tracker database schema (SQLite, open source)
-- Created automatically on first run by app.py.

CREATE TABLE IF NOT EXISTS users (
    user_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    username       TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    password_hash  TEXT    NOT NULL,          -- password (YYYY-MM-DD) is stored hashed, never in plain text
    created_at     TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS seva_sessions (
    record_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id        INTEGER NOT NULL REFERENCES users(user_id),
    seva_type      TEXT    NOT NULL CHECK (seva_type IN ('Seva at Home', 'SH (Satsang Hall)')),
    seva_details   TEXT,                       -- optional
    start_time     TEXT    NOT NULL,           -- ISO format, local time
    end_time       TEXT,                       -- NULL while seva is in progress
    hours_of_seva  REAL                        -- filled when Stop Seva is pressed
);

CREATE INDEX IF NOT EXISTS idx_sessions_user ON seva_sessions(user_id);

-- Handy views for reporting
CREATE VIEW IF NOT EXISTS v_seva_hours_by_user AS
SELECT u.user_id,
       u.username,
       COUNT(s.record_id)                 AS sessions,
       ROUND(COALESCE(SUM(s.hours_of_seva), 0), 2) AS total_hours,
       ROUND(COALESCE(SUM(CASE WHEN s.seva_type = 'Seva at Home'      THEN s.hours_of_seva END), 0), 2) AS home_hours,
       ROUND(COALESCE(SUM(CASE WHEN s.seva_type = 'SH (Satsang Hall)' THEN s.hours_of_seva END), 0), 2) AS sh_hours
FROM users u
LEFT JOIN seva_sessions s ON s.user_id = u.user_id AND s.end_time IS NOT NULL
GROUP BY u.user_id, u.username;
