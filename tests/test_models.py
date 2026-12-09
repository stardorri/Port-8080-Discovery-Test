
"""Unit tests for application data models."""

import unittest
from dataclasses import FrozenInstanceError

from enhanced.models import PortObservation
from enhanced.models import AnalysisFinding, ScoringPolicy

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


class TestAnalysisFinding(unittest.TestCase):

    def setUp(self):
        self.finding = AnalysisFinding(
            host="127.0.0.1",
            port=8080,
            previous_status="closed_or_filtered",
            current_status="open",
            score=50,
            reasons=("Newly open service",),
        )

    def test_finding_fields(self):
        self.assertEqual(self.finding.score, 50)
        self.assertEqual(self.finding.port, 8080)
        self.assertEqual(
            self.finding.previous_status,
            "closed_or_filtered"
        )
        self.assertEqual(self.finding.current_status, "open")

    def test_legacy_conversion(self):
        self.assertEqual(
            self.finding.to_tuple(),
            (-50, "127.0.0.1", 8080,
             "closed_or_filtered", "open")
        )

    def test_dictionary_conversion(self):
        self.assertEqual(
            self.finding.to_dict(),
            {
                "host": "127.0.0.1",
                "port": 8080,
                "previous_status": "closed_or_filtered",
                "current_status": "open",
                "score": 50,
                "reasons": ["Newly open service"],
            }
        )

    def test_immutability(self):
        with self.assertRaises(FrozenInstanceError):
            self.finding.score = 100


class TestScoringPolicy(unittest.TestCase):

    def test_default_weights(self):
        policy = ScoringPolicy()

        self.assertEqual(policy.newly_open, 50)
        self.assertEqual(policy.unexpected_open, 20)
        self.assertEqual(policy.newly_unavailable, 10)

    def test_custom_weights(self):
        policy = ScoringPolicy(
            newly_open=100,
            unexpected_open=40,
            newly_unavailable=5,
        )

        self.assertEqual(policy.newly_open, 100)
        self.assertEqual(policy.unexpected_open, 40)
        self.assertEqual(policy.newly_unavailable, 5)

    def test_negative_weight(self):
        with self.assertRaises(ValueError):
            ScoringPolicy(newly_open=-1)

    def test_noninteger_weight(self):
        with self.assertRaises(ValueError):
            ScoringPolicy(unexpected_open=2.5)

    def test_zero_weight(self):
        policy = ScoringPolicy(newly_unavailable=0)
        self.assertEqual(policy.newly_unavailable, 0)

    def test_immutability(self):
        policy = ScoringPolicy()

        with self.assertRaises(FrozenInstanceError):
            policy.newly_open = 100

if __name__ == "__main__":
    unittest.main()
