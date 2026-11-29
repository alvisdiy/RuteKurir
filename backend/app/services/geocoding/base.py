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


def candidates_clustered(
    candidates: list[GeocodingCandidate], radius_meters: float = 300.0
) -> bool:
    """True when every candidate sits within `radius_meters` of the first.

    OSM-based geocoders often return several objects for one place (the
    building, its entrance, the named area). Those describe the same
    destination, so picking the top-ranked one is safe. Candidates
    kilometres apart are genuinely different places and must stay
    ambiguous for the user to confirm.
    """
    if len(candidates) < 2:
        return True
    import math

    first = candidates[0]
    lat1 = math.radians(first.latitude)
    for other in candidates[1:]:
        dlat = math.radians(other.latitude - first.latitude)
        dlng = math.radians(other.longitude - first.longitude)
        a = (
            math.sin(dlat / 2) ** 2
            + math.cos(lat1)
            * math.cos(math.radians(other.latitude))
            * math.sin(dlng / 2) ** 2
        )
        distance = 2 * 6_371_000 * math.asin(math.sqrt(a))
        if distance > radius_meters:
            return False
    return True


class GeocodingAdapter(Protocol):
    """Provider-agnostic interface for address geocoding."""

    def geocode(self, address: str) -> GeocodingResult:
        """Geocode a single address string."""
        ...
