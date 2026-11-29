from datetime import datetime

import httpx

from app.core.config import settings
from app.services.routing.base import (
    DurationMatrixResult,
    RoutingConfigurationError,
    RoutingProviderError,
    Waypoint,
)

ORS_MATRIX_URL = "https://api.openrouteservice.org/v2/matrix/driving-car"


class OrsMatrixAdapter:
    """Duration matrix via openrouteservice — free Standard plan key.

    Free tier checked 2026-11-29: 500 matrix requests/day, up to 3,500
    locations per request (a 30-stop manifest fits in one call).
    Durations are OSM speed-profile based: no live traffic.
    """

    provider_name = "openrouteservice"

    def __init__(
        self,
        api_key: str | None = None,
        timeout_seconds: float | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        self.api_key = api_key if api_key is not None else settings.ors_api_key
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
                "ORS_API_KEY is not configured in backend environment"
            )
        n = len(waypoints)
        if n < 2:
            return DurationMatrixResult(
                provider=self.provider_name,
                traffic_aware=False,
                durations_seconds=[[0] * n for _ in range(n)],
            )

        body = {
            # ORS expects [longitude, latitude] pairs.
            "locations": [[wp.longitude, wp.latitude] for wp in waypoints],
            "metrics": ["duration"],
        }
        headers = {
            "Authorization": self.api_key,
            "Content-Type": "application/json",
        }
        try:
            if self._client is not None:
                response = self._client.post(
                    ORS_MATRIX_URL, json=body, headers=headers,
                    timeout=self.timeout_seconds,
                )
            else:
                with httpx.Client(timeout=self.timeout_seconds) as client:
                    response = client.post(ORS_MATRIX_URL, json=body, headers=headers)
            if response.status_code in (403, 429):
                raise RoutingProviderError("openrouteservice quota exceeded")
            response.raise_for_status()
            payload = response.json()
        except httpx.TimeoutException as exc:
            raise RoutingProviderError("Routing provider timed out") from exc
        except httpx.HTTPError as exc:
            raise RoutingProviderError(
                f"Routing provider HTTP error: {exc.__class__.__name__}"
            ) from exc

        durations = payload.get("durations")
        if not isinstance(durations, list) or len(durations) != n:
            raise RoutingProviderError("Incomplete duration matrix returned by ORS")

        matrix: list[list[int]] = []
        for i, row in enumerate(durations):
            if not isinstance(row, list) or len(row) != n:
                raise RoutingProviderError("Incomplete duration matrix returned by ORS")
            out_row: list[int] = []
            for j, value in enumerate(row):
                if value is None:
                    if i == j:
                        out_row.append(0)
                        continue
                    raise RoutingProviderError(
                        f"No route found between waypoint {i} and {j}"
                    )
                out_row.append(int(round(float(value))))
            matrix.append(out_row)

        return DurationMatrixResult(
            provider=self.provider_name,
            traffic_aware=False,
            durations_seconds=matrix,
        )
