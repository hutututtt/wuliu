from app.api.routes.admin_auto_advance_summary import _AutoAdvanceSummary


def _auto_advance_log_summary(
    summary: _AutoAdvanceSummary,
    match_result: dict[str, int],
) -> str:
    return (
        f"自动推进调度：落单 {summary.committed} 条，匹配新增 {match_result.get('created', 0)} 条，"
        f"通知草稿 {summary.drafted} 条，追问草稿 {summary.drafted_missing + summary.updated_missing} 条"
    )


def _auto_advance_log_changes(
    summary: _AutoAdvanceSummary,
    *,
    match_result: dict[str, int],
    dedupe_before: dict,
    session_limit: int,
    match_limit: int,
) -> dict[str, object]:
    return {
        "committed_sessions": summary.committed,
        "failed_sessions": summary.failed_sessions,
        "match_result": match_result,
        "drafted_notices": summary.drafted,
        "failed_notices": summary.failed_notices,
        "drafted_missing_replies": summary.drafted_missing,
        "updated_missing_replies": summary.updated_missing,
        "failed_missing_replies": summary.failed_missing,
        "dedupe": dedupe_before,
        "session_limit": session_limit,
        "match_limit": match_limit,
    }
