from typing import Any

from sqlalchemy.orm import Session

from app.api.routes.admin_match_export_utils import _admin_attr
from app.models import MatchRecord


def _match_export_state_fields(
    match: MatchRecord,
    item: Any,
    db: Session,
) -> tuple[object, object, object]:
    match_risk_state = _admin_attr("_match_risk_state", lambda _item: None)
    match_notice_state = _admin_attr("_match_notice_state", lambda _item, _db=None: None)
    match_notice_block_summary = _admin_attr("_match_notice_block_summary", lambda _item: "")
    return (
        match_risk_state(match),
        match_notice_state(match, db),
        match_notice_block_summary(item),
    )
