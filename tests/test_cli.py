
"""Automated tests for the command-line interface."""

import io
import json
import tempfile
import unittest

from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

from enhanced.__main__ import main
from enhanced.models import PortObservation


class TestCLI(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

        self.db_path = str(
            Path(self.temp_dir.name) / "test.sqlite3"
        )

    def run_cli(self, *args):
        """Execute a CLI command and capture its output."""

        stdout = io.StringIO()
        stderr = io.StringIO()

        with redirect_stdout(stdout), redirect_stderr(stderr):
            exit_code = main([
                "--db", self.db_path, *args
            ])

        return exit_code, stdout.getvalue(), stderr.getvalue()

    @patch("enhanced.__main__.scan_observations")
    def test_successful_scan(self, mock_scan):
        mock_scan.return_value = [
            PortObservation("127.0.0.1", 8080, "open"),
            PortObservation(
                "127.0.0.1", 8081, "closed_or_filtered"
            ),
        ]

        code, output, error = self.run_cli(
            "scan", "127.0.0.1", "8080", "8081"
        )

        result = json.loads(output)

        self.assertEqual(code, 0)
        self.assertEqual(error, "")
        self.assertEqual(result["target"], "127.0.0.1")
        self.assertEqual(result["summary"]["total"], 2)
        self.assertEqual(result["summary"]["open"], 1)
        self.assertEqual(
            result["summary"]["closed_or_filtered"], 1
        )
        self.assertEqual(result["summary"]["unknown"], 0)
        self.assertEqual(len(result["observations"]), 2)
        self.assertEqual(result["observations"][0]["port"], 8080)

    def test_invalid_port_range(self):
        code, output, error = self.run_cli(
            "scan", "127.0.0.1", "8082", "8080"
        )

        self.assertEqual(code, 1)
        self.assertEqual(output, "")
        self.assertIn("Input error", error)

    def test_unauthorized_target(self):
        code, output, error = self.run_cli(
            "scan", "192.0.2.1", "8080", "8080"
        )

        self.assertEqual(code, 1)
        self.assertIn("loopback", error)

    def test_empty_history(self):
        code, output, error = self.run_cli(
            "history", "127.0.0.1"
        )

        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output), [])

    def test_negative_minimum_score(self):
        code, output, error = self.run_cli(
            "history", "127.0.0.1", "--minimum", "-1"
        )

        self.assertEqual(code, 1)
        self.assertIn("Minimum score", error)

    def test_empty_note(self):
        code, output, error = self.run_cli(
            "note", "1", "   "
        )

        self.assertEqual(code, 1)
        self.assertIn("cannot be empty", error)

    def test_invalid_session_id(self):
        code, output, error = self.run_cli(
            "note", "0", "Test note"
        )

        self.assertEqual(code, 1)
        self.assertIn("Session ID", error)

    def test_invalid_retention_period(self):
        code, output, error = self.run_cli(
            "purge", "0"
        )

        self.assertEqual(code, 1)
        self.assertIn("Retention", error)

    def test_successful_purge(self):
        code, output, error = self.run_cli(
            "purge", "30"
        )

        self.assertEqual(code, 0)
        self.assertEqual(
            json.loads(output),
            {"deleted_sessions": 0}
        )


if __name__ == "__main__":
    unittest.main()
