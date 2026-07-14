from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app.models import MatchRecord


@dataclass(frozen=True)
class _MatchListRuntime:
    match_stmt: Any
    match_eager_load_options: Any
    sort_matches_for_dispatch: Any
    match_read: Any
    sync_notice_block_follow_ups: Any
    match_order_clause: Any


def _match_list_runtime(admin_attr: Callable[[str, Any], Any]) -> _MatchListRuntime:
    return _MatchListRuntime(
        match_stmt=admin_attr("_match_stmt", lambda **_kwargs: None),
        match_eager_load_options=admin_attr("_match_eager_load_options", lambda: tuple()),
        sort_matches_for_dispatch=admin_attr("_sort_matches_for_dispatch", lambda items, _sort: items),
        match_read=admin_attr("_match_read", lambda _session, item, **_kwargs: item),
        sync_notice_block_follow_ups=admin_attr(
            "_sync_notice_block_follow_ups", lambda _session, _items=None: None
        ),
        match_order_clause=admin_attr(
            "_match_order_clause", lambda _sort: (MatchRecord.id.desc(),)
        ),
    )
