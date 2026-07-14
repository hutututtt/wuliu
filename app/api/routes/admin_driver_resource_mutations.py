from sqlalchemy.orm import Session

from app.api.routes.admin_business_state import (
    _latest_vehicle_for_driver,
    _split_driver_payload,
    _validate_driver_status_update,
)
from app.api.routes.admin_driver_update_changes import _driver_update_changes
from app.api.routes.admin_manual_edit_session_sync import sync_manual_driver_session_state
from app.api.routes.admin_readers import driver_read as _driver_read
from app.api.routes.admin_resource_guards import _driver_or_404
from app.api.routes.admin_resource_log_summaries import _driver_log_summary
from app.api.routes.admin_utils import log_operation as _log_operation
from app.models import Driver, Vehicle
from app.schemas.driver import DriverCreate, DriverRead, DriverUpdate
from app.services.matching_service import MatchingService


def _create_driver_resource(payload: DriverCreate, db: Session) -> DriverRead:
    data = payload.model_dump()
    driver_data, vehicle_data = _split_driver_payload(data)
    driver = Driver(**driver_data)
    db.add(driver)
    db.flush()
    vehicle = Vehicle(driver_id=driver.id, **vehicle_data)
    db.add(vehicle)
    db.flush()
    MatchingService(db).match_vehicle(vehicle.id, commit=False)
    _log_operation(
        db,
        action="create",
        entity_type="driver",
        entity_id=driver.id,
        summary=_driver_log_summary("新增", driver, vehicle),
        changes=data,
    )
    db.commit()
    db.refresh(driver)
    return _driver_read(db, driver)


def _update_driver_resource(
    driver_id: int,
    payload: DriverUpdate,
    db: Session,
) -> DriverRead:
    driver = _driver_or_404(db, driver_id)
    data = payload.model_dump(exclude_unset=True)
    _validate_driver_status_update(db, driver, data.get("status"))
    driver_data, vehicle_data = _split_driver_payload(data)
    vehicle = _latest_vehicle_for_driver(db, driver, create=bool(vehicle_data))
    changes = _driver_update_changes(
        driver,
        vehicle,
        driver_data=driver_data,
        vehicle_data=vehicle_data,
    )
    for key, value in driver_data.items():
        setattr(driver, key, value)
    if vehicle:
        for key, value in vehicle_data.items():
            setattr(vehicle, key, value)
        sync_manual_driver_session_state(db, vehicle.id, data)
    db.flush()
    if vehicle:
        MatchingService(db).match_vehicle(vehicle.id, commit=False)
    if changes:
        _log_operation(
            db,
            action="update",
            entity_type="driver",
            entity_id=driver.id,
            summary=_driver_log_summary("更新", driver, vehicle),
            changes=changes,
        )
    db.commit()
    db.refresh(driver)
    return _driver_read(db, driver)
