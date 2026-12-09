
"""Tests for structured database persistence and retrieval."""

import sqlite3
import tempfile
import unittest
from pathlib import Path

from enhanced.database import Database
from enhanced.models import PortObservation, ScoringPolicy


class TestDatabase(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "test.db"
        self.db = Database(self.path)
        self.host = "127.0.0.1"

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def observation(self, port, status):
        return PortObservation(self.host, port, status)

    def save(self, port, status):
        return self.db.save_observations(
            self.host,
            [self.observation(port, status)]
        )

    def test_structured_persistence(self):
        session = self.save(8080, "open")

        details = self.db.session_details(session)

        self.assertEqual(len(details), 1)
        self.assertEqual(details[0]["host"], self.host)
        self.assertEqual(details[0]["port"], 8080)
        self.assertEqual(details[0]["status"], "open")

    def test_previous_status_persisted(self):
        self.save(8080, "closed_or_filtered")
        session = self.save(8080, "open")

        details = self.db.session_details(session)

        self.assertEqual(
            details[0]["previous_status"],
            "closed_or_filtered"
        )

    def test_scoring_reasons_persisted(self):
        self.save(8081, "closed_or_filtered")
        session = self.save(8081, "open")

        finding = self.db.session_details(session)[0]

        self.assertEqual(finding["severity"], 70)

        self.assertEqual(
            finding["reasons"],
            [
                "Newly open service",
                "Unexpected open service",
            ]
        )

    def test_zero_score_observation_persisted(self):
        session = self.save(8080, "open")

        finding = self.db.session_details(session)[0]

        self.assertEqual(finding["severity"], 0)
        self.assertEqual(finding["reasons"], [])

    def test_missing_history_status(self):
        session = self.save(8080, "open")

        finding = self.db.session_details(session)[0]

        self.assertEqual(
            finding["previous_status"], "unknown"
        )

    def test_custom_scoring_policy(self):
        self.save(8081, "closed_or_filtered")

        session = self.db.save_observations(
            self.host,
            [self.observation(8081, "open")],
            policy=ScoringPolicy(
                newly_open=100,
                unexpected_open=40,
            )
        )

        finding = self.db.session_details(session)[0]

        self.assertEqual(finding["severity"], 140)

    def test_custom_expected_ports(self):
        session = self.db.save_observations(
            self.host,
            [self.observation(443, "open")],
            expected=(443,)
        )

        finding = self.db.session_details(session)[0]

        self.assertEqual(finding["severity"], 0)

    def test_minimum_severity_filter(self):
        session = self.db.save_observations(
            self.host,
            [
                self.observation(8080, "open"),
                self.observation(8081, "open"),
            ]
        )

        details = self.db.session_details(
            session, minimum=20
        )

        self.assertEqual(len(details), 1)
        self.assertEqual(details[0]["port"], 8081)

    def test_priority_ordering(self):
        session = self.db.save_observations(
            self.host,
            [
                self.observation(8080, "open"),
                self.observation(8083, "open"),
                self.observation(8081, "open"),
            ]
        )

        details = self.db.session_details(session)

        self.assertEqual(
            [item["port"] for item in details],
            [8081, 8083, 8080]
        )

    def test_details_survive_reconnection(self):
        self.save(8081, "closed_or_filtered")
        session = self.save(8081, "open")

        before = self.db.session_details(session)

        self.db.close()
        self.db = Database(self.path)

        after = self.db.session_details(session)

        self.assertEqual(before, after)

    def test_nonexistent_session(self):
        self.assertEqual(
            self.db.session_details(999), []
        )

    def test_invalid_session_id(self):
        for value in (0, -1, True, "1"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.db.session_details(value)

    def test_invalid_minimum_severity(self):
        for value in (-1, True, 1.5):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.db.session_details(
                        1, minimum=value
                    )

    def test_empty_observations_rejected(self):
        with self.assertRaises(ValueError):
            self.db.save_observations(self.host, [])

    def test_mismatched_host_rejected(self):
        with self.assertRaises(ValueError):
            self.db.save_observations(
                self.host,
                [
                    PortObservation(
                        "127.0.0.2", 8080, "open"
                    )
                ]
            )

    def test_duplicate_port_rollback(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.save_observations(
                self.host,
                [
                    self.observation(8080, "open"),
                    self.observation(8080, "open"),
                ]
            )

        count = self.db.conn.execute(
            "SELECT COUNT(*) FROM scan_sessions"
        ).fetchone()[0]

        self.assertEqual(count, 0)

    def test_legacy_interface_compatible(self):
        session = self.db.save(
            self.host,
            [(self.host, 8081, "open")]
        )

        finding = self.db.session_details(session)[0]

        self.assertEqual(finding["severity"], 20)

    def test_legacy_details_remain_null(self):
        session = self.save(8080, "open")

        with self.db.conn:
            self.db.conn.execute("""
                UPDATE observations
                SET previous_status = NULL,
                    reasons_json = NULL
                WHERE session_id = ?
            """, (session,))

        finding = self.db.session_details(session)[0]

        self.assertIsNone(finding["previous_status"])
        self.assertIsNone(finding["reasons"])


class TestDatabaseQueries(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "queries.db"
        self.db = Database(self.path)
        self.host = "127.0.0.1"

        self.first = self.db.save_observations(
            self.host,
            [
                PortObservation(
                    self.host, 8080, "closed_or_filtered"
                ),
                PortObservation(
                    self.host, 8081, "closed_or_filtered"
                ),
                PortObservation(
                    self.host, 8082, "open"
                ),
            ]
        )

        self.second = self.db.save_observations(
            self.host,
            [
                PortObservation(
                    self.host, 8080, "open"
                ),
                PortObservation(
                    self.host, 8081, "open"
                ),
                PortObservation(
                    self.host, 8082, "closed_or_filtered"
                ),
                PortObservation(
                    self.host, 8083, "unknown"
                ),
            ]
        )

        self.third = self.db.save_observations(
            "127.0.0.2",
            [
                PortObservation(
                    "127.0.0.2", 443, "open"
                )
            ]
        )

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def test_summary_total_ports(self):
        summary = self.db.session_summary(self.second)

        self.assertEqual(summary["total_ports"], 4)

    def test_summary_status_counts(self):
        summary = self.db.session_summary(self.second)

        self.assertEqual(summary["open_ports"], 2)
        self.assertEqual(
            summary["closed_or_filtered_ports"], 1
        )
        self.assertEqual(summary["unknown_ports"], 1)

    def test_summary_severity_statistics(self):
        summary = self.db.session_summary(self.second)

        self.assertEqual(
            summary["flagged_observations"], 3
        )
        self.assertEqual(
            summary["maximum_severity"], 70
        )
        self.assertEqual(
            summary["average_severity"], 32.5
        )

    def test_summary_nonexistent_session(self):
        self.assertIsNone(
            self.db.session_summary(999)
        )

    def test_summary_invalid_session(self):
        with self.assertRaises(ValueError):
            self.db.session_summary(0)

    def test_list_all_sessions(self):
        sessions = self.db.list_sessions()

        self.assertEqual(len(sessions), 3)

    def test_list_sessions_by_host(self):
        sessions = self.db.list_sessions(host=self.host)

        self.assertEqual(len(sessions), 2)

        self.assertTrue(
            all(
                item["host"] == self.host
                for item in sessions
            )
        )

    def test_list_session_ordering(self):
        sessions = self.db.list_sessions()

        self.assertEqual(
            [item["session_id"] for item in sessions],
            [self.third, self.second, self.first]
        )

    def test_list_session_limit(self):
        sessions = self.db.list_sessions(limit=1)

        self.assertEqual(len(sessions), 1)
        self.assertEqual(
            sessions[0]["session_id"], self.third
        )

    def test_list_invalid_limit(self):
        with self.assertRaises(ValueError):
            self.db.list_sessions(limit=0)

    def test_search_default_excludes_zero_scores(self):
        findings = self.db.search_findings()

        self.assertTrue(
            all(item["severity"] > 0 for item in findings)
        )

    def test_search_minimum_severity(self):
        findings = self.db.search_findings(minimum=50)

        self.assertEqual(
            [item["severity"] for item in findings],
            [70, 50]
        )

    def test_search_by_host(self):
        findings = self.db.search_findings(
            host="127.0.0.2"
        )

        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["port"], 443)

    def test_search_by_session(self):
        findings = self.db.search_findings(
            session_id=self.second
        )

        self.assertEqual(len(findings), 3)

    def test_search_by_status(self):
        findings = self.db.search_findings(
            status="closed_or_filtered"
        )

        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["port"], 8082)

    def test_search_combined_filters(self):
        findings = self.db.search_findings(
            host=self.host,
            session_id=self.second,
            status="open",
            minimum=50,
            limit=1,
        )

        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["port"], 8081)
        self.assertEqual(findings[0]["severity"], 70)

    def test_search_invalid_status(self):
        with self.assertRaises(ValueError):
            self.db.search_findings(status="invalid")

    def test_search_invalid_minimum(self):
        with self.assertRaises(ValueError):
            self.db.search_findings(minimum=-1)

    def test_search_invalid_limit(self):
        with self.assertRaises(ValueError):
            self.db.search_findings(limit=0)

    def test_search_invalid_session(self):
        with self.assertRaises(ValueError):
            self.db.search_findings(session_id=-1)

    def test_search_injection_resistance(self):
        findings = self.db.search_findings(
            host="' OR 1=1 --"
        )

        self.assertEqual(findings, [])

    def test_search_includes_zero_when_requested(self):
        findings = self.db.search_findings(
            minimum=0
        )

        self.assertEqual(len(findings), 8)


class TestAnalystNotes(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "notes.db"
        self.db = Database(self.path)
        self.host = "127.0.0.1"

        self.session = self.db.save(
            self.host,
            [(self.host, 8080, "open")]
        )

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def test_create_note_returns_id(self):
        note_id = self.db.note(
            self.session, "Investigate service"
        )

        self.assertIsInstance(note_id, int)
        self.assertGreater(note_id, 0)

    def test_retrieve_note(self):
        note_id = self.db.note(
            self.session, "Investigate service"
        )

        notes = self.db.list_notes(self.session)

        self.assertEqual(notes, [{
            "note_id": note_id,
            "session_id": self.session,
            "note": "Investigate service",
        }])

    def test_multiple_notes_ordered(self):
        first = self.db.note(self.session, "First")
        second = self.db.note(self.session, "Second")

        notes = self.db.list_notes(self.session)

        self.assertEqual(
            [item["note_id"] for item in notes],
            [first, second]
        )

    def test_empty_note_list(self):
        self.assertEqual(
            self.db.list_notes(self.session), []
        )

    def test_update_note(self):
        note_id = self.db.note(
            self.session, "Original"
        )

        updated = self.db.update_note(
            note_id, "Updated"
        )

        self.assertTrue(updated)

        notes = self.db.list_notes(self.session)

        self.assertEqual(notes[0]["note"], "Updated")

    def test_delete_note(self):
        note_id = self.db.note(
            self.session, "Temporary"
        )

        self.assertTrue(self.db.delete_note(note_id))

        self.assertEqual(
            self.db.list_notes(self.session), []
        )

    def test_update_nonexistent_note(self):
        self.assertFalse(
            self.db.update_note(999, "Updated")
        )

    def test_delete_nonexistent_note(self):
        self.assertFalse(self.db.delete_note(999))

    def test_whitespace_normalization(self):
        self.db.note(
            self.session, "  Investigation  "
        )

        notes = self.db.list_notes(self.session)

        self.assertEqual(
            notes[0]["note"], "Investigation"
        )

    def test_invalid_note_text(self):
        for value in ("", "   ", None, 123):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.db.note(self.session, value)

    def test_maximum_note_length(self):
        self.db.note(self.session, "a" * 500)

        notes = self.db.list_notes(self.session)

        self.assertEqual(len(notes[0]["note"]), 500)

    def test_excessive_note_length(self):
        with self.assertRaises(ValueError):
            self.db.note(self.session, "a" * 501)

    def test_invalid_update_preserves_original(self):
        note_id = self.db.note(
            self.session, "Original"
        )

        with self.assertRaises(ValueError):
            self.db.update_note(note_id, "   ")

        notes = self.db.list_notes(self.session)

        self.assertEqual(notes[0]["note"], "Original")

    def test_invalid_session_ids(self):
        for value in (0, -1, True, "1"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.db.note(value, "Test")

                with self.assertRaises(ValueError):
                    self.db.list_notes(value)

    def test_invalid_note_ids(self):
        for value in (0, -1, True, "1"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.db.update_note(value, "Test")

                with self.assertRaises(ValueError):
                    self.db.delete_note(value)

    def test_note_session_isolation(self):
        second = self.db.save(
            self.host,
            [(self.host, 8080, "open")]
        )

        self.db.note(self.session, "First session")
        self.db.note(second, "Second session")

        notes = self.db.list_notes(self.session)

        self.assertEqual(len(notes), 1)
        self.assertEqual(
            notes[0]["note"], "First session"
        )

    def test_note_injection_resistance(self):
        payload = "'); DROP TABLE analyst_notes; --"

        self.db.note(self.session, payload)

        notes = self.db.list_notes(self.session)

        self.assertEqual(notes[0]["note"], payload)

    def test_notes_survive_reconnection(self):
        self.db.note(self.session, "Persistent note")

        before = self.db.list_notes(self.session)

        self.db.close()
        self.db = Database(self.path)

        after = self.db.list_notes(self.session)

        self.assertEqual(before, after)

    def test_notes_cascade_on_session_deletion(self):
        self.db.note(self.session, "Temporary note")

        with self.db.conn:
            self.db.conn.execute(
                "DELETE FROM scan_sessions WHERE id = ?",
                (self.session,)
            )

        self.assertEqual(
            self.db.list_notes(self.session), []
        )

    def test_note_requires_existing_session(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.note(999, "Invalid session")


class TestDatabaseIntegrity(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "integrity.db"
        self.db = Database(self.path)
        self.host = "127.0.0.1"

        self.session = self.db.save(
            self.host,
            [
                (self.host, 8080, "open"),
                (self.host, 8081, "open"),
            ]
        )

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def test_healthy_database(self):
        report = self.db.integrity_report()

        self.assertTrue(report["healthy"])

    def test_sqlite_integrity(self):
        report = self.db.integrity_report()

        self.assertEqual(
            report["integrity_messages"], ["ok"]
        )

    def test_schema_version_matches(self):
        report = self.db.integrity_report()

        self.assertEqual(
            report["schema_version"],
            report["expected_schema_version"]
        )

    def test_foreign_keys_enabled(self):
        report = self.db.integrity_report()

        self.assertTrue(
            report["foreign_keys_enabled"]
        )

    def test_no_foreign_key_violations(self):
        report = self.db.integrity_report()

        self.assertEqual(
            report["foreign_key_violations"], []
        )

    def test_record_counts(self):
        self.db.note(self.session, "Test note")

        report = self.db.integrity_report()

        self.assertEqual(
            report["record_counts"],
            {
                "targets": 1,
                "scan_sessions": 1,
                "observations": 2,
                "analyst_notes": 1,
            }
        )

    def test_malformed_json_detected(self):
        with self.db.conn:
            self.db.conn.execute("""
                UPDATE observations
                SET reasons_json = ?
                WHERE session_id = ? AND port = ?
            """, ("invalid json", self.session, 8081))

        report = self.db.integrity_report()

        self.assertFalse(report["healthy"])

        self.assertEqual(
            report["invalid_analysis"],
            [{
                "session_id": self.session,
                "port": 8081,
            }]
        )

    def test_invalid_json_structure_detected(self):
        with self.db.conn:
            self.db.conn.execute("""
                UPDATE observations
                SET reasons_json = ?
                WHERE session_id = ? AND port = ?
            """, ('{"reason": "test"}', self.session, 8081))

        report = self.db.integrity_report()

        self.assertFalse(report["healthy"])
        self.assertEqual(
            len(report["invalid_analysis"]), 1
        )

    def test_invalid_reason_type_detected(self):
        with self.db.conn:
            self.db.conn.execute("""
                UPDATE observations
                SET reasons_json = ?
                WHERE session_id = ? AND port = ?
            """, ("[123]", self.session, 8081))

        report = self.db.integrity_report()

        self.assertFalse(report["healthy"])

    def test_incomplete_analysis_detected(self):
        with self.db.conn:
            self.db.conn.execute("""
                UPDATE observations
                SET reasons_json = NULL
                WHERE session_id = ? AND port = ?
            """, (self.session, 8081))

        report = self.db.integrity_report()

        self.assertFalse(report["healthy"])

    def test_legacy_records_remain_valid(self):
        with self.db.conn:
            self.db.conn.execute("""
                UPDATE observations
                SET previous_status = NULL,
                    reasons_json = NULL
                WHERE session_id = ?
            """, (self.session,))

        report = self.db.integrity_report()

        self.assertTrue(report["healthy"])
        self.assertEqual(
            report["legacy_observations"], 2
        )

    def test_disabled_foreign_keys_detected(self):
        self.db.conn.execute(
            "PRAGMA foreign_keys = OFF"
        )

        report = self.db.integrity_report()

        self.assertFalse(report["healthy"])
        self.assertFalse(
            report["foreign_keys_enabled"]
        )

    def test_orphaned_note_detected(self):
        self.db.conn.execute(
            "PRAGMA foreign_keys = OFF"
        )

        with self.db.conn:
            self.db.conn.execute("""
                INSERT INTO analyst_notes (
                    session_id, note
                )
                VALUES (?, ?)
            """, (999, "Orphaned note"))

        self.db.conn.execute(
            "PRAGMA foreign_keys = ON"
        )

        report = self.db.integrity_report()

        self.assertFalse(report["healthy"])

        self.assertEqual(
            len(report["foreign_key_violations"]), 1
        )

        self.assertEqual(
            report["foreign_key_violations"][0]["table"],
            "analyst_notes"
        )

    def test_schema_mismatch_detected(self):
        self.db.conn.execute(
            "PRAGMA user_version = 999"
        )

        report = self.db.integrity_report()

        self.assertFalse(report["healthy"])

    def test_integrity_check_preserves_data(self):
        before = self.db.session_details(self.session)

        self.db.integrity_report()

        after = self.db.session_details(self.session)

        self.assertEqual(before, after)


class TestSessionCount(unittest.TestCase):

    def setUp(self):
        self.db = Database(":memory:")

    def tearDown(self):
        self.db.close()

    def test_empty_session_count(self):
        self.assertEqual(self.db.count_sessions(), 0)

    def test_single_session_count(self):
        observations = [
            PortObservation(
                "127.0.0.1",
                8080,
                "open",
            )
        ]

        self.db.save_observations(
            "127.0.0.1",
            observations,
        )

        self.assertEqual(self.db.count_sessions(), 1)

    def test_multiple_session_count(self):
        observations = [
            PortObservation(
                "127.0.0.1",
                8080,
                "open",
            )
        ]

        for _ in range(5):
            self.db.save_observations(
                "127.0.0.1",
                observations,
            )

        self.assertEqual(self.db.count_sessions(), 5)


if __name__ == "__main__":
    unittest.main()
