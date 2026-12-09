"""Local SQLite persistence. No credentials or service payloads are collected."""
import sqlite3
from .migrations import initialize_database
from datetime import datetime, timezone, timedelta
import json

from .analysis import evaluate_observation
from .models import PortObservation, ScoringPolicy
from .migrations import SCHEMA_VERSION, get_schema_version

class Database:
    def __init__(self, path):
        self.conn = sqlite3.connect(path)

        try:
            initialize_database(self.conn)
        except Exception:
            self.conn.close()
            raise
    def close(self):
        self.conn.close()

    def count_sessions(self) -> int:
        """Return the total number of stored scan sessions."""
        return self.conn.execute(
            "SELECT COUNT(*) FROM scan_sessions"
        ).fetchone()[0]
    
    def save(self, host, observations):
        """Preserve compatibility with the legacy tuple interface."""

        structured = [
            PortObservation(*item)
            for item in observations
        ]

        return self.save_observations(host, structured)

    def save_observations(
        self,
        host: str,
        observations: list[PortObservation],
        expected: tuple[int, ...] = (8080,),
        policy: ScoringPolicy | None = None,
    ) -> int:
        """Persist observations and their analysis details."""

        if not observations or any(
            item.host != host for item in observations
        ):
            raise ValueError(
                "Observations must belong to the selected host"
            )

        if policy is None:
            policy = ScoringPolicy()

        expected_ports = set(expected)

        with self.conn:
            self.conn.execute(
                "INSERT OR IGNORE INTO targets(host) VALUES (?)",
                (host,)
            )

            target_id = self.conn.execute(
                "SELECT id FROM targets WHERE host = ?",
                (host,)
            ).fetchone()[0]

            previous_session = self.conn.execute("""
                SELECT id
                FROM scan_sessions
                WHERE target_id = ?
                ORDER BY id DESC
                LIMIT 1
            """, (target_id,)).fetchone()

            prior = {}

            if previous_session is not None:
                prior = dict(self.conn.execute("""
                    SELECT port, status
                    FROM observations
                    WHERE session_id = ?
                """, (previous_session[0],)).fetchall())

            session_id = self.conn.execute("""
                INSERT INTO scan_sessions(target_id, created_at)
                VALUES (?, ?)
            """, (
                target_id,
                datetime.now(timezone.utc).isoformat()
            )).lastrowid

            rows = []

            for observation in observations:
                previous_status = prior.get(
                    observation.port,
                    "unknown"
                )

                finding = evaluate_observation(
                    observation,
                    previous_status,
                    expected_ports,
                    policy,
                )

                rows.append((
                    session_id,
                    observation.port,
                    observation.status,
                    finding.score,
                    finding.previous_status,
                    json.dumps(list(finding.reasons)),
                ))

            self.conn.executemany("""
                INSERT INTO observations (
                    session_id,
                    port,
                    status,
                    severity,
                    previous_status,
                    reasons_json
                )
                VALUES (?, ?, ?, ?, ?, ?)
            """, rows)

        return session_id

    def history(self, host, minimum=0):
        return self.conn.execute('SELECT s.id,s.created_at,t.host,o.port,o.status,o.severity FROM scan_sessions s JOIN targets t ON t.id=s.target_id JOIN observations o ON o.session_id=s.id WHERE t.host=? AND o.severity>=? ORDER BY s.created_at DESC,o.severity DESC,o.port',(host,minimum)).fetchall()
    
    @staticmethod
    def validate_note(note: str) -> str:
        """Validate and normalize analyst note text."""

        if not isinstance(note, str):
            raise ValueError("Note must be a string")

        note = note.strip()

        if not 1 <= len(note) <= 500:
            raise ValueError(
                "Note must contain between 1 and 500 characters"
            )

        return note

    def note(self, session: int, note: str) -> int:
        """Create an analyst note and return its ID."""

        if type(session) is not int or session < 1:
            raise ValueError(
                "Session ID must be a positive integer"
            )

        note = self.validate_note(note)

        with self.conn:
            cursor = self.conn.execute("""
                INSERT INTO analyst_notes (
                    session_id, note
                )
                VALUES (?, ?)
            """, (session, note))

        return cursor.lastrowid

    def list_notes(self, session_id: int) -> list[dict]:
        """Retrieve all analyst notes for a session."""

        if type(session_id) is not int or session_id < 1:
            raise ValueError(
                "Session ID must be a positive integer"
            )

        rows = self.conn.execute("""
            SELECT id, session_id, note
            FROM analyst_notes
            WHERE session_id = ?
            ORDER BY id ASC
        """, (session_id,)).fetchall()

        return [
            {
                "note_id": row[0],
                "session_id": row[1],
                "note": row[2],
            }
            for row in rows
        ]

    def update_note(self, note_id: int, note: str) -> bool:
        """Update an existing analyst note."""

        if type(note_id) is not int or note_id < 1:
            raise ValueError(
                "Note ID must be a positive integer"
            )

        note = self.validate_note(note)

        with self.conn:
            cursor = self.conn.execute("""
                UPDATE analyst_notes
                SET note = ?
                WHERE id = ?
            """, (note, note_id))

        return cursor.rowcount > 0

    def delete_note(self, note_id: int) -> bool:
        """Delete an existing analyst note."""

        if type(note_id) is not int or note_id < 1:
            raise ValueError(
                "Note ID must be a positive integer"
            )

        with self.conn:
            cursor = self.conn.execute("""
                DELETE FROM analyst_notes
                WHERE id = ?
            """, (note_id,))

        return cursor.rowcount > 0

    def purge(self, days):
        if days < 1: raise ValueError('Retention must be at least one day')
        cutoff = (datetime.now(timezone.utc)-timedelta(days=days)).isoformat()
        with self.conn:
            count = self.conn.execute('DELETE FROM scan_sessions WHERE created_at<?',(cutoff,)).rowcount
            self.conn.execute('DELETE FROM targets WHERE NOT EXISTS (SELECT 1 FROM scan_sessions WHERE target_id=targets.id)')
        return count

    def session_details(
        self,
        session_id: int,
        minimum: int = 0,
    ) -> list[dict]:
        """Retrieve observations with persistent analysis details."""

        if type(session_id) is not int or session_id < 1:
            raise ValueError(
                "Session ID must be a positive integer"
            )

        if type(minimum) is not int or minimum < 0:
            raise ValueError(
                "Minimum severity must be a non-negative integer"
            )

        rows = self.conn.execute("""
            SELECT
                s.id,
                s.created_at,
                t.host,
                o.port,
                o.status,
                o.severity,
                o.previous_status,
                o.reasons_json
            FROM scan_sessions AS s
            JOIN targets AS t
                ON s.target_id = t.id
            JOIN observations AS o
                ON s.id = o.session_id
            WHERE s.id = ?
                AND o.severity >= ?
            ORDER BY o.severity DESC, o.port ASC
        """, (session_id, minimum)).fetchall()

        return [
            {
                "session_id": row[0],
                "created_at": row[1],
                "host": row[2],
                "port": row[3],
                "status": row[4],
                "severity": row[5],
                "previous_status": row[6],
                "reasons": (
                    json.loads(row[7])
                    if row[7] is not None
                    else None
                ),
            }
            for row in rows
        ]


    def session_summary(self, session_id: int) -> dict | None:
        """Return aggregated statistics for a scan session."""

        if type(session_id) is not int or session_id < 1:
            raise ValueError(
                "Session ID must be a positive integer"
            )

        row = self.conn.execute("""
            SELECT
                s.id,
                s.created_at,
                t.host,
                COUNT(o.port),
                SUM(CASE WHEN o.status = 'open'
                    THEN 1 ELSE 0 END),
                SUM(CASE WHEN o.status = 'closed_or_filtered'
                    THEN 1 ELSE 0 END),
                SUM(CASE WHEN o.status = 'unknown'
                    THEN 1 ELSE 0 END),
                SUM(CASE WHEN o.severity > 0
                    THEN 1 ELSE 0 END),
                COALESCE(MAX(o.severity), 0),
                COALESCE(AVG(o.severity), 0)
            FROM scan_sessions AS s
            JOIN targets AS t
                ON s.target_id = t.id
            LEFT JOIN observations AS o
                ON s.id = o.session_id
            WHERE s.id = ?
            GROUP BY s.id, s.created_at, t.host
        """, (session_id,)).fetchone()

        if row is None:
            return None

        return {
            "session_id": row[0],
            "created_at": row[1],
            "host": row[2],
            "total_ports": row[3],
            "open_ports": row[4],
            "closed_or_filtered_ports": row[5],
            "unknown_ports": row[6],
            "flagged_observations": row[7],
            "maximum_severity": row[8],
            "average_severity": round(row[9], 2),
        }


    def list_sessions(self, host: str | None = None, limit: int = 50) -> list[dict]:
        """Retrieve recent scan sessions with summary statistics."""
        if type(limit) is not int or limit < 1:
            raise ValueError("Limit must be a positive integer")
        query = """
            SELECT s.id, s.created_at, t.host, COUNT(o.port),
                SUM(CASE WHEN o.status = 'open' THEN 1 ELSE 0 END),
                SUM(CASE WHEN o.severity > 0 THEN 1 ELSE 0 END),
                COALESCE(MAX(o.severity), 0)
            FROM scan_sessions AS s
            JOIN targets AS t ON s.target_id = t.id
            LEFT JOIN observations AS o ON s.id = o.session_id
        """
        parameters = []
        if host is not None:
            query += " WHERE t.host = ?"
            parameters.append(host)
        query += """
            GROUP BY s.id, s.created_at, t.host
            ORDER BY s.created_at DESC, s.id DESC
            LIMIT ?
        """
        parameters.append(limit)
        rows = self.conn.execute(query, parameters).fetchall()
        return [
            {
                "session_id": row[0], "created_at": row[1],
                "host": row[2], "total_ports": row[3],
                "open_ports": row[4], "flagged_observations": row[5],
                "maximum_severity": row[6],
            }
            for row in rows
        ]

    def search_findings(
        self, host: str | None = None, session_id: int | None = None,
        status: str | None = None, minimum: int = 1, limit: int = 50,
    ) -> list[dict]:
        """Retrieve findings using optional search filters."""
        if type(minimum) is not int or minimum < 0:
            raise ValueError("Minimum severity must be a non-negative integer")
        if type(limit) is not int or limit < 1:
            raise ValueError("Limit must be a positive integer")
        if session_id is not None and (type(session_id) is not int or session_id < 1):
            raise ValueError("Session ID must be a positive integer")
        if status is not None and status not in ("open", "closed_or_filtered", "unknown"):
            raise ValueError("Invalid observation status")
        query = """
            SELECT s.id, s.created_at, t.host, o.port, o.status,
                o.severity, o.previous_status, o.reasons_json
            FROM observations AS o
            JOIN scan_sessions AS s ON o.session_id = s.id
            JOIN targets AS t ON s.target_id = t.id
            WHERE o.severity >= ?
        """
        parameters = [minimum]
        if host is not None:
            query += " AND t.host = ?"
            parameters.append(host)
        if session_id is not None:
            query += " AND s.id = ?"
            parameters.append(session_id)
        if status is not None:
            query += " AND o.status = ?"
            parameters.append(status)
        query += """
            ORDER BY o.severity DESC, s.created_at DESC, s.id DESC, o.port ASC
            LIMIT ?
        """
        parameters.append(limit)
        rows = self.conn.execute(query, parameters).fetchall()
        return [
            {
                "session_id": row[0], "created_at": row[1],
                "host": row[2], "port": row[3], "status": row[4],
                "severity": row[5], "previous_status": row[6],
                "reasons": json.loads(row[7]) if row[7] is not None else None,
            }
            for row in rows
        ]
    

    def integrity_report(self) -> dict:
        """Inspect database integrity without modifying data."""

        integrity_messages = [
            row[0]
            for row in self.conn.execute(
                "PRAGMA integrity_check"
            ).fetchall()
        ]

        foreign_key_violations = [
            {
                "table": row[0],
                "row_id": row[1],
                "parent_table": row[2],
                "foreign_key_id": row[3],
            }
            for row in self.conn.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()
        ]

        version = get_schema_version(self.conn)

        foreign_keys_enabled = bool(
            self.conn.execute(
                "PRAGMA foreign_keys"
            ).fetchone()[0]
        )

        invalid_analysis = []
        legacy_observations = 0

        rows = self.conn.execute("""
            SELECT
                session_id,
                port,
                previous_status,
                reasons_json
            FROM observations
        """)

        for session_id, port, previous, reasons in rows:

            if previous is None and reasons is None:
                legacy_observations += 1
                continue

            valid = previous in (
                "open",
                "closed_or_filtered",
                "unknown",
            )

            try:
                decoded = json.loads(reasons)

                valid = (
                    valid
                    and isinstance(decoded, list)
                    and all(
                        isinstance(reason, str)
                        and bool(reason.strip())
                        for reason in decoded
                    )
                )

            except (json.JSONDecodeError, TypeError):
                valid = False

            if not valid:
                invalid_analysis.append({
                    "session_id": session_id,
                    "port": port,
                })

        counts = {}

        for table in (
            "targets",
            "scan_sessions",
            "observations",
            "analyst_notes",
        ):
            counts[table] = self.conn.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

        healthy = (
            integrity_messages == ["ok"]
            and not foreign_key_violations
            and version == SCHEMA_VERSION
            and foreign_keys_enabled
            and not invalid_analysis
        )

        return {
            "healthy": healthy,
            "schema_version": version,
            "expected_schema_version": SCHEMA_VERSION,
            "foreign_keys_enabled": foreign_keys_enabled,
            "integrity_messages": integrity_messages,
            "foreign_key_violations": foreign_key_violations,
            "invalid_analysis": invalid_analysis,
            "legacy_observations": legacy_observations,
            "record_counts": counts,
        }

