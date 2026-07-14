from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_dashboard_route_counter import _add_dashboard_route_count
from app.api.routes.admin_dashboard_route_count_items import _dashboard_route_count_item
from app.models import Cargo, Customer, Vehicle


def _hot_route_counts(db: Session, *, limit: int = 6) -> list[dict[str, int | str]]:
    route_counter: Counter[str] = Counter()
    for from_city, to_city in db.execute(select(Cargo.from_city, Cargo.to_city)).all():
        _add_dashboard_route_count(route_counter, from_city, to_city)
    for current_city, target_city in db.execute(
        select(Vehicle.current_city, Vehicle.target_city)
    ).all():
        _add_dashboard_route_count(route_counter, current_city, target_city)
    for common_routes in db.scalars(select(Customer.common_routes)).all():
        for item in common_routes or []:
            if not isinstance(item, dict):
                continue
            _add_dashboard_route_count(
                route_counter,
                item.get("from_city"),
                item.get("to_city"),
            )
    return [
        _dashboard_route_count_item(route, count)
        for route, count in route_counter.most_common(limit)
    ]
