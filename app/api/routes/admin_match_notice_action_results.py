from app.api.routes.admin_models import MatchNoticeBundleRead, MatchNoticeRead


def _match_notice_read(
    *,
    target: str,
    customer_id: int,
    content: str,
) -> MatchNoticeRead:
    return MatchNoticeRead(target=target, customer_id=customer_id, content=content)


def _draft_notice_log_changes(*, target: str) -> dict[str, object]:
    return {"target": target}


def _draft_notice_summary(*, match_id: int, target: str) -> str:
    return f"生成匹配通知草稿：#{match_id} {target}"


def _notice_bundle_log_changes(bundle: MatchNoticeBundleRead) -> dict[str, object]:
    return {
        "ready_count": bundle.ready_count,
        "blocked_count": bundle.blocked_count,
        "targets": [item.target for item in bundle.notices if item.ready],
    }


def _notice_bundle_summary(match_id: int) -> str:
    return f"生成匹配通知包：#{match_id}"
