from sqlalchemy.orm import Session

from app.models import Customer, FollowUp
from app.schemas.follow_up import FollowUpRead


def follow_up_read(db: Session, follow_up: FollowUp) -> FollowUpRead:
    customer = db.get(Customer, follow_up.customer_id)
    return FollowUpRead.model_validate(
        {
            "id": follow_up.id,
            "customer_id": follow_up.customer_id,
            "status": follow_up.status,
            "follow_type": follow_up.follow_type,
            "title": follow_up.title,
            "content": follow_up.content,
            "due_at": follow_up.due_at,
            "completed_at": follow_up.completed_at,
            "created_at": follow_up.created_at,
            "updated_at": follow_up.updated_at,
            "customer_name": customer.name if customer else None,
            "customer_phone": customer.phone if customer else None,
        }
    )


def follow_up_read_rows(db: Session, follow_ups: list[FollowUp]) -> list[FollowUpRead]:
    return [follow_up_read(db, item) for item in follow_ups]
