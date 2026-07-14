from pydantic import BaseModel

from app.schemas.business_session import BusinessSessionRead
from app.schemas.cargo import CargoRead
from app.schemas.driver import DriverRead
from app.schemas.follow_up import FollowUpRead
from app.schemas.match import MatchRecordRead
from app.schemas.message import MessageRead


class CustomerSummaryRead(BaseModel):
    customer_id: int
    stats: dict[str, object]
    recent_messages: list[MessageRead]
    cargo: list[CargoRead]
    drivers: list[DriverRead]
    sessions: list[BusinessSessionRead]
    matches: list[MatchRecordRead]
    open_follow_ups: list[FollowUpRead]
