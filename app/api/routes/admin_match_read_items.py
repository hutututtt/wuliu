from sqlalchemy.orm import Session

from app.api.routes.admin_match_read_ordered_items import _ordered_match_read_items
from app.api.routes.admin_match_read_python_filtered_items import (
    _python_filtered_match_items,
)
from app.api.routes.admin_match_read_recommended_items import (
    _recommended_match_read_items,
)
from app.api.routes.admin_match_read_runtime import _MatchListRuntime
from app.models import MatchRecord


def _match_read_items(
    db: Session,
    matches: list[MatchRecord],
    runtime: _MatchListRuntime,
) -> list:
    read_items = [
        runtime.match_read(db, item, sync_notice_follow_ups=True)
        for item in matches
    ]
    runtime.sync_notice_block_follow_ups(db, [])
    return read_items
