
"""Unit tests for the refactored scanning engine."""

import unittest
from unittest.mock import patch
from enhanced.models import PortObservation
from enhanced.scanner import scan_observations

from enhanced.scanner import (
    validate_target,
    validate_port_range,
    check_port,
    scan,
)


class TestTargetValidation(unittest.TestCase):

    def test_valid_loopback(self):
        self.assertEqual(
            validate_target("127.0.0.1"),
            "127.0.0.1"
        )

    def test_external_target(self):
        with self.assertRaises(ValueError):
            validate_target("192.0.2.1")

    def test_invalid_address(self):
        with self.assertRaises(ValueError):
            validate_target("invalid-address")

    def test_ipv6_rejected(self):
        with self.assertRaises(ValueError):
            validate_target("::1")


class TestPortValidation(unittest.TestCase):

    def test_valid_range(self):
        validate_port_range(8000, 8080)

    def test_invalid_lower_bound(self):
        with self.assertRaises(ValueError):
            validate_port_range(0, 80)

    def test_invalid_upper_bound(self):
        with self.assertRaises(ValueError):
            validate_port_range(65535, 65536)

    def test_reversed_range(self):
        with self.assertRaises(ValueError):
            validate_port_range(8080, 8000)

    def test_maximum_range(self):
        validate_port_range(1, 128)

    def test_excessive_range(self):
        with self.assertRaises(ValueError):
            validate_port_range(1, 129)

    def test_non_integer_port(self):
        with self.assertRaises(ValueError):
            validate_port_range("80", 81)


class TestPortChecks(unittest.TestCase):

    @patch("enhanced.scanner.socket.socket")
    def test_open_port(self, mock_socket):
        connection = mock_socket.return_value.__enter__.return_value
        connection.connect_ex.return_value = 0

        self.assertEqual(
            check_port("127.0.0.1", 8080),
            "open"
        )

    @patch("enhanced.scanner.socket.socket")
    def test_unavailable_port(self, mock_socket):
        connection = mock_socket.return_value.__enter__.return_value
        connection.connect_ex.return_value = 1

        self.assertEqual(
            check_port("127.0.0.1", 8080),
            "closed_or_filtered"
        )

    @patch("enhanced.scanner.socket.socket")
    def test_socket_error(self, mock_socket):
        mock_socket.side_effect = OSError("Simulated error")

        self.assertEqual(
            check_port("127.0.0.1", 8080),
            "unknown"
        )

    @patch("enhanced.scanner.check_port")
    def test_scan_results(self, mock_check):
        mock_check.return_value = "open"

        results = scan("127.0.0.1", 8080, 8081)

        self.assertEqual(results, [
            ("127.0.0.1", 8080, "open"),
            ("127.0.0.1", 8081, "open"),
        ])

    
    @patch("enhanced.scanner.check_port")
    def test_structured_observations(self, mock_check):
        mock_check.return_value = "open"

        results = scan_observations(
            "127.0.0.1", 8080, 8081
        )

        self.assertEqual(results, [
            PortObservation("127.0.0.1", 8080, "open"),
            PortObservation("127.0.0.1", 8081, "open"),
        ])

        self.assertIsInstance(results[0], PortObservation)



if __name__ == "__main__":
    unittest.main()
