import math
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import is_postgres
from models import Pharmacy, PharmacyStatus

EARTH_RADIUS_M = 6_371_000.0


@dataclass(frozen=True)
class NearbyPharmacy:
    pharmacy: Pharmacy
    distance_m: float


def haversine_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)
    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * (math.sin(d_lambda / 2.0) ** 2)
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return EARTH_RADIUS_M * c


def round_area_cell(lat: float, lng: float) -> str:
    """Round coordinates to ~1 km grid (0.01 deg ≈ 1.1 km) for anonymous demand insights."""
    return f"{lat:.2f}_{lng:.2f}"


class DistanceBackend:
    """Abstraction supporting PostGIS spatial queries and plain-SQL Haversine fallback."""

    def __init__(self, mode: str | None = None):
        self.mode = (mode or get_settings().distance_backend).lower()

    def find_nearby(
        self,
        db: Session,
        *,
        lat: float,
        lng: float,
        radius_m: int,
    ) -> list[NearbyPharmacy]:
        if self.mode == "postgis" and is_postgres(db):
            return self._find_postgis(db, lat=lat, lng=lng, radius_m=radius_m)
        return self._find_haversine(db, lat=lat, lng=lng, radius_m=radius_m)

    def _find_postgis(
        self,
        db: Session,
        *,
        lat: float,
        lng: float,
        radius_m: int,
    ) -> list[NearbyPharmacy]:
        point_geog = func.ST_SetSRID(func.ST_MakePoint(lng, lat), 4326)
        distance_expr = func.ST_Distance(
            Pharmacy.location,
            func.Geography(point_geog),
        ).label("distance_m")
        stmt = (
            select(Pharmacy, distance_expr)
            .where(
                Pharmacy.status == PharmacyStatus.approved,
                Pharmacy.location.is_not(None),
                func.ST_DWithin(
                    Pharmacy.location,
                    func.Geography(point_geog),
                    radius_m,
                ),
            )
            .order_by(distance_expr.asc())
        )
        rows = db.execute(stmt).all()
        return [
            NearbyPharmacy(pharmacy=pharm, distance_m=round(float(dist), 1))
            for pharm, dist in rows
        ]

    def _find_haversine(
        self,
        db: Session,
        *,
        lat: float,
        lng: float,
        radius_m: int,
    ) -> list[NearbyPharmacy]:
        # Bounding box prefilter in plain SQL (~111,320 m per degree latitude)
        lat_delta = (radius_m / 111_000.0) * 1.1
        cos_lat = max(0.1, abs(math.cos(math.radians(lat))))
        lng_delta = (radius_m / (111_000.0 * cos_lat)) * 1.1

        stmt = select(Pharmacy).where(
            Pharmacy.status == PharmacyStatus.approved,
            Pharmacy.lat >= lat - lat_delta,
            Pharmacy.lat <= lat + lat_delta,
            Pharmacy.lng >= lng - lng_delta,
            Pharmacy.lng <= lng + lng_delta,
        )
        candidates = db.execute(stmt).scalars().all()
        results: list[NearbyPharmacy] = []
        for pharm in candidates:
            dist = haversine_meters(lat, lng, pharm.lat, pharm.lng)
            if dist <= radius_m:
                results.append(NearbyPharmacy(pharmacy=pharm, distance_m=round(dist, 1)))
        results.sort(key=lambda item: item.distance_m)
        return results
