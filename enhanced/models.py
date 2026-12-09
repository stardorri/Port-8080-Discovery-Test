
"""Structured data models for network monitoring."""

from dataclasses import dataclass
from typing import Literal


PortStatus = Literal[
    "open",
    "closed_or_filtered",
    "unknown"
]


@dataclass(frozen=True, slots=True)
class PortObservation:
    """Represent the observed state of a TCP port."""

    host: str
    port: int
    status: PortStatus

    def to_tuple(self) -> tuple[str, int, str]:
        """Convert to the legacy observation format."""
        return self.host, self.port, self.status

    def to_dict(self) -> dict[str, str | int]:
        """Convert to a JSON-compatible dictionary."""
        return {
            "host": self.host,
            "port": self.port,
            "status": self.status,
        }


@dataclass(frozen=True, slots=True)
class AnalysisFinding:
    """Represent a prioritized network exposure finding."""

    host: str
    port: int
    previous_status: PortStatus
    current_status: PortStatus
    score: int
    reasons: tuple[str, ...]

    def to_tuple(self) -> tuple[int, str, int, str, str]:
        """Convert to the legacy priority queue format."""
        return (
            -self.score,
            self.host,
            self.port,
            self.previous_status,
            self.current_status,
        )

    def to_dict(self) -> dict:
        """Convert to a JSON-compatible dictionary."""
        return {
            "host": self.host,
            "port": self.port,
            "previous_status": self.previous_status,
            "current_status": self.current_status,
            "score": self.score,
            "reasons": list(self.reasons),
        }


@dataclass(frozen=True, slots=True)
class ScoringPolicy:
    """Define configurable investigative priority weights."""

    newly_open: int = 50
    unexpected_open: int = 20
    newly_unavailable: int = 10

    def __post_init__(self):
        """Reject invalid scoring weights."""
        weights = (
            self.newly_open,
            self.unexpected_open,
            self.newly_unavailable,
        )

        if any(type(weight) is not int or weight < 0
               for weight in weights):
            raise ValueError(
                "Scoring weights must be non-negative integers"
            )
