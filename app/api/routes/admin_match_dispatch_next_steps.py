from typing import Any


def _match_dispatch_next_steps(
    *,
    action: dict[str, str | int],
    geo_quality: str,
    time_window: dict[str, Any],
) -> list[str]:
    next_steps: list[str] = []
    action_key = str(action.get("key") or "candidate")
    if action_key == "fill_geo":
        next_steps.append("先补齐待解析地点坐标，再重新匹配")
    elif action_key == "complete_info":
        next_steps.append("先按缺失字段补齐货源和车源资料，再生成通知")
    elif action_key == "manual_review":
        next_steps.append("先人工复核客户风险，再通知")
    elif action_key == "notice_failed":
        next_steps.append("查看失败原因，重新发送或电话/微信确认后标记人工已通知")
    elif action_key == "notice_blocked":
        next_steps.append("先补齐另一侧企微身份或业务资料，再补发通知")
    elif action_key == "notify_now":
        next_steps.append("优先生成通知草稿并联系双方")
    elif action_key == "send_notice":
        next_steps.append("通知草稿已生成，先发送或人工标记已通知")
    elif action_key == "wait_reply":
        next_steps.append("查看通知队列，等待或催促双方回复")
    elif action_key == "complete_trip":
        next_steps.append("跟进装卸结果，完成后点完成")
    elif action_key in {"done", "closed"}:
        next_steps.append("仅做记录复盘")
    else:
        next_steps.append("作为候选，电话确认时间和装卸细节")

    if geo_quality != "high":
        next_steps.append("成交前人工复核地图距离")
    if time_window.get("verdict") in {
        "early",
        "too_early",
        "late",
        "conflict",
        "cargo_missing",
        "driver_missing",
    }:
        next_steps.append("电话确认装车和到场时间")

    return next_steps
