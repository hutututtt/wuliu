from fastapi import APIRouter

from app.api.routes import admin_cargo_resources, admin_driver_resources
from app.api.routes.admin_cargo_resources import (
    create_cargo,
    export_cargo,
    list_cargo,
    update_cargo,
)
from app.api.routes.admin_driver_resources import (
    create_driver,
    export_drivers,
    list_drivers,
    update_driver,
)

router = APIRouter()
router.include_router(admin_cargo_resources.router)
router.include_router(admin_driver_resources.router)
