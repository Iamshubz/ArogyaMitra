from __future__ import annotations

from math import atan2, cos, radians, sin, sqrt
from typing import Optional

import httpx
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.dependencies import get_db
from app.db.models import HealthcareFacility

router = APIRouter(prefix="/facilities", tags=["healthcare facilities"])


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    return round(2 * r * atan2(sqrt(a), sqrt(1 - a)), 2)


@router.get("/search")
def search_facilities(
    query: Optional[str] = Query(default=None, max_length=120),
    facility_type: Optional[str] = Query(default=None, max_length=60),
    lat: Optional[float] = Query(default=None),
    lon: Optional[float] = Query(default=None),
    radius_km: int = Query(default=25, ge=1, le=100),
    use_osm: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> dict:
    # 1. Always search curated local database directory first
    stmt = select(HealthcareFacility).where(HealthcareFacility.is_verified.is_(True))
    if facility_type and facility_type != "all":
        stmt = stmt.where(HealthcareFacility.facility_type.ilike(f"%{facility_type.strip()}%"))
    if query:
        term = f"%{query.strip()}%"
        stmt = stmt.where(
            HealthcareFacility.name.ilike(term)
            | HealthcareFacility.address.ilike(term)
            | HealthcareFacility.region.ilike(term)
            | HealthcareFacility.services.ilike(term)
        )
    local_rows = db.scalars(stmt.order_by(HealthcareFacility.name)).all()
    results: list[dict] = []
    for row in local_rows:
        dist = (
            _haversine_km(lat, lon, row.latitude, row.longitude)
            if lat is not None and lon is not None and row.latitude is not None and row.longitude is not None
            else None
        )
        if dist is not None and dist > radius_km:
            continue
        results.append({
            "id": f"local-{row.id}",
            "source": "directory",
            "name": row.name,
            "facility_type": row.facility_type,
            "phone_number": row.phone_number,
            "address": row.address,
            "region": row.region,
            "latitude": row.latitude,
            "longitude": row.longitude,
            "services": row.services,
            "emergency_available": row.emergency_available,
            "distance_km": dist,
            "verified": True,
        })

    # 2. Optional OpenStreetMap (Photon + Overpass) lookup when requested
    osm_status = "not_requested"
    if use_osm and (query or (lat is not None and lon is not None)):
        search_lat, search_lon = lat, lon
        try:
            if search_lat is None or search_lon is None:
                geo = httpx.get(
                    "https://photon.komoot.io/api/",
                    params={"q": query, "limit": 1},
                    timeout=8,
                )
                geo.raise_for_status()
                feats = geo.json().get("features", [])
                if feats:
                    search_lon, search_lat = feats[0]["geometry"]["coordinates"]
            if search_lat is not None and search_lon is not None:
                radius_m = radius_km * 1000
                overpass_q = (
                    f'[out:json][timeout:10];('
                    f'node["amenity"~"hospital|clinic|doctors|pharmacy"](around:{radius_m},{search_lat},{search_lon});'
                    f');out 25;'
                )
                ov = httpx.post(
                    "https://overpass-api.de/api/interpreter",
                    data={"data": overpass_q},
                    timeout=10,
                )
                ov.raise_for_status()
                for el in ov.json().get("elements", [])[:25]:
                    tags = el.get("tags", {})
                    name = tags.get("name")
                    if not name:
                        continue
                    elat, elon = el.get("lat"), el.get("lon")
                    results.append({
                        "id": f"osm-{el.get('id')}",
                        "source": "openstreetmap",
                        "name": name,
                        "facility_type": tags.get("amenity", "facility"),
                        "phone_number": tags.get("phone") or tags.get("contact:phone"),
                        "address": tags.get("addr:full") or tags.get("addr:street") or "Listed on OpenStreetMap",
                        "region": tags.get("addr:city") or tags.get("addr:district") or query,
                        "latitude": elat,
                        "longitude": elon,
                        "services": tags.get("healthcare:speciality"),
                        "emergency_available": True if tags.get("emergency") == "yes" else None,
                        "distance_km": _haversine_km(search_lat, search_lon, elat, elon) if elat and elon else None,
                        "verified": False,
                    })
                osm_status = "ok"
            else:
                osm_status = "location_not_found"
        except Exception:
            osm_status = "unavailable_fallback_used"

    return {
        "items": results,
        "osm_status": osm_status,
        "disclaimer": (
            "Public OpenStreetMap listings may be incomplete or outdated. "
            "Always confirm emergency availability and operating hours directly before travelling."
        ),
    }
