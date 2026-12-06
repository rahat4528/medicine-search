import re
import struct
from typing import Any

from geoalchemy2 import Geography, WKBElement, WKTElement
from sqlalchemy import JSON, Integer, String
from sqlalchemy.dialects.postgresql import ARRAY, JSONB

GEO_POINT_TYPE = Geography(geometry_type="POINT", srid=4326, spatial_index=False).with_variant(
    String(64), "sqlite"
)
INT_ARRAY_TYPE = ARRAY(Integer).with_variant(JSON(), "sqlite")
JSONB_TYPE = JSONB().with_variant(JSON(), "sqlite")

_WKT_POINT_RE = re.compile(
    r"(?:SRID=\d+;)?POINT\s*\(\s*([-+]?\d+(?:\.\d+)?)\s+([-+]?\d+(?:\.\d+)?)\s*\)",
    re.IGNORECASE,
)


def make_point_value(lng: float, lat: float, *, for_postgres: bool) -> Any:
    """Create a Geography Point value for PostGIS or WKT string for SQLite."""
    wkt = f"POINT({lng:.6f} {lat:.6f})"
    if for_postgres:
        return WKTElement(wkt, srid=4326)
    return f"SRID=4326;{wkt}"


def parse_point_lng_lat(value: Any) -> tuple[float, float]:
    """Extract (lng, lat) from WKT string, WKTElement, WKBElement, or raw EWKB bytes/hex."""
    if value is None:
        raise ValueError("Location value is None")

    if isinstance(value, WKTElement):
        value = str(value.data)
    elif isinstance(value, WKBElement):
        raw = bytes(value.data)
        return _parse_ewkb_point(raw)

    if isinstance(value, (bytes, bytearray, memoryview)):
        return _parse_ewkb_point(bytes(value))

    if isinstance(value, str):
        m = _WKT_POINT_RE.match(value.strip())
        if m:
            return float(m.group(1)), float(m.group(2))
        # PostGIS sometimes returns hex-encoded EWKB string
        hex_str = value.strip()
        if len(hex_str) >= 42 and all(c in "0123456789abcdefABCDEF" for c in hex_str):
            return _parse_ewkb_point(bytes.fromhex(hex_str))

    raise ValueError(f"Unsupported point representation: {type(value)!r}")


def _parse_ewkb_point(raw: bytes) -> tuple[float, float]:
    byte_order = raw[0]
    endian = "<" if byte_order == 1 else ">"
    geom_type = struct.unpack(f"{endian}I", raw[1:5])[0]
    offset = 5
    has_srid = bool(geom_type & 0x20000000)
    if has_srid:
        offset += 4
    lng, lat = struct.unpack(f"{endian}dd", raw[offset : offset + 16])
    return float(lng), float(lat)
