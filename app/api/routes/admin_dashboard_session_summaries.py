from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import BusinessSession
from app.services.session_completion import session_completion


def _session_missing_field_summary(db: Session) -> list[dict[str, object]]:
    counts: dict[str, int] = {}
    sessions = db.scalars(
        select(BusinessSession).where(BusinessSession.status == "collecting")
    ).all()
    for session in sessions:
        completion = session_completion(session.session_type, session.state or {})
        for field in completion.get("missing_fields") or []:
            key = str(field or "").strip()
            if not key:
                continue
            counts[key] = counts.get(key, 0) + 1
    return [
        {"field": field, "count": count}
        for field, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    ]
