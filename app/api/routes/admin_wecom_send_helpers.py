import httpx
from sqlalchemy.orm import Session

from app.api.routes.admin_facade import admin_attr as _admin_attr
from app.api.routes.admin_wecom_error_details import _wecom_missing_external_userid_detail, _wecom_missing_open_kfid_detail, _wecom_request_failed_detail
from app.api.routes.admin_wecom_send_failures import WeComSendResult, _wecom_send_exception_result, _wecom_send_failure_result
from app.api.routes.admin_wecom_send_success import _record_wecom_send_success
from app.api.routes.wecom_errors import friendly_wecom_error as _friendly_wecom_error
from app.models import Customer
from app.services.wecom_client import WeComClient


async def _send_wecom_text_for_customer(
    db: Session,
    customer: Customer,
    content: str,
    *,
    match_id: int | None = None,
    notice_target: str | None = None,
    message_classification: str = "reply",
    mark_notice_sent: bool = True,
    create_missing_follow_up: bool = False,
) -> WeComSendResult:
    if not customer.wecom_external_userid or customer.wecom_external_userid == "sys":
        return _wecom_send_failure_result(
            db,
            customer,
            _wecom_missing_external_userid_detail(),
            content,
            match_id=match_id,
            notice_target=notice_target,
            create_follow_up=create_missing_follow_up,
            admin_attr=_admin_attr,
        )
    if not customer.wecom_open_kfid:
        return _wecom_send_failure_result(
            db,
            customer,
            _wecom_missing_open_kfid_detail(),
            content,
            match_id=match_id,
            notice_target=notice_target,
            create_follow_up=create_missing_follow_up,
            admin_attr=_admin_attr,
        )
    try:
        result = await _admin_attr("WeComClient", WeComClient)().send_kf_text(
            customer.wecom_open_kfid,
            customer.wecom_external_userid,
            content,
        )
    except RuntimeError as exc:
        _, detail = _admin_attr("_friendly_wecom_error", _friendly_wecom_error)(str(exc))
        return _wecom_send_exception_result(
            db,
            customer,
            detail,
            content,
            match_id=match_id,
            notice_target=notice_target,
            admin_attr=_admin_attr,
        )
    except httpx.HTTPError:
        return _wecom_send_exception_result(
            db,
            customer,
            _wecom_request_failed_detail(),
            content,
            match_id=match_id,
            notice_target=notice_target,
            admin_attr=_admin_attr,
        )

    message = _record_wecom_send_success(
        db,
        customer,
        content,
        result,
        message_classification=message_classification,
        mark_notice_sent=mark_notice_sent,
        match_id=match_id,
        notice_target=notice_target,
        admin_attr=_admin_attr,
    )
    return message, None, None
