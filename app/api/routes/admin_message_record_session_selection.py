from app.models import BusinessSession


def _latest_message_bound_session(
    sessions: list[BusinessSession],
) -> BusinessSession | None:
    if not sessions:
        return None
    return sorted(
        sessions,
        key=lambda session: (session.updated_at, session.id),
        reverse=True,
    )[0]
