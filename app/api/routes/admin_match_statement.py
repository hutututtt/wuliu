import sys
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import aliased

from app.api.routes.admin_constants import ACTIVE_CARGO_STATUSES, ACTIVE_MATCH_STATUSES
from app.api.routes.admin_utils import search_terms as _search_terms
from app.models import Cargo, Customer, Driver, MatchRecord, Vehicle


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _match_stmt(
    *,
    status_filter: str | None = None,
    q: str | None = None,
    min_score: float | None = None,
):
    stmt = select(MatchRecord)
    joined_business_tables = False
    if status_filter == "active" or status_filter is None:
        stmt = (
            stmt.join(Cargo, MatchRecord.cargo_id == Cargo.id)
            .join(Vehicle, MatchRecord.vehicle_id == Vehicle.id)
            .join(Driver, Vehicle.driver_id == Driver.id)
            .where(
                Cargo.status.in_(ACTIVE_CARGO_STATUSES),
                or_(
                    MatchRecord.status == "confirmed",
                    Vehicle.status == "available",
                ),
            )
        )
        joined_business_tables = True
    if status_filter == "active" or status_filter is None:
        stmt = stmt.where(MatchRecord.status.in_(ACTIVE_MATCH_STATUSES))
    elif status_filter and status_filter != "all":
        stmt = stmt.where(MatchRecord.status == status_filter)
    if min_score is not None:
        stmt = stmt.where(MatchRecord.score >= min_score)
    terms = _admin_attr("_search_terms", _search_terms)(q)
    if terms:
        cargo_customer = aliased(Customer)
        driver_customer = aliased(Customer)
        if not joined_business_tables:
            stmt = (
                stmt.join(Cargo, MatchRecord.cargo_id == Cargo.id)
                .join(Vehicle, MatchRecord.vehicle_id == Vehicle.id)
                .join(Driver, Vehicle.driver_id == Driver.id)
            )
        stmt = stmt.outerjoin(cargo_customer, Cargo.customer_id == cargo_customer.id).outerjoin(
            driver_customer, Driver.customer_id == driver_customer.id
        )
    for term in terms:
        keyword = f"%{term}%"
        stmt = stmt.where(
            or_(
                Cargo.from_city.like(keyword),
                Cargo.from_address.like(keyword),
                Cargo.to_city.like(keyword),
                Cargo.to_address.like(keyword),
                Cargo.goods_name.like(keyword),
                Cargo.truck_type_required.like(keyword),
                Driver.driver_name.like(keyword),
                Driver.phone.like(keyword),
                Vehicle.plate_number.like(keyword),
                Vehicle.truck_type.like(keyword),
                Vehicle.current_city.like(keyword),
                Vehicle.current_address.like(keyword),
                Vehicle.target_city.like(keyword),
                Vehicle.target_address.like(keyword),
                cargo_customer.name.like(keyword),
                cargo_customer.phone.like(keyword),
                driver_customer.name.like(keyword),
                driver_customer.phone.like(keyword),
                MatchRecord.reason.like(keyword),
            )
        )
    return stmt
