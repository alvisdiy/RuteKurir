from datetime import UTC, datetime
import io

import httpx
import pytest

from app.api.ocr import get_ocr_adapter
from app.api.routes import get_routing_adapter
from app.api.stops import get_geocoding_adapter
from app.services.geocoding import (
    GeocodingConfigurationError,
    NominatimGeocodingAdapter,
    OrsGeocodingAdapter,
)
from app.services.ocr import RapidOcrAdapter
from app.services.ocr.rapidocr import lines_from_rapidocr_result
from app.services.routing import OrsMatrixAdapter, OsrmMatrixAdapter, Waypoint


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_default_factories_are_free_providers() -> None:
    # Zero-key defaults: Nominatim geocoding, OSRM routing, RapidOCR.
    assert get_geocoding_adapter().provider_name == "nominatim"
    assert get_routing_adapter().provider_name == "osrm"
    assert get_ocr_adapter().provider_name == "rapidocr"


def test_nominatim_single_and_ambiguous_and_not_found() -> None:
    def one(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=[
                {
                    "display_name": "Jl. Sudirman, Jakarta Pusat",
                    "lat": "-6.2088",
                    "lon": "106.8456",
                    "osm_type": "way",
                    "osm_id": 123,
                    "type": "road",
                }
            ],
        )

    adapter = NominatimGeocodingAdapter(client=_client(one))
    result = adapter.geocode("Jl. Sudirman Jakarta")
    assert result.status == "valid"
    assert result.provider == "nominatim"
    assert result.latitude == pytest.approx(-6.2088)
    assert result.longitude == pytest.approx(106.8456)

    def two(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=[
                {"display_name": "A", "lat": "-6.2", "lon": "106.8"},
                {"display_name": "B", "lat": "-6.3", "lon": "106.9"},
            ],
        )

    ambiguous = NominatimGeocodingAdapter(client=_client(two)).geocode("Jl. X")
    assert ambiguous.status == "ambiguous"
    assert len(ambiguous.candidates) == 2
    assert ambiguous.latitude is None  # never silently pick the first

    empty = NominatimGeocodingAdapter(
        client=_client(lambda _r: httpx.Response(200, json=[]))
    ).geocode("alamat ngawur")
    assert empty.status == "not_found"

    def clustered(_req: httpx.Request) -> httpx.Response:
        # Same place, two OSM objects ~110 m apart: not truly ambiguous.
        return httpx.Response(
            200,
            json=[
                {"display_name": "Monas (building)", "lat": "-6.1754", "lon": "106.8272"},
                {"display_name": "Monas (area)", "lat": "-6.1762", "lon": "106.8265"},
            ],
        )

    clustered_result = NominatimGeocodingAdapter(
        client=_client(clustered)
    ).geocode("Monas Jakarta")
    assert clustered_result.status == "valid"
    assert clustered_result.latitude == pytest.approx(-6.1754)


def test_ors_geocoding_requires_key_and_parses_geojson() -> None:
    with pytest.raises(GeocodingConfigurationError):
        OrsGeocodingAdapter(api_key="").geocode("Jl. Sudirman")

    def ok(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "features": [
                    {
                        "geometry": {"coordinates": [106.8456, -6.2088]},
                        "properties": {"label": "Jl. Sudirman, Jakarta", "id": "x", "layer": "street"},
                    }
                ]
            },
        )

    result = OrsGeocodingAdapter(api_key="key", client=_client(ok)).geocode("Sudirman")
    assert result.status == "valid"
    assert result.latitude == pytest.approx(-6.2088)
    assert result.longitude == pytest.approx(106.8456)


def test_osrm_matrix_parses_durations_and_is_not_traffic_aware() -> None:
    def ok(request: httpx.Request) -> httpx.Response:
        # OSRM uses lng,lat order in the path.
        assert "106.8,-6.2" in str(request.url)
        return httpx.Response(
            200,
            json={"code": "Ok", "durations": [[0.0, 420.4], [450.0, 0.0]]},
        )

    adapter = OsrmMatrixAdapter(client=_client(ok))
    result = adapter.compute_duration_matrix(
        [Waypoint(-6.2, 106.8), Waypoint(-6.21, 106.82)], datetime.now(UTC)
    )
    assert result.durations_seconds == [[0, 420], [450, 0]]
    assert result.provider == "osrm"
    assert result.traffic_aware is False

    def unreachable(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json={"code": "Ok", "durations": [[0.0, None], [450.0, 0.0]]}
        )

    with pytest.raises(Exception):
        OsrmMatrixAdapter(client=_client(unreachable)).compute_duration_matrix(
            [Waypoint(-6.2, 106.8), Waypoint(-6.21, 106.82)], datetime.now(UTC)
        )


def test_ors_matrix_parses_durations() -> None:
    def ok(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"durations": [[0.0, 300.0], [310.0, 0.0]]})

    result = OrsMatrixAdapter(api_key="key", client=_client(ok)).compute_duration_matrix(
        [Waypoint(-6.2, 106.8), Waypoint(-6.21, 106.82)], datetime.now(UTC)
    )
    assert result.durations_seconds == [[0, 300], [310, 0]]
    assert result.traffic_aware is False


def test_rapidocr_lines_sorted_and_parsed() -> None:
    raw_result = [
        ([[0, 40], [100, 40], [100, 60], [0, 60]], "Alamat: Jl. Sudirman No 10", 0.9),
        ([[0, 0], [100, 0], [100, 20], [0, 20]], "Penerima: Budi Santoso", 0.9),
        ([[0, 20], [100, 20], [100, 40], [0, 40]], "No. Resi: JNE-12345678", 0.9),
    ]
    lines = lines_from_rapidocr_result(raw_result)
    assert lines[0].startswith("Penerima")

    class FakeEngine:
        def __call__(self, _array):
            return (raw_result, [0.1])

    # Build a real tiny PNG so the adapter's image decode path runs.
    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (8, 8), color="white").save(buffer, format="PNG")

    adapter = RapidOcrAdapter(engine_factory=lambda: FakeEngine())
    extracted = adapter.extract_receipt(buffer.getvalue(), "image/png")
    assert extracted.provider == "rapidocr"
    assert extracted.recipient_name == "Budi Santoso"
    assert extracted.tracking_number == "JNE-12345678"
    assert extracted.address_text is not None and "Sudirman" in extracted.address_text
