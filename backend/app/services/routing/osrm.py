from datetime import datetime

import httpx

from app.core.config import settings
from app.services.routing.base import (
    DurationMatrixResult,
    RoutingProviderError,
    Waypoint,
)


class OsrmMatrixAdapter:
    """Free duration matrix via OSRM (OpenStreetMap routing engine).

    Defaults to the public OSRM demo server, which is free with no API
    key for light use. For real deployment, self-host OSRM and point
    OSRM_BASE_URL at it — no code change needed.

    Honest limitation: OSRM durations come from OSM speed profiles.
    There is NO live traffic data, so results are always reported as
    traffic_aware=False.
    """

    provider_name = "osrm"

    def __init__(
        self,
        base_url: str | None = None,
        timeout_seconds: float | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        self.base_url = (base_url or settings.osrm_base_url).rstrip("/")
        self.timeout_seconds = (
            timeout_seconds
            if timeout_seconds is not None
            else settings.routing_timeout_seconds
        )
        self._client = client

    def compute_duration_matrix(
        self, waypoints: list[Waypoint], departure_at: datetime
    ) -> DurationMatrixResult:
        n = len(waypoints)
        if n < 2:
            return DurationMatrixResult(
                provider=self.provider_name,
                traffic_aware=False,
                durations_seconds=[[0] * n for _ in range(n)],
            )

        # OSRM expects longitude,latitude order.
        coords = ";".join(f"{wp.longitude},{wp.latitude}" for wp in waypoints)
        url = f"{self.base_url}/table/v1/driving/{coords}"
        params = {"annotations": "duration"}

        try:
            if self._client is not None:
                response = self._client.get(
                    url, params=params, timeout=self.timeout_seconds
                )
            else:
                with httpx.Client(timeout=self.timeout_seconds) as client:
                    response = client.get(url, params=params)
            if response.status_code == 429:
                raise RoutingProviderError("OSRM rate limit hit; retry shortly")
            response.raise_for_status()
            payload = response.json()
        except httpx.TimeoutException as exc:
            raise RoutingProviderError("Routing provider timed out") from exc
        except httpx.HTTPError as exc:
            raise RoutingProviderError(
                f"Routing provider HTTP error: {exc.__class__.__name__}"
            ) from exc

        if payload.get("code") != "Ok":
            raise RoutingProviderError(
                f"OSRM could not compute a matrix: {payload.get('code')}"
            )
        durations = payload.get("durations")
        if not isinstance(durations, list) or len(durations) != n:
            raise RoutingProviderError("Incomplete duration matrix returned by OSRM")

        matrix: list[list[int]] = []
        for i, row in enumerate(durations):
            if not isinstance(row, list) or len(row) != n:
                raise RoutingProviderError("Incomplete duration matrix returned by OSRM")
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
