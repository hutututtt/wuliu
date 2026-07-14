from sqlalchemy.orm import Session

from app.api.routes.admin_match_notice_queue_context import (
    _match_notice_queue_context,
    _match_notice_queue_context_available,
)
from app.api.routes.admin_match_notice_queue_target_state import (
    _match_notice_queue_target_state,
)
from app.api.routes.admin_match_notice_read_helpers import (
    _notice_status_matches_filter,
    _notice_targets,
)
from app.api.routes.admin_models import MatchNoticeQueueItem
from app.api.routes.admin_notice_helpers import notice_queue_item as _notice_queue_item
from app.models import MatchRecord


def _match_notice_queue_item_for_match(
    db: Session,
    match: MatchRecord,
    *,
    status_filter: str | None,
    target: str | None,
) -> list[MatchNoticeQueueItem]:
    context = _match_notice_queue_context(db, match)
    if context is None:
        return []
    if not _match_notice_queue_context_available(match, context):
        return []
    items: list[MatchNoticeQueueItem] = []
    for current_target in _notice_targets(target):
        state = _match_notice_queue_target_state(db, match, context, current_target)
        if not _notice_status_matches_filter(
            status_filter=status_filter,
            status_value=state.status_value,
            display_status=state.display_status,
        ):
            continue
        items.append(
            _notice_queue_item(
                match,
                current_target,
                context.cargo,
                context.driver,
                state.customer,
                state.display_status,
                content=state.notice.get("content") if state.notice else None,
                block_reason=None if state.ready else state.block_reason,
                notice=state.notice,
            )
        )
    return items
