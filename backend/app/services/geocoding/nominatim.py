import time

import httpx

from app.core.config import settings
from app.services.geocoding.base import (
    GeocodingCandidate,
    GeocodingResult,
    candidates_clustered,
)

NOMINATIM_SEARCH_URL = "https://nominatim.openstreetmap.org/search"

# Public Nominatim usage policy: max 1 request/second, identifying
# User-Agent required, no bulk/autocomplete use. The adapter enforces
# the rate limit between calls made through the same instance (one
# validate-addresses batch shares one adapter instance).
_MIN_INTERVAL_SECONDS = 1.1


class NominatimGeocodingAdapter:
    """Free geocoding via the public OpenStreetMap Nominatim service.

    No API key. Coverage follows OpenStreetMap data, which is thinner
    than Google's for Indonesian street addresses; ambiguous or missing
    results are reported honestly so the UI can ask the courier to
    confirm a candidate or drop a manual pin.
    """

    provider_name = "nominatim"

    def __init__(
        self,
        base_url: str | None = None,
        user_agent: str | None = None,
        timeout_seconds: float | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        self.base_url = base_url or settings.nominatim_base_url
        self.user_agent = user_agent or settings.nominatim_user_agent
        self.timeout_seconds = (
            timeout_seconds
            if timeout_seconds is not None
            else settings.geocoding_timeout_seconds
        )
        self._client = client
        self._last_call_at: float | None = None

    def _throttle(self) -> None:
        if self._last_call_at is not None:
            wait = _MIN_INTERVAL_SECONDS - (time.monotonic() - self._last_call_at)
            if wait > 0:
                time.sleep(wait)
        self._last_call_at = time.monotonic()

    def geocode(self, address: str) -> GeocodingResult:
        self._throttle()
        params = {
            "q": address,
            "format": "jsonv2",
            "addressdetails": "1",
            "limit": "5",
            "countrycodes": "id",
        }
        headers = {"User-Agent": self.user_agent, "Accept": "application/json"}

        try:
            if self._client is not None:
                response = self._client.get(
                    self.base_url,
                    params=params,
                    headers=headers,
                    timeout=self.timeout_seconds,
                )
            else:
                with httpx.Client(timeout=self.timeout_seconds) as client:
                    response = client.get(
                        self.base_url, params=params, headers=headers
                    )
            if response.status_code == 429:
                return GeocodingResult(
                    status="quota_exceeded",
                    provider=self.provider_name,
                    error_message="Nominatim rate limit hit; wait a moment and retry",
                )
            response.raise_for_status()
            payload = response.json()
        except httpx.TimeoutException:
            return GeocodingResult(
                status="timeout",
                provider=self.provider_name,
                error_message="Geocoding provider timed out",
            )
        except httpx.HTTPError as exc:
            return GeocodingResult(
                status="provider_error",
                provider=self.provider_name,
                error_message=f"Geocoding HTTP error: {exc.__class__.__name__}",
            )

        if not isinstance(payload, list) or not payload:
            return GeocodingResult(
                status="not_found",
                provider=self.provider_name,
                error_message="Address could not be found in OpenStreetMap data",
            )

        candidates = [
            GeocodingCandidate(
                formatted_address=item["display_name"],
                latitude=float(item["lat"]),
                longitude=float(item["lon"]),
                place_id=f"{item.get('osm_type', '')}:{item.get('osm_id', '')}",
                location_type=item.get("type") or item.get("class"),
            )
            for item in payload
            if "display_name" in item and "lat" in item and "lon" in item
        ]
        if not candidates:
            return GeocodingResult(
                status="not_found",
                provider=self.provider_name,
                error_message="Provider returned no usable coordinates",
            )

        if len(candidates) > 1 and not candidates_clustered(candidates):
            return GeocodingResult(
                status="ambiguous",
                provider=self.provider_name,
                candidates=candidates[:5],
                error_message="Address is ambiguous; please review and confirm",
            )

        best = candidates[0]
        return GeocodingResult(
            status="valid",
            provider=self.provider_name,
            normalized_address=best.formatted_address,
            latitude=best.latitude,
            longitude=best.longitude,
            candidates=[best],
        )
