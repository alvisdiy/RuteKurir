from datetime import UTC, datetime

import httpx

from app.core.config import settings
from app.services.routing.base import (
    DurationMatrixResult,
    RoutingConfigurationError,
    RoutingProviderError,
    Waypoint,
)

GOOGLE_ROUTE_MATRIX_URL = (
    "https://routes.googleapis.com/distanceMatrix/v2:computeRouteMatrix"
)


def _parse_google_duration_seconds(duration_str: str | None) -> int:
    if not duration_str or not duration_str.endswith("s"):
        raise RoutingProviderError(f"Invalid duration format from provider: {duration_str}")
    return int(round(float(duration_str[:-1])))


class GoogleRoutesMatrixAdapter:
    """Thin adapter for Google Routes API computeRouteMatrix."""

    provider_name = "google_routes"

    def __init__(
        self,
        api_key: str | None = None,
        timeout_seconds: float | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        self.api_key = api_key if api_key is not None else settings.google_maps_api_key
        self.timeout_seconds = (
            timeout_seconds
            if timeout_seconds is not None
            else settings.routing_timeout_seconds
        )
        self._client = client

    def compute_duration_matrix(
        self, waypoints: list[Waypoint], departure_at: datetime
    ) -> DurationMatrixResult:
        if not self.api_key:
            raise RoutingConfigurationError(
                "GOOGLE_MAPS_API_KEY is not configured in backend environment"
            )

        n = len(waypoints)
        if n < 2:
            return DurationMatrixResult(
                provider=self.provider_name,
                traffic_aware=False,
                durations_seconds=[[0] * n for _ in range(n)],
            )

        now_utc = datetime.now(UTC)
        dep_utc = (
            departure_at.astimezone(UTC)
            if departure_at.tzinfo is not None
            else departure_at.replace(tzinfo=UTC)
        )
        use_traffic = dep_utc >= now_utc

        body: dict[str, object] = {
            "origins": [
                {
                    "waypoint": {
                        "location": {
                            "latLng": {
                                "latitude": wp.latitude,
                                "longitude": wp.longitude,
                            }
                        }
                    }
                }
                for wp in waypoints
            ],
            "destinations": [
                {
                    "waypoint": {
                        "location": {
                            "latLng": {
                                "latitude": wp.latitude,
                                "longitude": wp.longitude,
                            }
                        }
                    }
                }
                for wp in waypoints
            ],
            "travelMode": "DRIVE",
            "routingPreference": "TRAFFIC_AWARE" if use_traffic else "TRAFFIC_UNAWARE",
        }
        if use_traffic:
            body["departureTime"] = dep_utc.isoformat().replace("+00:00", "Z")

        headers = {
            "Content-Type": "application/json",
            "X-Goog-Api-Key": self.api_key,
            "X-Goog-FieldMask": "originIndex,destinationIndex,duration,condition,status",
        }

        try:
            if self._client is not None:
                response = self._client.post(
                    GOOGLE_ROUTE_MATRIX_URL,
                    json=body,
                    headers=headers,
                    timeout=self.timeout_seconds,
                )
            else:
                with httpx.Client(timeout=self.timeout_seconds) as client:
                    response = client.post(
                        GOOGLE_ROUTE_MATRIX_URL, json=body, headers=headers
                    )
            if response.status_code == 429:
                raise RoutingProviderError("Routing provider quota exceeded")
            response.raise_for_status()
            elements = response.json()
        except httpx.TimeoutException as exc:
            raise RoutingProviderError("Routing provider timed out") from exc
        except httpx.HTTPError as exc:
            raise RoutingProviderError(
                f"Routing provider HTTP error: {exc.__class__.__name__}"
            ) from exc

        if not isinstance(elements, list):
            raise RoutingProviderError("Unexpected response shape from routing provider")

        matrix = [[0] * n for _ in range(n)]
        seen_pairs: set[tuple[int, int]] = set()
        for item in elements:
            origin_idx = int(item["originIndex"])
            dest_idx = int(item["destinationIndex"])
            condition = item.get("condition")
            if origin_idx == dest_idx:
                matrix[origin_idx][dest_idx] = 0
                seen_pairs.add((origin_idx, dest_idx))
                continue
            if condition != "ROUTE_EXISTS":
                raise RoutingProviderError(
                    f"No route found between waypoint {origin_idx} and {dest_idx} ({condition})"
                )
            matrix[origin_idx][dest_idx] = _parse_google_duration_seconds(
                item.get("duration")
            )
            seen_pairs.add((origin_idx, dest_idx))

        if len(seen_pairs) < n * n:
            raise RoutingProviderError("Incomplete duration matrix returned by provider")

        return DurationMatrixResult(
            provider=self.provider_name,
            traffic_aware=use_traffic,
            durations_seconds=matrix,
        )
