from dataclasses import dataclass, field
from typing import Literal, Protocol

GeocodingStatus = Literal[
    "valid",
    "ambiguous",
    "not_found",
    "timeout",
    "quota_exceeded",
    "provider_error",
]


class GeocodingConfigurationError(RuntimeError):
    """Raised when the geocoding provider is not configured."""


@dataclass(frozen=True)
class GeocodingCandidate:
    formatted_address: str
    latitude: float
    longitude: float
    place_id: str | None = None
    location_type: str | None = None


@dataclass(frozen=True)
class GeocodingResult:
    status: GeocodingStatus
    provider: str
    normalized_address: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    candidates: list[GeocodingCandidate] = field(default_factory=list)
    error_message: str | None = None


class GeocodingAdapter(Protocol):
    """Provider-agnostic interface for address geocoding."""

    def geocode(self, address: str) -> GeocodingResult:
        """Geocode a single address string."""
        ...
