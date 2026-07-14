from app.api.routes.admin_models import MatchNoticeBundleRead, MatchNoticeDraftItem


def _match_notice_bundle_counts(
    items: list[MatchNoticeDraftItem],
) -> tuple[int, int]:
    ready_count = sum(1 for item in items if item.ready)
    blocked_count = sum(1 for item in items if not item.ready)
    return ready_count, blocked_count


def _match_notice_bundle_read(
    *,
    match_id: int,
    notices: list[MatchNoticeDraftItem],
) -> MatchNoticeBundleRead:
    ready_count, blocked_count = _match_notice_bundle_counts(notices)
    return MatchNoticeBundleRead(
        match_id=match_id,
        notices=notices,
        ready_count=ready_count,
        blocked_count=blocked_count,
    )
