import sys
from typing import Any

from app.models import MatchRecord


def admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


def _match_notice_reply_prompt(
    match: MatchRecord,
    target: str,
) -> dict[str, Any] | None:
    summary = admin_attr("_match_summary", lambda _match: {})(match)
    completeness = summary.get("business_completeness") or {}
    prompts = completeness.get("reply_prompts") or []
    for prompt in prompts:
        if not isinstance(prompt, dict):
            continue
        if prompt.get("target") != target:
            continue
        content = str(prompt.get("content") or "").strip()
        if not content:
            continue
        return {**prompt, "content": content}
    return None
