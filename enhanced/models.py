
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
