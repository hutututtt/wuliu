from sqlalchemy.orm import Session

from app.api.routes.admin_dispatch_map_point_base import (
    _dispatch_map_point_from_geo,
    _location_text,
)
from app.api.routes.admin_models import DispatchMapPoint
from app.models import Cargo, Customer
from app.services.geo_service import GeoService


def _cargo_pickup_point(
    db: Session,
    geo: GeoService,
    cargo: Cargo,
    warnings: list[str],
    *,
    matched: bool = False,
) -> DispatchMapPoint | None:
    customer = db.get(Customer, cargo.customer_id) if cargo.customer_id else None
    route = (
        " → ".join([item for item in [cargo.from_city, cargo.to_city] if item])
        or f"货源 #{cargo.id}"
    )
    goods = cargo.goods_name or "货物待补"
    pickup_location = _location_text(cargo.from_city, cargo.from_address)
    point = _dispatch_map_point_from_geo(
        point_id=f"cargo:{cargo.id}:pickup",
        role="cargo_pickup",
        entity_type="cargo",
        entity_id=cargo.id,
        customer=customer,
        title=f"货源：{route}",
        subtitle=f"{goods} / {customer.name if customer and customer.name else '未知货主'}",
        location=pickup_location,
        geo_point=geo.geocode(pickup_location, allow_remote=True),
        status_value=cargo.status,
        updated_at=cargo.updated_at,
        meta={
            "cargo_id": cargo.id,
            "matched": matched,
            "goods_name": cargo.goods_name,
            "weight_ton": float(cargo.weight_ton) if cargo.weight_ton is not None else None,
            "load_time": cargo.load_time.isoformat() if cargo.load_time else None,
            "from_city": cargo.from_city,
            "to_city": cargo.to_city,
        },
    )
    if not point and pickup_location:
        warnings.append(f"货源 #{cargo.id} 装货地未解析：{pickup_location}")
    return point
