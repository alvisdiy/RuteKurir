import struct
from typing import Any

from geoalchemy2.elements import WKBElement, WKTElement


def make_point(latitude: float, longitude: float) -> WKTElement:
    """Create a PostGIS SRID 4326 POINT element (longitude first per WKT/PostGIS)."""
    return WKTElement(f"POINT({longitude} {latitude})", srid=4326)


def extract_lat_lng(location: Any | None) -> tuple[float | None, float | None]:
    """Extract (latitude, longitude) from a GeoAlchemy2 Point element or WKT string."""
    if location is None:
        return None, None

    if isinstance(location, WKTElement):
        text = location.data.strip()
        if text.upper().startswith("POINT(") and text.endswith(")"):
            coords = text[6:-1].split()
            if len(coords) >= 2:
                return float(coords[1]), float(coords[0])

    if isinstance(location, WKBElement):
        raw = bytes(location.data)
        if len(raw) >= 21:
            byte_order = "<" if raw[0] == 1 else ">"
            geom_type = struct.unpack(f"{byte_order}I", raw[1:5])[0]
            has_srid = bool(geom_type & 0x20000000)
            offset = 9 if has_srid else 5
            if len(raw) >= offset + 16:
                lng, lat = struct.unpack(f"{byte_order}dd", raw[offset : offset + 16])
                return lat, lng

    return None, None
