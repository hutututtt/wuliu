from fastapi import APIRouter

from app.api.routes import admin, heatmap, wecom, wecom_audit

api_router = APIRouter()
api_router.include_router(wecom.router, prefix="/wecom", tags=["wecom"])
api_router.include_router(wecom_audit.router, prefix="/wecom/audit", tags=["wecom-audit"])
api_router.include_router(admin.router, prefix="/admin", tags=["admin"])
api_router.include_router(heatmap.router, prefix="/admin/heatmap", tags=["heatmap"])
