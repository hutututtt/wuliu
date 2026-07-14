from app.models import Customer, MatchRecord


def _match_missing_reply_draft_title(
    customer: Customer | None,
    customer_id: int,
) -> str:
    title_name = customer.name or customer.id if customer else customer_id
    return f"匹配补资料草稿：{title_name}"


def _match_missing_reply_draft_content(
    *,
    match: MatchRecord,
    target: str,
    suggested_reply: str,
    missing_fields: list[str],
    marker: str,
) -> str:
    label = "货主" if target == "cargo" else "司机"
    return (
        f"建议发送：{suggested_reply}\n"
        f"缺失字段：{'、'.join(missing_fields)}\n"
        f"来源：匹配 #{match.id} {label}通知受限\n"
        f"{marker}"
    )
