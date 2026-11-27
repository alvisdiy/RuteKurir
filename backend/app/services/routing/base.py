from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


class RoutingConfigurationError(RuntimeError):
    """Raised when the routing provider is not configured."""


class RoutingProviderError(RuntimeError):
    """Raised when the routing provider fails, times out, or exceeds quota."""


@dataclass(frozen=True)
class Waypoint:
    latitude: float
    longitude: float


@dataclass(frozen=True)
class DurationMatrixResult:
    provider: str
    traffic_aware: bool
    durations_seconds: list[list[int]]


class RoutingMatrixAdapter(Protocol):
    """Provider-agnostic interface for travel duration matrix computation."""

    def compute_duration_matrix(
        self, waypoints: list[Waypoint], departure_at: datetime
    ) -> DurationMatrixResult:
        """Return an NxN matrix of travel durations in seconds."""
        ...
