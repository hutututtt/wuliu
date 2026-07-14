from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_followup_ordering import _follow_up_due_order
from app.models import FollowUp


def _dashboard_follow_ups(db: Session, follow_up_read) -> list[dict[str, Any]]:
    return [
        follow_up_read(db, item).model_dump()
        for item in db.scalars(
            select(FollowUp)
            .where(FollowUp.status == "open")
            .order_by(*_follow_up_due_order())
            .limit(8)
        ).all()
    ]
