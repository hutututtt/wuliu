from app.models import MatchRecord


def _dashboard_notice_queue_matches(matches: list[MatchRecord]) -> list[MatchRecord]:
    return [match for match in matches if match.status == "recommended"]
