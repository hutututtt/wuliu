from sqlalchemy import or_

from app.api.routes.admin_constants import ACTIVE_CARGO_STATUSES
from app.api.routes.admin_utils import search_terms as _search_terms
from app.models import Cargo, Customer, Driver, Vehicle


def _business_search_terms(q: str | None) -> list[str]:
    return _search_terms(q)


def _cargo_status_condition(status_filter: str | None):
    if status_filter == "active" or status_filter is None:
        return Cargo.status.in_(ACTIVE_CARGO_STATUSES)
    if status_filter and status_filter != "all":
        return Cargo.status == status_filter
    return None


def _driver_status_condition(status_filter: str | None):
    if status_filter == "all":
        return None
    if status_filter:
        return Vehicle.status == status_filter
    return Vehicle.status.in_(["available", "on_trip"])


def _cargo_search_condition(term: str):
    keyword = f"%{term}%"
    return or_(
        Cargo.from_city.like(keyword),
        Cargo.from_address.like(keyword),
        Cargo.to_city.like(keyword),
        Cargo.to_address.like(keyword),
        Cargo.goods_name.like(keyword),
        Cargo.truck_type_required.like(keyword),
        Cargo.truck_length_required.like(keyword),
        Cargo.remark.like(keyword),
        Customer.name.like(keyword),
        Customer.phone.like(keyword),
    )


def _driver_search_condition(term: str):
    keyword = f"%{term}%"
    return or_(
        Driver.driver_name.like(keyword),
        Driver.phone.like(keyword),
        Vehicle.plate_number.like(keyword),
        Vehicle.truck_type.like(keyword),
        Vehicle.truck_length.like(keyword),
        Vehicle.current_city.like(keyword),
        Vehicle.current_address.like(keyword),
        Vehicle.target_city.like(keyword),
        Vehicle.target_address.like(keyword),
        Driver.remark.like(keyword),
        Customer.name.like(keyword),
        Customer.phone.like(keyword),
    )
