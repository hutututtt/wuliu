from fastapi import HTTPException

from app.models import Customer


def _ensure_customer_can_receive_reply(customer: Customer) -> None:
    if not customer.wecom_external_userid or customer.wecom_external_userid == "sys":
        raise HTTPException(status_code=400, detail="Customer cannot receive WeCom replies")
    if not customer.wecom_open_kfid:
        raise HTTPException(status_code=400, detail="Customer is missing open_kfid")


def _reply_content(payload_content: str) -> str:
    content = payload_content.strip()
    if not content:
        raise HTTPException(status_code=422, detail="Reply content cannot be empty")
    return content


def _reply_error_status_code(error_detail: dict) -> int:
    if error_detail.get("code") == "95001":
        return 429
    if error_detail.get("code") == "wecom_request_failed":
        return 502
    return 409
