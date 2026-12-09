
"""Initialize and upgrade SQLite database schemas."""

import sqlite3
from pathlib import Path


SCHEMA_VERSION = 2


def get_schema_version(conn: sqlite3.Connection) -> int:
    """Return the current database schema version."""

    return conn.execute("PRAGMA user_version").fetchone()[0]


def initialize_database(conn: sqlite3.Connection) -> None:
    """Initialize or migrate a supported database."""

    conn.execute("PRAGMA foreign_keys = ON")

    version = get_schema_version(conn)

    if version > SCHEMA_VERSION:
        raise ValueError(
            f"Unsupported database schema version: {version}"
        )

    if version == 0:
        migrate_to_v1(conn)
        version = 1

    if version == 1:
        migrate_to_v2(conn)


def migrate_to_v1(conn: sqlite3.Connection) -> None:
    """Initialize or recognize the original database schema."""

    schema = Path(__file__).with_name(
        "schema.sql"
    ).read_text(encoding="utf-8")

    try:
        conn.executescript(
            "BEGIN IMMEDIATE;\n"
            + schema
            + "\nPRAGMA user_version = 1;\n"
            + "COMMIT;"
        )
    except sqlite3.Error:
        conn.rollback()
        raise


def migrate_to_v2(conn: sqlite3.Connection) -> None:
    """Add persistent analysis details to observations."""

    try:
        conn.execute("BEGIN IMMEDIATE")

        conn.execute("""
            ALTER TABLE observations
            ADD COLUMN previous_status TEXT
            CHECK (
                previous_status IN (
                    'open',
                    'closed_or_filtered',
                    'unknown'
                )
            )
        """)

        conn.execute("""
            ALTER TABLE observations
            ADD COLUMN reasons_json TEXT
        """)

        conn.execute("PRAGMA user_version = 2")

        conn.commit()

    except sqlite3.Error:
        conn.rollback()
        raise
