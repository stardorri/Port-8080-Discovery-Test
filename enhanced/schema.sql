PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS targets(id INTEGER PRIMARY KEY, host TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS scan_sessions(id INTEGER PRIMARY KEY, target_id INTEGER NOT NULL REFERENCES targets(id), created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS observations(session_id INTEGER NOT NULL REFERENCES scan_sessions(id) ON DELETE CASCADE, port INTEGER NOT NULL CHECK(port BETWEEN 1 AND 65535), status TEXT NOT NULL CHECK(status IN ('open','closed_or_filtered','unknown')), severity INTEGER NOT NULL CHECK(severity >= 0), PRIMARY KEY(session_id,port));
CREATE TABLE IF NOT EXISTS analyst_notes(id INTEGER PRIMARY KEY, session_id INTEGER NOT NULL REFERENCES scan_sessions(id) ON DELETE CASCADE, note TEXT NOT NULL CHECK(length(note) BETWEEN 1 AND 500));
CREATE INDEX IF NOT EXISTS idx_sessions_target_time ON scan_sessions(target_id,created_at);
CREATE INDEX IF NOT EXISTS idx_sessions_time ON scan_sessions(created_at);
CREATE INDEX IF NOT EXISTS idx_observations_severity ON observations(severity);
