from app.api.routes.admin_models import CustomerSummaryRead
from app.schemas.business_session import BusinessSessionRead
from app.schemas.cargo import CargoRead
from app.schemas.driver import DriverRead
from app.schemas.follow_up import FollowUpRead
from app.schemas.match import MatchRecordRead
from app.schemas.message import MessageRead


def _customer_summary_read(
    *,
    customer_id: int,
    stats: dict[str, object],
    recent_messages: list[MessageRead],
    cargo: list[CargoRead],
    drivers: list[DriverRead],
    sessions: list[BusinessSessionRead],
    matches: list[MatchRecordRead],
    open_follow_ups: list[FollowUpRead],
) -> CustomerSummaryRead:
    return CustomerSummaryRead(
        customer_id=customer_id,
        stats=stats,
        recent_messages=recent_messages,
        cargo=cargo,
        drivers=drivers,
        sessions=sessions,
        matches=matches,
        open_follow_ups=open_follow_ups,
    )
