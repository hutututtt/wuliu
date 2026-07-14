from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_followup_ordering import _follow_up_due_order
from app.api.routes.admin_followup_queries import follow_up_stmt
from app.models import FollowUp


def _follow_up_list_items(
    db: Session,
    *,
    status_filter: str | None,
    customer_id: int | None,
    follow_type: str | None,
    due: str | None,
    q: str | None,
    limit: int,
) -> list[FollowUp]:
    stmt = follow_up_stmt(
        status_filter=status_filter,
        customer_id=customer_id,
        follow_type=follow_type,
        due_filter=due,
        q=q,
    )
    return list(db.scalars(stmt.order_by(*_follow_up_due_order()).limit(limit)).all())


def _customer_follow_up_items(
    db: Session,
    *,
    customer_id: int,
    status_filter: str | None,
) -> list[FollowUp]:
    stmt = select(FollowUp).where(FollowUp.customer_id == customer_id)
    if status_filter:
        stmt = stmt.where(FollowUp.status == status_filter)
    return list(db.scalars(stmt.order_by(*_follow_up_due_order())).all())


def _follow_up_export_items(
    db: Session,
    *,
    status_filter: str | None,
    customer_id: int | None,
    follow_type: str | None,
    due: str | None,
    q: str | None,
) -> list[FollowUp]:
    stmt = follow_up_stmt(
        status_filter=status_filter,
        customer_id=customer_id,
        follow_type=follow_type,
        due_filter=due,
        q=q,
    )
    return list(db.scalars(stmt.order_by(FollowUp.id.asc())).all())
