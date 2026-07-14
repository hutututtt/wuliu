from pydantic import BaseModel, Field

from app.api.routes.admin_match_notice_base_models import MatchNoticeSendItem


class MatchNoticeBatchSendRequest(BaseModel):
    items: list[MatchNoticeSendItem] = Field(min_length=1, max_length=50)


class MatchNoticeManualMarkRequest(BaseModel):
    note: str | None = Field(default=None, max_length=500)


class MatchNoticeBatchManualMarkRequest(BaseModel):
    items: list[MatchNoticeSendItem] = Field(min_length=1, max_length=50)
    note: str | None = Field(default=None, max_length=500)


class MatchNoticeDraftRequest(BaseModel):
    items: list[MatchNoticeSendItem] = Field(min_length=1, max_length=50)


class MatchNoticeAutoDraftRequest(BaseModel):
    target: str | None = Field(default=None, pattern="^(cargo|driver)$")
    limit: int = Field(default=200, ge=1, le=1000)
