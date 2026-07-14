from sqlalchemy.orm import Session

from app.models import BusinessSession, FollowUp


def sync_follow_up_business_session(
    follow_up: FollowUp,
    next_status: str | None,
    db: Session,
) -> None:
    if follow_up.follow_type != "session_ready":
        return
    if not follow_up.content or not follow_up.content.startswith("business_session:"):
        return
    raw_session_id = follow_up.content.removeprefix("business_session:")
    if not raw_session_id.isdigit():
        return
    session = db.get(BusinessSession, int(raw_session_id))
    if session is None:
        return
    if next_status == "done":
        session.status = "closed"
    elif next_status == "open" and session.status == "closed":
        session.status = "ready"
