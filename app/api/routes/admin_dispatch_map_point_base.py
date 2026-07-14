from datetime import datetime

from app.api.routes.admin_models import DispatchMapPoint
from app.models import Customer, GeoPoint


def _location_text(city: str | None, address: str | None) -> str | None:
    address_text = str(address or "").strip()
    city_text = str(city or "").strip()
    return address_text or city_text or None


def _dispatch_map_point_from_geo(
    *,
    point_id: str,
    role: str,
    entity_type: str,
    entity_id: int,
    customer: Customer | None,
    title: str,
    subtitle: str | None,
    location: str | None,
    geo_point: GeoPoint | None,
    status_value: str | None,
    updated_at: datetime | None,
    meta: dict[str, object] | None = None,
) -> DispatchMapPoint | None:
    if geo_point is None or not location:
        return None
    return DispatchMapPoint(
        id=point_id,
        role=role,
        entity_type=entity_type,
        entity_id=entity_id,
        customer_id=customer.id if customer else None,
        customer_name=customer.name if customer else None,
        customer_phone=customer.phone if customer else None,
        title=title,
        subtitle=subtitle,
        location=location,
        longitude=round(float(geo_point.longitude), 6),
        latitude=round(float(geo_point.latitude), 6),
        source=geo_point.source,
        status=status_value,
        updated_at=updated_at,
        meta=meta or {},
    )
