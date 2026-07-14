from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Customer


def _ensure_unique_customer_identity(
    db: Session,
    *,
    phone: str | None = None,
    wecom_external_userid: str | None = None,
    exclude_customer_id: int | None = None,
) -> None:
    checks = [
        ("手机号", Customer.phone, phone),
        ("企微客户ID", Customer.wecom_external_userid, wecom_external_userid),
    ]
    for label, column, value in checks:
        if not value:
            continue
        stmt = select(Customer).where(column == value)
        if exclude_customer_id:
            stmt = stmt.where(Customer.id != exclude_customer_id)
        existing = db.scalar(stmt)
        if existing:
            raise HTTPException(
                status_code=409,
                detail=f"{label}已属于客户「{existing.name or existing.id}」，请勿重复创建。",
            )
