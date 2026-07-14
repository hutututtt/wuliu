from app.api.routes.admin_match_action_statuses import _match_action_payload


def _match_fill_geo_action() -> dict[str, str | int]:
    return _match_action_payload({
        "key": "fill_geo",
        "label": "先补坐标",
        "tone": "warning",
        "detail": "地点或路线缺坐标，补坐标后重跑匹配再通知。",
    })


def _match_manual_review_action() -> dict[str, str | int]:
    return _match_action_payload({
        "key": "manual_review",
        "label": "人工复核",
        "tone": "danger",
        "detail": "客户存在风险标签或信用风险，建议人工确认后再推进。",
    })


def _match_confirm_time_action() -> dict[str, str | int]:
    return _match_action_payload({
        "key": "confirm_time",
        "label": "确认时间",
        "tone": "warning",
        "detail": "装车时间或司机到场时间存在缺口，先电话确认再推进。",
    })


def _match_complete_info_action(reason_text: str) -> dict[str, str | int]:
    return _match_action_payload({
        "key": "complete_info",
        "label": "先补资料",
        "tone": "warning",
        "detail": f"{reason_text or '货源或车源资料未收齐'}，补齐后再通知双方。",
    })


def _match_notify_now_action() -> dict[str, str | int]:
    return _match_action_payload({
        "key": "notify_now",
        "label": "优先通知",
        "tone": "success",
        "detail": "分数高且地图可信，可优先生成通知草稿。",
    })


def _match_candidate_action() -> dict[str, str | int]:
    return _match_action_payload({
        "key": "candidate",
        "label": "候选可看",
        "tone": "neutral",
        "detail": "匹配可作为候选，建议结合电话沟通继续判断。",
    })
