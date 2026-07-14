from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.api.routes.admin_facade import admin_attr as _admin_attr
from app.api.routes.admin_auto_reply_match_followups import (
    _close_match_missing_reply_draft,
    _match_notice_reply_prompt,
)
from app.models import Cargo, FollowUp, MatchRecord, Vehicle


def _validate_match_missing_reply_before_send(
    db: Session,
    follow_up: FollowUp,
    match_id: int | None,
    notice_target: str | None,
) -> None:
    if not match_id or notice_target not in {"cargo", "driver"}:
        return

    def close_current(reason: str) -> None:
        follow_up.status = "done"
        follow_up.completed_at = datetime.now(UTC).replace(tzinfo=None)
        follow_up.content = f"{follow_up.content or ''}\n{reason}".strip()

    match = db.get(MatchRecord, match_id)
    if match is None:
        close_current("匹配不存在，补资料草稿自动关闭。")
        raise HTTPException(status_code=409, detail="匹配不存在，补资料草稿已关闭")
    cargo = db.get(Cargo, match.cargo_id)
    vehicle = db.get(Vehicle, match.vehicle_id)
    driver = vehicle.driver if vehicle else None
    if match.status in {"confirmed", "completed", "rejected", "superseded"}:
        _admin_attr("_sync_notice_block_follow_up_for_target", None)(
            db,
            match,
            cargo,
            driver,
            notice_target,
            ready=True,
            block_reason=None,
        )
        if match.status == "confirmed":
            reason = "匹配已确认，补资料草稿自动关闭。"
            detail = "匹配已确认，补资料草稿已关闭"
        else:
            reason = "匹配已关闭，补资料草稿自动关闭。"
            detail = "匹配已关闭，补资料草稿已关闭"
        close_current(reason)
        raise HTTPException(status_code=409, detail=detail)
    if cargo is None or vehicle is None or driver is None:
        close_current("匹配货源或车源不存在，补资料草稿自动关闭。")
        raise HTTPException(status_code=409, detail="匹配货源或车源不存在，补资料草稿已关闭")
    business_ready, block_reason = _admin_attr("_match_business_notice_readiness", None)(
        match,
        cargo,
        vehicle,
        driver,
        db=db,
    )
    changed = _admin_attr("_sync_notice_block_follow_up_for_target", None)(
        db,
        match,
        cargo,
        driver,
        notice_target,
        ready=business_ready,
        block_reason=block_reason,
    )
    prompt = _match_notice_reply_prompt(match, notice_target)
    if business_ready or prompt is None:
        if changed:
            db.flush()
        if not business_ready:
            _close_match_missing_reply_draft(
                db,
                follow_up.customer_id,
                match.id,
                notice_target,
                "当前匹配不需要向该侧补资料，自动关闭。",
            )
        raise HTTPException(status_code=409, detail="当前匹配不需要向该侧补资料，补资料草稿已关闭")
    if changed:
        db.flush()
