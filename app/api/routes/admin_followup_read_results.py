from sqlalchemy.orm import Session

from app.api.routes.admin_followup_queries import follow_up_read_rows
from app.api.routes.admin_followup_read_items import (
    _customer_follow_up_items,
    _follow_up_export_items,
    _follow_up_list_items,
)
from app.schemas.follow_up import FollowUpRead


def _follow_up_list_rows(
    db: Session,
    *,
    status_filter: str | None,
    customer_id: int | None,
    follow_type: str | None,
    due: str | None,
    q: str | None,
    limit: int,
) -> list[FollowUpRead]:
    return follow_up_read_rows(
        db,
        _follow_up_list_items(
            db,
            status_filter=status_filter,
            customer_id=customer_id,
            follow_type=follow_type,
            due=due,
            q=q,
            limit=limit,
        ),
    )


def _customer_follow_up_rows(
    db: Session,
    *,
    customer_id: int,
    status_filter: str | None,
) -> list[FollowUpRead]:
    return follow_up_read_rows(
        db,
        _customer_follow_up_items(
            db,
            customer_id=customer_id,
            status_filter=status_filter,
        ),
    )


def _follow_up_export_read_rows(
    db: Session,
    *,
    status_filter: str | None,
    customer_id: int | None,
    follow_type: str | None,
    due: str | None,
    q: str | None,
) -> list[FollowUpRead]:
    return follow_up_read_rows(
        db,
        _follow_up_export_items(
            db,
            status_filter=status_filter,
            customer_id=customer_id,
            follow_type=follow_type,
            due=due,
            q=q,
        ),
    )
