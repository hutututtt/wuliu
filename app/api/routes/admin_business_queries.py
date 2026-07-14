from sqlalchemy import select

from app.api.routes.admin_business_query_filters import (
    _business_search_terms,
    _cargo_search_condition,
    _cargo_status_condition,
    _driver_search_condition,
    _driver_status_condition,
)
from app.models import Cargo, Customer, Driver, Vehicle


def _cargo_stmt(*, q: str | None = None, status_filter: str | None = None):
    stmt = select(Cargo)
    status_condition = _cargo_status_condition(status_filter)
    if status_condition is not None:
        stmt = stmt.where(status_condition)
    terms = _business_search_terms(q)
    if terms:
        stmt = stmt.outerjoin(Customer, Cargo.customer_id == Customer.id)
    for term in terms:
        stmt = stmt.where(_cargo_search_condition(term))
    return stmt


def _driver_stmt(*, q: str | None = None, status_filter: str | None = None):
    stmt = select(Driver).outerjoin(Vehicle, Vehicle.driver_id == Driver.id).distinct()
    status_condition = _driver_status_condition(status_filter)
    if status_condition is not None:
        stmt = stmt.where(status_condition)
    terms = _business_search_terms(q)
    if terms:
        stmt = stmt.outerjoin(Customer, Driver.customer_id == Customer.id)
    for term in terms:
        stmt = stmt.where(_driver_search_condition(term))
    return stmt
