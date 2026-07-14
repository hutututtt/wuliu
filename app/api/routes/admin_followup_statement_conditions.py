from datetime import UTC, datetime

from sqlalchemy import or_

from app.api.routes.admin_utils import search_terms
from app.models import Customer, FollowUp


def _follow_up_status_condition(status_filter: str | None):
    if not status_filter:
        return None
    return FollowUp.status == status_filter


def _follow_up_customer_condition(customer_id: int | None):
    if not customer_id:
        return None
    return FollowUp.customer_id == customer_id


def _follow_up_type_condition(follow_type: str | None):
    if not follow_type:
        return None
    return FollowUp.follow_type == follow_type


def _follow_up_due_conditions(due_filter: str | None) -> tuple:
    if due_filter == "overdue":
        return (
            FollowUp.status == "open",
            FollowUp.due_at.is_not(None),
            FollowUp.due_at < datetime.now(UTC).replace(tzinfo=None),
        )
    if due_filter == "scheduled":
        return (FollowUp.due_at.is_not(None),)
    if due_filter == "unscheduled":
        return (FollowUp.due_at.is_(None),)
    return ()


def _follow_up_search_terms(q: str | None) -> list[str]:
    return search_terms(q)


def _follow_up_search_condition(term: str):
    keyword = f"%{term}%"
    return or_(
        FollowUp.title.like(keyword),
        FollowUp.content.like(keyword),
        FollowUp.follow_type.like(keyword),
        FollowUp.status.like(keyword),
        Customer.name.like(keyword),
        Customer.phone.like(keyword),
    )
