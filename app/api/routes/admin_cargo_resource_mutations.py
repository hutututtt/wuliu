from sqlalchemy.orm import Session

from app.api.routes.admin_business_state import _validate_cargo_status_update
from app.api.routes.admin_manual_edit_session_sync import sync_manual_cargo_session_state
from app.api.routes.admin_readers import cargo_read as _cargo_read
from app.api.routes.admin_resource_guards import _cargo_or_404
from app.api.routes.admin_resource_log_summaries import _cargo_log_summary
from app.api.routes.admin_utils import change_set as _change_set
from app.api.routes.admin_utils import log_operation as _log_operation
from app.models import Cargo
from app.schemas.cargo import CargoCreate, CargoRead, CargoUpdate
from app.services.matching_service import MatchingService


def _create_cargo_resource(payload: CargoCreate, db: Session) -> CargoRead:
    data = payload.model_dump()
    cargo = Cargo(**data)
    db.add(cargo)
    db.flush()
    MatchingService(db).match_cargo(cargo.id, commit=False)
    _log_operation(
        db,
        action="create",
        entity_type="cargo",
        entity_id=cargo.id,
        summary=_cargo_log_summary("新增", cargo),
        changes=data,
    )
    db.commit()
    db.refresh(cargo)
    return _cargo_read(db, cargo)


def _update_cargo_resource(
    cargo_id: int,
    payload: CargoUpdate,
    db: Session,
) -> CargoRead:
    cargo = _cargo_or_404(db, cargo_id)
    data = payload.model_dump(exclude_unset=True)
    _validate_cargo_status_update(db, cargo, data.get("status"))
    changes = _change_set(cargo, data)
    for key, value in data.items():
        setattr(cargo, key, value)
    sync_manual_cargo_session_state(db, cargo.id, data)
    db.flush()
    MatchingService(db).match_cargo(cargo.id, commit=False)
    if changes:
        _log_operation(
            db,
            action="update",
            entity_type="cargo",
            entity_id=cargo.id,
            summary=_cargo_log_summary("更新", cargo),
            changes=changes,
        )
    db.commit()
    db.refresh(cargo)
    return _cargo_read(db, cargo)
