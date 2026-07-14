from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_followup_ordering import _follow_up_due_order
from app.models import Cargo, Driver, FollowUp, Message


def _customer_recent_messages(db: Session, customer_id: int) -> list[Message]:
    return list(
        db.scalars(
            select(Message)
            .where(Message.customer_id == customer_id)
            .order_by(Message.created_at.desc())
            .limit(6)
        ).all()
    )


def _customer_cargo_items(db: Session, customer_id: int) -> list[Cargo]:
    return list(
        db.scalars(
            select(Cargo).where(Cargo.customer_id == customer_id).order_by(Cargo.id.desc()).limit(5)
        ).all()
    )


def _customer_drivers(db: Session, customer_id: int) -> list[Driver]:
    return list(
        db.scalars(
            select(Driver)
            .where(Driver.customer_id == customer_id)
            .order_by(Driver.id.desc())
            .limit(5)
        ).all()
    )


def _customer_open_follow_ups(db: Session, customer_id: int) -> list[FollowUp]:
    return list(
        db.scalars(
            select(FollowUp)
            .where(FollowUp.customer_id == customer_id, FollowUp.status == "open")
            .order_by(*_follow_up_due_order())
            .limit(5)
        ).all()
    )
