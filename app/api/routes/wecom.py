import json
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.core.paths import read_json_path_candidates, runtime_data_path
from app.core.config import settings
from app.core.redis import redis_client
from app.db.session import SessionLocal, get_db
from app.services.message_ingest import MessageIngestService
from app.services.wecom_crypto import WeComCryptoService
from app.services.wecom_kf_event_store import load_latest_kf_event
from app.services.wecom_kf_sync import WeComKfSyncService
from app.services.wecom_sync_store import load_latest_kf_sync

router = APIRouter()


def _safe_callback_event(item: dict) -> dict[str, str | None]:
    return {
        "event": item.get("Event") or item.get("InfoType") or item.get("MsgType"),
        "create_time": item.get("CreateTime") or item.get("TimeStamp"),
        "open_kfid": item.get("OpenKfId") or item.get("open_kfid"),
        "from_user": item.get("FromUserName")
        or item.get("ExternalUserID")
        or item.get("external_userid"),
        "suite_id": item.get("SuiteId"),
        "to_user": item.get("ToUserName"),
    }


def _sync_kf_messages_from_callback(token: str | None, open_kfid: str | None) -> dict:
    with SessionLocal() as sync_db:
        return WeComKfSyncService(sync_db).sync(
            token=token,
            open_kfid=open_kfid,
            max_pages=3,
        )


@router.get("/config/status")
def get_wecom_config_status() -> dict:
    latest_sync = load_latest_kf_sync()
    latest_kf_event = load_latest_kf_event()
    latest_kf_raw_event = latest_kf_event.get("raw_event") or {}
    latest_callback = {}
    callback_history = []
    for latest_callback_path in read_json_path_candidates("latest_wecom_callback_full.json"):
        if not latest_callback_path.exists():
            continue
        try:
            latest_callback = json.loads(latest_callback_path.read_text())
        except json.JSONDecodeError:
            latest_callback = {}
        break
    for callback_history_path in read_json_path_candidates("wecom_callback_history.json"):
        if not callback_history_path.exists():
            continue
        try:
            callback_history = json.loads(callback_history_path.read_text())[:10]
        except json.JSONDecodeError:
            callback_history = []
        break
    if latest_callback and not any(
        item.get("Event") or item.get("InfoType") or item.get("MsgType")
        for item in callback_history
    ):
        callback_history = [latest_callback]
    return {
        "corp_id_configured": bool(settings.wecom_corp_id),
        "kf_secret_configured": bool(settings.wecom_kf_secret),
        "callback_token_configured": bool(settings.wecom_token),
        "encoding_aes_key_configured": bool(settings.wecom_encoding_aes_key),
        "kf_link": settings.wecom_kf_link,
        "callback_path": "/api/wecom/callback",
        "admin_auth_enabled": bool(settings.admin_password),
        "latest_callback": {
            "event": latest_callback.get("Event") or latest_callback.get("InfoType"),
            "create_time": latest_callback.get("CreateTime") or latest_callback.get("TimeStamp"),
            "open_kfid": latest_callback.get("OpenKfId"),
        },
        "callback_history": [_safe_callback_event(item) for item in callback_history],
        "latest_kf_event": {
            "event": latest_kf_raw_event.get("Event"),
            "create_time": latest_kf_raw_event.get("CreateTime"),
            "open_kfid": latest_kf_event.get("open_kfid"),
            "has_token": bool(latest_kf_event.get("token")),
        },
        "latest_sync": _friendly_sync_status(latest_sync),
        "ready": all(
            [
                settings.wecom_corp_id,
                settings.wecom_kf_secret,
                settings.wecom_token,
                settings.wecom_encoding_aes_key,
            ]
        ),
    }


def _friendly_sync_status(latest_sync: dict) -> dict:
    latest_sync = {key: value for key, value in latest_sync.items() if key != "token"}
    latest_sync.setdefault("last_success_at", latest_sync.get("updated_at"))
    latest_sync.setdefault("last_success_messages", latest_sync.get("messages", 0))
    error = latest_sync.get("error")
    if not error:
        latest_sync.setdefault("message", "")
        return latest_sync
    friendly = dict(latest_sync)
    if "95007" in error:
        friendly["message"] = "企业微信消息 token 已失效，等客户再发一条消息会自动同步。"
    elif "48002" in error:
        friendly["message"] = "接口权限或可信 IP 未生效，请检查企业微信后台权限配置。"
    else:
        friendly["message"] = "企业微信同步失败，请查看错误详情。"
    return friendly


@router.get("/callback")
def verify_callback(
    msg_signature: str | None = Query(default=None),
    signature: str | None = Query(default=None),
    timestamp: str = Query(...),
    nonce: str = Query(...),
    echostr: str = Query(...),
) -> PlainTextResponse:
    callback_signature = msg_signature or signature
    if not callback_signature:
        return PlainTextResponse("missing signature", status_code=400)
    plain = WeComCryptoService().verify_url(callback_signature, timestamp, nonce, echostr)
    return PlainTextResponse(plain)


@router.post("/callback")
async def receive_callback(
    request: Request,
    background_tasks: BackgroundTasks,
    msg_signature: str | None = Query(default=None),
    signature: str | None = Query(default=None),
    timestamp: str = Query(...),
    nonce: str = Query(...),
    db: Session = Depends(get_db),
) -> str:
    body = await request.body()
    callback_signature = msg_signature or signature
    if not callback_signature:
        return PlainTextResponse("missing signature", status_code=400)
    payload = WeComCryptoService().decrypt_message(
        callback_signature, timestamp, nonce, body.decode()
    )
    latest_callback_path = runtime_data_path("latest_wecom_callback_full.json")
    latest_callback_path.parent.mkdir(parents=True, exist_ok=True)
    latest_callback_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2)
    )
    MessageIngestService(db).ingest_wecom_event(payload)
    if payload.get("Event") == "kf_msg_or_event":
        background_tasks.add_task(
            _sync_kf_messages_from_callback,
            payload.get("Token"),
            payload.get("OpenKfId"),
        )
    return PlainTextResponse("success")


@router.post("/kf/sync")
def sync_kf_messages(
    token: str | None = None,
    cursor: str | None = None,
    open_kfid: str | None = None,
    limit: int = 1000,
    max_pages: int = 3,
    db: Session = Depends(get_db),
) -> dict:
    try:
        return WeComKfSyncService(db).sync(
            token=token,
            cursor=cursor,
            open_kfid=open_kfid,
            limit=limit,
            max_pages=max_pages,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/kf/sync/status")
def get_kf_sync_status() -> dict[str, str | None]:
    return {"cursor": redis_client.get(WeComKfSyncService.cursor_key)}


@router.post("/kf/sync/reset")
def reset_kf_sync_cursor() -> dict[str, bool]:
    redis_client.delete(WeComKfSyncService.cursor_key)
    return {"ok": True}
