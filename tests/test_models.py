
"""Unit tests for application data models."""

import unittest
from dataclasses import FrozenInstanceError

from enhanced.models import PortObservation


class TestPortObservation(unittest.TestCase):

    def setUp(self):
        self.observation = PortObservation(
            host="127.0.0.1",
            port=8080,
            status="open"
        )

    def test_observation_fields(self):
        self.assertEqual(self.observation.host, "127.0.0.1")
        self.assertEqual(self.observation.port, 8080)
        self.assertEqual(self.observation.status, "open")

    def test_tuple_conversion(self):
        self.assertEqual(
            self.observation.to_tuple(),
            ("127.0.0.1", 8080, "open")
        )

    def test_dictionary_conversion(self):
        self.assertEqual(
            self.observation.to_dict(),
            {
                "host": "127.0.0.1",
                "port": 8080,
                "status": "open",
            }
        )

    def test_immutability(self):
        with self.assertRaises(FrozenInstanceError):
            self.observation.port = 443

    def test_equality(self):
        other = PortObservation(
            host="127.0.0.1",
            port=8080,
            status="open"
        )

        self.assertEqual(self.observation, other)


if __name__ == "__main__":
    unittest.main()
