import httpx

from app.core.config import settings
from app.services.geocoding.base import (
    GeocodingCandidate,
    GeocodingConfigurationError,
    GeocodingResult,
)

GOOGLE_GEOCODE_URL = "https://maps.googleapis.com/maps/api/geocode/json"


class GoogleGeocodingAdapter:
    """Thin adapter for Google Geocoding API."""

    provider_name = "google_geocoding"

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
            else settings.geocoding_timeout_seconds
        )
        self._client = client

    def geocode(self, address: str) -> GeocodingResult:
        if not self.api_key:
            raise GeocodingConfigurationError(
                "GOOGLE_MAPS_API_KEY is not configured in backend environment"
            )

        params = {
            "address": address,
            "key": self.api_key,
            "region": "id",
        }

        try:
            if self._client is not None:
                response = self._client.get(
                    GOOGLE_GEOCODE_URL, params=params, timeout=self.timeout_seconds
                )
            else:
                with httpx.Client(timeout=self.timeout_seconds) as client:
                    response = client.get(GOOGLE_GEOCODE_URL, params=params)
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

        api_status = payload.get("status")
        if api_status == "ZERO_RESULTS":
            return GeocodingResult(
                status="not_found",
                provider=self.provider_name,
                error_message="Address could not be found",
            )

        if api_status in ("OVER_DAILY_LIMIT", "OVER_QUERY_LIMIT"):
            return GeocodingResult(
                status="quota_exceeded",
                provider=self.provider_name,
                error_message=payload.get("error_message")
                or "Geocoding provider quota exceeded",
            )

        if api_status != "OK":
            return GeocodingResult(
                status="provider_error",
                provider=self.provider_name,
                error_message=payload.get("error_message")
                or f"Geocoding failed with status: {api_status}",
            )

        raw_results = payload.get("results") or []
        if not raw_results:
            return GeocodingResult(
                status="not_found",
                provider=self.provider_name,
                error_message="Address could not be found",
            )

        candidates = [
            GeocodingCandidate(
                formatted_address=item["formatted_address"],
                latitude=float(item["geometry"]["location"]["lat"]),
                longitude=float(item["geometry"]["location"]["lng"]),
                place_id=item.get("place_id"),
                location_type=item.get("geometry", {}).get("location_type"),
            )
            for item in raw_results
            if "formatted_address" in item
            and "geometry" in item
            and "location" in item["geometry"]
        ]

        if not candidates:
            return GeocodingResult(
                status="not_found",
                provider=self.provider_name,
                error_message="Provider returned no usable coordinates",
            )

        first_raw = raw_results[0]
        is_ambiguous = len(candidates) > 1 or bool(first_raw.get("partial_match"))
        if is_ambiguous:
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
