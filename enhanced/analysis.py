
"""Compare snapshots and prioritize investigative leads, not attack claims."""

import heapq

from .models import (
    PortObservation,
    PortStatus,
    AnalysisFinding,
    ScoringPolicy,
)


def evaluate_observation(
    observation: PortObservation,
    previous_status: PortStatus,
    expected: set[int],
    policy: ScoringPolicy,
) -> AnalysisFinding:
    """Evaluate an observation using configurable scoring rules."""

    score = 0
    reasons: list[str] = []

    if (
        previous_status == "closed_or_filtered"
        and observation.status == "open"
    ):
        score += policy.newly_open
        reasons.append("Newly open service")

    if (
        observation.status == "open"
        and observation.port not in expected
    ):
        score += policy.unexpected_open
        reasons.append("Unexpected open service")

    if (
        previous_status == "open"
        and observation.status == "closed_or_filtered"
    ):
        score += policy.newly_unavailable
        reasons.append("Previously open service now unavailable")

    return AnalysisFinding(
        host=observation.host,
        port=observation.port,
        previous_status=previous_status,
        current_status=observation.status,
        score=score,
        reasons=tuple(reasons),
    )



def generate_findings(
    previous: list[PortObservation],
    current: list[PortObservation],
    expected: tuple[int, ...] = (8080,),
    policy: ScoringPolicy | None = None,
):
    """Generate scored findings without sorting or storing them."""

    if policy is None:
        policy = ScoringPolicy()

    expected_ports = set(expected)

    prior = {
        (item.host, item.port): item.status
        for item in previous
    }

    for observation in current:
        previous_status = prior.get(
            (observation.host, observation.port),
            "unknown"
        )

        finding = evaluate_observation(
            observation,
            previous_status,
            expected_ports,
            policy,
        )

        if finding.score > 0:
            yield finding


def analyze(
    previous: list[PortObservation],
    current: list[PortObservation],
    expected: tuple[int, ...] = (8080,),
    policy: ScoringPolicy | None = None,
) -> list[AnalysisFinding]:
    """Return all findings in priority order."""

    queue = []

    for index, finding in enumerate(
        generate_findings(previous, current, expected, policy)
    ):
        heapq.heappush(
            queue,
            (*finding.to_tuple(), index, finding)
        )

    return [
        heapq.heappop(queue)[-1]
        for _ in range(len(queue))
    ]


def analyze_top_k(
    previous: list[PortObservation],
    current: list[PortObservation],
    k: int = 10,
    expected: tuple[int, ...] = (8080,),
    policy: ScoringPolicy | None = None,
) -> list[AnalysisFinding]:
    """Return only the K highest-priority findings."""

    if type(k) is not int or k < 1:
        raise ValueError("K must be a positive integer")

    findings = generate_findings(
        previous,
        current,
        expected,
        policy,
    )

    return heapq.nsmallest(
        k,
        findings,
        key=lambda finding: finding.to_tuple()
    )


def prioritize(previous, current, expected=(8080,)):
    """Maintain compatibility with the legacy tuple interface."""

    previous_observations = [
        PortObservation(*item) for item in previous
    ]

    current_observations = [
        PortObservation(*item) for item in current
    ]

    findings = analyze(
        previous_observations,
        current_observations,
        expected,
    )

    return [
        finding.to_tuple()
        for finding in findings
    ]
