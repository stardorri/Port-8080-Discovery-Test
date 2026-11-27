"""Local SQLite persistence. No credentials or service payloads are collected."""
import sqlite3
from pathlib import Path
from datetime import datetime, timezone, timedelta
from .analysis import prioritize

class Database:
    def __init__(self, path):
        self.conn = sqlite3.connect(path)
        self.conn.executescript(Path(__file__).with_name('schema.sql').read_text())
    def close(self):
        self.conn.close()
    def save(self, host, observations):
        if not observations or any(h != host for h,p,s in observations):
            raise ValueError('Observations must belong to the selected host')
        with self.conn:
            self.conn.execute('INSERT OR IGNORE INTO targets(host) VALUES (?)',(host,))
            target = self.conn.execute('SELECT id FROM targets WHERE host=?',(host,)).fetchone()[0]
            previous = self.conn.execute('SELECT id FROM scan_sessions WHERE target_id=? ORDER BY id DESC LIMIT 1',(target,)).fetchone()
            old = [] if previous is None else [(host,p,s) for p,s in self.conn.execute('SELECT port,status FROM observations WHERE session_id=?',previous)]
            scores = {(h,p):-score for score,h,p,_,_ in prioritize(old,observations)}
            sid = self.conn.execute('INSERT INTO scan_sessions(target_id,created_at) VALUES (?,?)',(target,datetime.now(timezone.utc).isoformat())).lastrowid
            self.conn.executemany('INSERT INTO observations VALUES (?,?,?,?)',[(sid,p,s,scores.get((h,p),0)) for h,p,s in observations])
        return sid
    def history(self, host, minimum=0):
        return self.conn.execute('SELECT s.id,s.created_at,t.host,o.port,o.status,o.severity FROM scan_sessions s JOIN targets t ON t.id=s.target_id JOIN observations o ON o.session_id=s.id WHERE t.host=? AND o.severity>=? ORDER BY s.created_at DESC,o.severity DESC,o.port',(host,minimum)).fetchall()
    def note(self, session, note):
        with self.conn:
            self.conn.execute('INSERT INTO analyst_notes(session_id,note) VALUES (?,?)',(session,note))
    def purge(self, days):
        if days < 1: raise ValueError('Retention must be at least one day')
        cutoff = (datetime.now(timezone.utc)-timedelta(days=days)).isoformat()
        with self.conn:
            count = self.conn.execute('DELETE FROM scan_sessions WHERE created_at<?',(cutoff,)).rowcount
            self.conn.execute('DELETE FROM targets WHERE NOT EXISTS (SELECT 1 FROM scan_sessions WHERE target_id=targets.id)')
        return count
