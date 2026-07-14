from typing import Any

from app.models import FollowUp


def _follow_up_due_order() -> tuple[Any, Any, Any]:
    return (
        FollowUp.due_at.is_(None),
        FollowUp.due_at.asc(),
        FollowUp.id.desc(),
    )
