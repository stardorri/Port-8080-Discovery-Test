
"""Tests for database initialization and schema migrations."""

import sqlite3
import tempfile
import unittest
from pathlib import Path

from enhanced.database import Database
from enhanced.migrations import (
    SCHEMA_VERSION,
    get_schema_version,
    initialize_database,
    migrate_to_v2,
)


class TestMigrations(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "migration.db"

    def tearDown(self):
        self.tmp.cleanup()

    def create_legacy_database(self):
        """Create an unversioned database with historical data."""

        schema_path = (
            Path(__file__).resolve().parents[1]
            / "enhanced"
            / "schema.sql"
        )

        conn = sqlite3.connect(self.path)

        try:
            conn.executescript(
                schema_path.read_text(encoding="utf-8")
            )

            conn.execute(
                "INSERT INTO targets VALUES (?, ?)",
                (1, "127.0.0.1")
            )

            conn.execute(
                "INSERT INTO scan_sessions VALUES (?, ?, ?)",
                (1, 1, "2026-01-01T12:00:00+00:00")
            )

            conn.execute(
                "INSERT INTO observations VALUES (?, ?, ?, ?)",
                (1, 8081, "open", 70)
            )

            conn.execute(
                "INSERT INTO analyst_notes VALUES (?, ?, ?)",
                (1, 1, "Legacy analyst note")
            )

            conn.commit()

        finally:
            conn.close()

    def test_fresh_database_version(self):
        db = Database(self.path)

        try:
            self.assertEqual(
                get_schema_version(db.conn),
                SCHEMA_VERSION
            )
        finally:
            db.close()

    def test_new_columns_exist(self):
        db = Database(self.path)

        try:
            columns = {
                row[1]
                for row in db.conn.execute(
                    "PRAGMA table_info(observations)"
                )
            }

            self.assertIn("previous_status", columns)
            self.assertIn("reasons_json", columns)

        finally:
            db.close()

    def test_legacy_database_migration(self):
        self.create_legacy_database()

        db = Database(self.path)

        try:
            self.assertEqual(
                get_schema_version(db.conn), 2
            )
        finally:
            db.close()

    def test_historical_observations_preserved(self):
        self.create_legacy_database()

        db = Database(self.path)

        try:
            row = db.conn.execute("""
                SELECT session_id, port, status, severity
                FROM observations
            """).fetchone()

            self.assertEqual(
                row, (1, 8081, "open", 70)
            )

        finally:
            db.close()

    def test_legacy_notes_preserved(self):
        self.create_legacy_database()

        db = Database(self.path)

        try:
            row = db.conn.execute(
                "SELECT note FROM analyst_notes"
            ).fetchone()

            self.assertEqual(
                row[0], "Legacy analyst note"
            )

        finally:
            db.close()

    def test_legacy_analysis_details_are_null(self):
        self.create_legacy_database()

        db = Database(self.path)

        try:
            row = db.conn.execute("""
                SELECT previous_status, reasons_json
                FROM observations
            """).fetchone()

            self.assertEqual(row, (None, None))

        finally:
            db.close()

    def test_repeated_initialization(self):
        db = Database(self.path)

        try:
            initialize_database(db.conn)
            initialize_database(db.conn)

            self.assertEqual(
                get_schema_version(db.conn), 2
            )

        finally:
            db.close()

    def test_future_schema_rejected(self):
        conn = sqlite3.connect(self.path)

        try:
            conn.execute("PRAGMA user_version = 999")
            conn.commit()
        finally:
            conn.close()

        with self.assertRaises(ValueError):
            Database(self.path)

    def test_foreign_keys_remain_enabled(self):
        db = Database(self.path)

        try:
            enabled = db.conn.execute(
                "PRAGMA foreign_keys"
            ).fetchone()[0]

            self.assertEqual(enabled, 1)

        finally:
            db.close()

    def test_failed_migration_rolls_back(self):
        self.create_legacy_database()

        conn = sqlite3.connect(self.path)

        try:
            conn.execute("PRAGMA user_version = 1")

            # Force the second ALTER TABLE to fail.
            conn.execute("""
                ALTER TABLE observations
                ADD COLUMN reasons_json TEXT
            """)

            conn.commit()

            with self.assertRaises(sqlite3.Error):
                migrate_to_v2(conn)

            columns = {
                row[1]
                for row in conn.execute(
                    "PRAGMA table_info(observations)"
                )
            }

            self.assertNotIn("previous_status", columns)
            self.assertEqual(get_schema_version(conn), 1)

        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
