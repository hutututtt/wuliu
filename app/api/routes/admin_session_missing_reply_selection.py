from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import BusinessSession


def _missing_reply_session_ids(
    db: Session,
    *,
    requested_session_ids: list[int] | None,
    limit: int,
) -> list[int]:
    if requested_session_ids:
        session_ids: list[int] = []
        seen: set[int] = set()
        for session_id in requested_session_ids:
            if session_id in seen:
                continue
            seen.add(session_id)
            session_ids.append(session_id)
        return session_ids

    return [
        int(session_id)
        for session_id in db.scalars(
            select(BusinessSession.id)
            .where(BusinessSession.status == "collecting")
            .order_by(BusinessSession.updated_at.asc(), BusinessSession.id.asc())
            .limit(limit)
        ).all()
    ]
