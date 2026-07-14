from app.models import FollowUp


def _follow_up_log_summary(prefix: str, follow_up: FollowUp) -> str:
    return f"{prefix}跟进：{follow_up.title}"
