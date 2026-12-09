
"""Benchmark SQLite severity queries with and without indexing."""

import platform
import random
import statistics
import sys
import tempfile
import time
from pathlib import Path

from enhanced.database import Database


SESSION_COUNT = 1_000
PORTS_PER_SESSION = 100
RUNS = 10
MINIMUM_SEVERITY = 70
SEED = 42

QUERY = """
    SELECT session_id, port, status, severity
    FROM observations
    WHERE severity >= ?
    ORDER BY severity DESC, session_id ASC, port ASC
"""


def populate_database(db):
    """Generate reproducible synthetic observations."""

    rng = random.Random(SEED)

    with db.conn:
        db.conn.execute(
            "INSERT INTO targets(id, host) VALUES (?, ?)",
            (1, "127.0.0.1")
        )

        db.conn.executemany("""
            INSERT INTO scan_sessions (
                id, target_id, created_at
            )
            VALUES (?, ?, ?)
        """, [
            (session, 1, "2026-01-01T12:00:00+00:00")
            for session in range(1, SESSION_COUNT + 1)
        ])

        rows = []

        for session in range(1, SESSION_COUNT + 1):
            for port in range(8000, 8000 + PORTS_PER_SESSION):

                severity = rng.choices(
                    [0, 10, 20, 50, 70],
                    weights=[80, 8, 7, 4, 1],
                    k=1
                )[0]

                status = (
                    "open"
                    if severity >= 20
                    else "closed_or_filtered"
                )

                rows.append((
                    session,
                    port,
                    status,
                    severity,
                ))

        db.conn.executemany("""
            INSERT INTO observations (
                session_id, port, status, severity
            )
            VALUES (?, ?, ?, ?)
        """, rows)


def execute_query(db):
    """Execute the benchmark query and retrieve its results."""

    return db.conn.execute(
        QUERY, (MINIMUM_SEVERITY,)
    ).fetchall()


def measure_query(db):
    """Return median query execution time."""

    # Warm up before collecting measurements.
    execute_query(db)

    durations = []

    for _ in range(RUNS):
        start = time.perf_counter()

        execute_query(db)

        durations.append(
            time.perf_counter() - start
        )

    return statistics.median(durations)


def query_plan(db):
    """Retrieve SQLite's execution plan."""

    return db.conn.execute(
        "EXPLAIN QUERY PLAN " + QUERY,
        (MINIMUM_SEVERITY,)
    ).fetchall()


def main():
    print("DATABASE PERFORMANCE BENCHMARK")
    print("=" * 60)

    print(f"Python: {sys.version.split()[0]}")
    print(f"Platform: {platform.platform()}")
    print(f"Sessions: {SESSION_COUNT:,}")
    print(f"Observations per session: {PORTS_PER_SESSION}")
    print(
        f"Total observations: "
        f"{SESSION_COUNT * PORTS_PER_SESSION:,}"
    )
    print(f"Minimum severity: {MINIMUM_SEVERITY}")
    print(f"Timed runs per approach: {RUNS}")
    print(f"Random seed: {SEED}")

    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "benchmark.db"
        db = Database(path)

        try:
            print("\nGenerating synthetic observations...")
            populate_database(db)

            # Measure without the severity index.
            with db.conn:
                db.conn.execute("""
                    DROP INDEX IF EXISTS
                    idx_observations_severity
                """)

            unindexed_plan = query_plan(db)
            unindexed_results = execute_query(db)
            unindexed_time = measure_query(db)

            # Restore the severity index.
            with db.conn:
                db.conn.execute("""
                    CREATE INDEX idx_observations_severity
                    ON observations(severity)
                """)

            indexed_plan = query_plan(db)
            indexed_results = execute_query(db)
            indexed_time = measure_query(db)

            # Verify that indexing does not change results.
            assert unindexed_results == indexed_results

            assert any(
                "idx_observations_severity" in row[3]
                for row in indexed_plan
            ), "Expected severity index was not used"

            speedup = unindexed_time / indexed_time

            reduction = (
                (unindexed_time - indexed_time)
                / unindexed_time
            ) * 100

            print("\nCORRECTNESS CHECK")
            print("-" * 60)
            print("Identical query results: PASSED")
            print("Severity index usage: PASSED")
            print(
                f"Matching observations: "
                f"{len(indexed_results):,}"
            )

            print("\nQUERY PLANS")
            print("-" * 60)

            print("Without severity index:")

            for row in unindexed_plan:
                print(f"  {row[3]}")

            print("\nWith severity index:")

            for row in indexed_plan:
                print(f"  {row[3]}")

            print("\nPERFORMANCE RESULTS")
            print("-" * 60)

            print(
                f"Without index: "
                f"{unindexed_time:.6f} seconds"
            )

            print(
                f"With index:    "
                f"{indexed_time:.6f} seconds"
            )

            print(f"Speedup: {speedup:.2f}x")
            print(f"Execution time reduction: {reduction:.2f}%")

        finally:
            db.close()

    print("\nTemporary benchmark database removed.")


if __name__ == "__main__":
    main()
