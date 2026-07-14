from sqlalchemy import select

from app.api.routes.admin_followup_statement_conditions import (
    _follow_up_customer_condition,
    _follow_up_due_conditions,
    _follow_up_search_condition,
    _follow_up_search_terms,
    _follow_up_status_condition,
    _follow_up_type_condition,
)
from app.models import Customer, FollowUp


def follow_up_stmt(
    *,
    status_filter: str | None = None,
    customer_id: int | None = None,
    follow_type: str | None = None,
    due_filter: str | None = None,
    q: str | None = None,
):
    stmt = select(FollowUp)
    for condition in (
        _follow_up_status_condition(status_filter),
        _follow_up_customer_condition(customer_id),
        _follow_up_type_condition(follow_type),
        *_follow_up_due_conditions(due_filter),
    ):
        if condition is not None:
            stmt = stmt.where(condition)
    terms = _follow_up_search_terms(q)
    if terms:
        stmt = stmt.join(Customer, FollowUp.customer_id == Customer.id)
    for term in terms:
        stmt = stmt.where(_follow_up_search_condition(term))
    return stmt
