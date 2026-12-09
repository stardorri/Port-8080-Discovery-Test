
"""Unit tests for scoring and priority algorithms."""

import unittest

from enhanced.analysis import analyze, prioritize, analyze_top_k
from enhanced.models import PortObservation, ScoringPolicy


class TestAnalysis(unittest.TestCase):

    def observation(self, port, status):
        """Create a local test observation."""
        return PortObservation("127.0.0.1", port, status)

    def test_newly_open_service(self):
        previous = [self.observation(8080, "closed_or_filtered")]
        current = [self.observation(8080, "open")]

        findings = analyze(previous, current)

        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].score, 50)
        self.assertEqual(
            findings[0].reasons,
            ("Newly open service",)
        )

    def test_unexpected_open_service(self):
        current = [self.observation(8081, "open")]

        findings = analyze([], current)

        self.assertEqual(findings[0].score, 20)
        self.assertEqual(
            findings[0].reasons,
            ("Unexpected open service",)
        )

    def test_combined_scoring(self):
        previous = [self.observation(8081, "closed_or_filtered")]
        current = [self.observation(8081, "open")]

        findings = analyze(previous, current)

        self.assertEqual(findings[0].score, 70)
        self.assertEqual(
            findings[0].reasons,
            (
                "Newly open service",
                "Unexpected open service",
            )
        )

    def test_newly_unavailable_service(self):
        previous = [self.observation(8080, "open")]
        current = [self.observation(8080, "closed_or_filtered")]

        findings = analyze(previous, current)

        self.assertEqual(findings[0].score, 10)
        self.assertEqual(
            findings[0].reasons,
            ("Previously open service now unavailable",)
        )

    def test_unchanged_expected_service(self):
        previous = [self.observation(8080, "open")]
        current = [self.observation(8080, "open")]

        self.assertEqual(analyze(previous, current), [])

    def test_missing_history(self):
        current = [self.observation(8080, "open")]

        self.assertEqual(analyze([], current), [])

    def test_unknown_status(self):
        previous = [self.observation(8080, "open")]
        current = [self.observation(8080, "unknown")]

        self.assertEqual(analyze(previous, current), [])

    def test_custom_scoring_policy(self):
        previous = [self.observation(8081, "closed_or_filtered")]
        current = [self.observation(8081, "open")]

        policy = ScoringPolicy(
            newly_open=100,
            unexpected_open=40,
            newly_unavailable=5,
        )

        findings = analyze(previous, current, policy=policy)

        self.assertEqual(findings[0].score, 140)

    def test_custom_expected_ports(self):
        current = [self.observation(443, "open")]

        findings = analyze([], current, expected=(443,))

        self.assertEqual(findings, [])

    def test_zero_weight_policy(self):
        previous = [self.observation(8081, "closed_or_filtered")]
        current = [self.observation(8081, "open")]

        policy = ScoringPolicy(0, 0, 0)

        self.assertEqual(
            analyze(previous, current, policy=policy),
            []
        )

    def test_priority_ordering(self):
        previous = [
            self.observation(8080, "closed_or_filtered"),
            self.observation(8081, "closed_or_filtered"),
            self.observation(8082, "open"),
        ]

        current = [
            self.observation(8082, "closed_or_filtered"),
            self.observation(8080, "open"),
            self.observation(8081, "open"),
        ]

        findings = analyze(previous, current)

        self.assertEqual(
            [item.score for item in findings],
            [70, 50, 10]
        )

    def test_equal_score_ordering(self):
        current = [
            self.observation(8083, "open"),
            self.observation(8081, "open"),
            self.observation(8082, "open"),
        ]

        findings = analyze([], current)

        self.assertEqual(
            [item.port for item in findings],
            [8081, 8082, 8083]
        )

    def test_duplicate_observations(self):
        observation = self.observation(8081, "open")

        findings = analyze([], [observation, observation])

        self.assertEqual(len(findings), 2)
        self.assertEqual(findings[0], findings[1])

    def test_empty_snapshots(self):
        self.assertEqual(analyze([], []), [])

    def test_legacy_compatibility(self):
        previous = [
            ("127.0.0.1", 8080, "closed_or_filtered")
        ]

        current = [
            ("127.0.0.1", 8080, "open")
        ]

        self.assertEqual(
            prioritize(previous, current),
            [
                (-50, "127.0.0.1", 8080,
                 "closed_or_filtered", "open")
            ]
        )


class TestTopKAnalysis(unittest.TestCase):

    def setUp(self):
        self.previous = [
            PortObservation(
                "127.0.0.1", 8080, "closed_or_filtered"
            ),
            PortObservation(
                "127.0.0.1", 8081, "closed_or_filtered"
            ),
            PortObservation(
                "127.0.0.1", 8082, "open"
            ),
        ]

        self.current = [
            PortObservation("127.0.0.1", 8080, "open"),
            PortObservation("127.0.0.1", 8081, "open"),
            PortObservation(
                "127.0.0.1", 8082, "closed_or_filtered"
            ),
        ]

    def test_top_one(self):
        findings = analyze_top_k(
            self.previous, self.current, k=1
        )

        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].score, 70)

    def test_top_two(self):
        findings = analyze_top_k(
            self.previous, self.current, k=2
        )

        self.assertEqual(
            [item.score for item in findings],
            [70, 50]
        )

    def test_matches_full_analysis(self):
        full = analyze(self.previous, self.current)

        for k in range(1, 5):
            with self.subTest(k=k):
                limited = analyze_top_k(
                    self.previous, self.current, k=k
                )

                self.assertEqual(limited, full[:k])

    def test_k_exceeds_findings(self):
        findings = analyze_top_k(
            self.previous, self.current, k=100
        )

        self.assertEqual(len(findings), 3)

    def test_empty_snapshots(self):
        self.assertEqual(analyze_top_k([], [], k=5), [])

    def test_invalid_k(self):
        for value in (0, -1, 2.5, True):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    analyze_top_k(
                        self.previous,
                        self.current,
                        k=value
                    )

    def test_equal_score_ordering(self):
        current = [
            PortObservation("127.0.0.1", 8083, "open"),
            PortObservation("127.0.0.1", 8081, "open"),
            PortObservation("127.0.0.1", 8082, "open"),
        ]

        findings = analyze_top_k([], current, k=2)

        self.assertEqual(
            [item.port for item in findings],
            [8081, 8082]
        )

    def test_custom_policy(self):
        policy = ScoringPolicy(
            newly_open=100,
            unexpected_open=40,
            newly_unavailable=5,
        )

        findings = analyze_top_k(
            self.previous,
            self.current,
            k=1,
            policy=policy,
        )

        self.assertEqual(findings[0].score, 140)


if __name__ == "__main__":
    unittest.main()
