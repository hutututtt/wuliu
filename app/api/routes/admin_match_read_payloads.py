from typing import Any, Callable

from sqlalchemy.orm import Session

from app.api.routes.admin_match_notice_detail_presenters import (
    _match_details_with_effective_notice_statuses,
)
from app.api.routes.admin_match_read_context import (
    _MatchReadContext,
    _match_read_customer_fields,
)
from app.models import MatchRecord
from app.schemas.match import MatchRecordRead


def _match_read_payload(
    db: Session,
    match: MatchRecord,
    context: _MatchReadContext,
    *,
    cargo_notice_ready: bool,
    cargo_block_reason: str | None,
    driver_notice_ready: bool,
    driver_block_reason: str | None,
    admin_attr: Callable[[str, Any], Any],
) -> MatchRecordRead:
    data = MatchRecordRead.model_validate(match).model_dump()
    data["details"] = _match_details_with_effective_notice_statuses(
        match,
        context.cargo,
        context.vehicle,
        context.driver,
        context.cargo_customer,
        context.driver_customer,
        {
            "cargo": cargo_notice_ready,
            "driver": driver_notice_ready,
        },
    )
    data.update(
        {
            **_match_read_customer_fields(context),
            "cargo_notice_ready": cargo_notice_ready,
            "cargo_notice_block_reason": cargo_block_reason,
            "driver_notice_ready": driver_notice_ready,
            "driver_notice_block_reason": driver_block_reason,
            "notice_status": admin_attr("_match_notice_state", lambda _match, _db: None)(
                match, db
            ),
            "match_summary": admin_attr("_match_summary", lambda _match: {})(match),
        }
    )
    return MatchRecordRead(**data)
