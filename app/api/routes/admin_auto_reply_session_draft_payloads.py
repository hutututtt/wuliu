from app.api.routes.admin_auto_reply_markers import (
    _SessionMissingReplyDraftCandidate,
    _grouped_missing_fields_text,
    _grouped_missing_reply_content,
)
from app.models import BusinessSession, Customer, FollowUp


def _session_missing_reply_draft_title(customer: Customer) -> str:
    return f"自动追问草稿：{customer.name or customer.id}"


def _session_missing_reply_draft_content(
    candidates: list[_SessionMissingReplyDraftCandidate],
) -> str:
    marker_block = "\n".join(candidate.marker for candidate in candidates)
    return (
        f"建议发送：{_grouped_missing_reply_content(candidates)}\n"
        f"缺失字段：{_grouped_missing_fields_text(candidates)}\n"
        f"{marker_block}"
    )


def _session_missing_reply_draft_result_items(
    follow_up: FollowUp,
    *,
    created: bool,
    candidates: list[_SessionMissingReplyDraftCandidate],
) -> list[tuple[FollowUp, bool, str, list[str], BusinessSession]]:
    return [
        (
            follow_up,
            created if index == 0 else False,
            candidate.content,
            candidate.missing_fields,
            candidate.session,
        )
        for index, candidate in enumerate(candidates)
    ]
