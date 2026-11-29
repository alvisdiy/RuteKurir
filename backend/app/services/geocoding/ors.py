import httpx

from app.core.config import settings
from app.services.geocoding.base import (
    GeocodingCandidate,
    GeocodingConfigurationError,
    GeocodingResult,
    candidates_clustered,
)

ORS_GEOCODE_URL = "https://api.openrouteservice.org/geocode/search"


class OrsGeocodingAdapter:
    """Geocoding via openrouteservice (Pelias) — free Standard plan key.

    Free tier checked 2026-11-29: 3,000 geocoding requests/day, no card.
    Data is OpenStreetMap-based, like Nominatim, but with a proper API
    key and higher limits.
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
            else settings.geocoding_timeout_seconds
        )
        self._client = client

    def geocode(self, address: str) -> GeocodingResult:
        if not self.api_key:
            raise GeocodingConfigurationError(
                "ORS_API_KEY is not configured in backend environment"
            )
        params = {
            "api_key": self.api_key,
            "text": address,
            "boundary.country": "ID",
            "size": "5",
        }
        try:
            if self._client is not None:
                response = self._client.get(
                    ORS_GEOCODE_URL, params=params, timeout=self.timeout_seconds
                )
            else:
                with httpx.Client(timeout=self.timeout_seconds) as client:
                    response = client.get(ORS_GEOCODE_URL, params=params)
            if response.status_code == 429:
                return GeocodingResult(
                    status="quota_exceeded",
                    provider=self.provider_name,
                    error_message="openrouteservice rate limit hit",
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

        features = payload.get("features") or []
        candidates: list[GeocodingCandidate] = []
        for item in features:
            geometry = item.get("geometry") or {}
            coords = geometry.get("coordinates") or []
            props = item.get("properties") or {}
            if len(coords) != 2 or not props.get("label"):
                continue
            candidates.append(
                GeocodingCandidate(
                    formatted_address=props["label"],
                    latitude=float(coords[1]),
                    longitude=float(coords[0]),
                    place_id=props.get("id"),
                    location_type=props.get("layer"),
                )
            )

        if not candidates:
            return GeocodingResult(
                status="not_found",
                provider=self.provider_name,
                error_message="Address could not be found in OpenStreetMap data",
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
