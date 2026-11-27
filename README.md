# Port-8080-Discovery-Test — Milestone Four
Python 3.9+; standard library only. Original scanner preserved in original/. The enhanced package reconstructs the earlier documented features, not the exact missing milestone submissions. The new SQLite layer is integrated with local scan history and scoring. Only IPv4 loopback checks are permitted in the enhanced scanner (maximum 128 ports per run).

From this directory:
```
python -m unittest discover -s tests -v
python -m enhanced --db lab.sqlite3 scan 127.0.0.1 8080 8080
python -m enhanced --db lab.sqlite3 history 127.0.0.1 --minimum 0
python -m enhanced --db lab.sqlite3 note 1 "Local lab observation"
python -m enhanced --db lab.sqlite3 purge 30
```
Use the actual session ID returned by scan. Purge permanently deletes sessions older than the specified number of days and their observations and notes. Back up first. JSON output can be redirected to a file. The most recent session for the same host is the comparison baseline; missing ports are unknown. Scores are investigative leads, not proof of compromise.

## Schema
Targets 1:N scan_sessions; scan_sessions 1:N observations and 1:N analyst_notes. Observations have a composite primary key (session_id, port). Foreign keys and cascading deletes preserve integrity. Parameterized queries bind values; transactions roll back failed writes. Indexes cover target/time, time and severity. The test suite verifies persistence, constraints, rollback, parameter binding, retention and index selection for a severity query. No performance speedup is claimed.

## Limitations and publication
Local single-user database, no encryption or authentication layer. Protect the database with OS file permissions; do not enter sensitive notes or publish real scan records. Notes are stored but no note-reading CLI is provided. Tests use synthetic observations; live network behavior is not verified by this test suite. Review instructor feedback before publishing. Keep the original and enhanced directories separate, exclude *.sqlite3 and __pycache__ from Git, and update the ePortfolio with the narrative and repository link after approval. No GitHub changes have been made.
