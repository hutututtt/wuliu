from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.admin_sessions import _session_read
from app.models import BusinessSession


def _customer_sessions(db: Session, customer_id: int) -> list[object]:
    return [
        _session_read(db, item)
        for item in db.scalars(
            select(BusinessSession)
            .where(BusinessSession.customer_id == customer_id)
            .order_by(BusinessSession.updated_at.desc())
            .limit(5)
        ).all()
    ]
