import sys
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.routes.admin_session_update_results import _session_update_summary
from app.api.routes.admin_sessions import _session_read
from app.api.routes.admin_utils import change_set as _change_set
from app.api.routes.admin_utils import log_operation as _log_operation
from app.db.session import get_db
from app.models import BusinessSession
from app.schemas.business_session import BusinessSessionRead, BusinessSessionUpdate
from app.services.business_session_service import BusinessSessionService
from app.services.session_completion import session_completion

router = APIRouter()


def _admin_attr(name: str, default: Any) -> Any:
    admin_module = sys.modules.get("app.api.routes.admin")
    return getattr(admin_module, name, default) if admin_module is not None else default


@router.patch("/sessions/{session_id}", response_model=BusinessSessionRead)
def update_business_session(
    session_id: int, payload: BusinessSessionUpdate, db: Session = Depends(get_db)
) -> BusinessSessionRead:
    session = db.get(BusinessSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    data = payload.model_dump(exclude_unset=True)
    if "state" in data and data["state"] is not None:
        data["state"] = {
            key: value
            for key, value in data["state"].items()
            if value is not None and value != ""
        }
        if "status" not in data or data.get("status") != "closed":
            data["status"] = (
                "ready"
                if _admin_attr("session_completion", session_completion)(
                    session.session_type, data["state"]
                )["is_complete"]
                else "collecting"
            )
    changes = _admin_attr("_change_set", _change_set)(session, data)
    for key, value in data.items():
        setattr(session, key, value)
    _admin_attr("BusinessSessionService", BusinessSessionService)(db).sync_session_follow_ups(
        session
    )
    if changes:
        _admin_attr("_log_operation", _log_operation)(
            db,
            action="update",
            entity_type="session",
            entity_id=session.id,
            summary=_session_update_summary(session.session_type),
            changes=changes,
        )
    db.commit()
    db.refresh(session)
    return _admin_attr("_session_read", _session_read)(db, session)
