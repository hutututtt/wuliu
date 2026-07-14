from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api.router import api_router
from app.core.admin_auth import admin_basic_auth_middleware
from app.core.config import settings
from app.db.session import init_db

BASE_DIR = Path(__file__).resolve().parent.parent


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name, debug=settings.app_debug)
    app.middleware("http")(admin_basic_auth_middleware)
    app.include_router(api_router, prefix="/api")
    app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
    app.mount(
        "/admin-vue/assets",
        StaticFiles(directory=BASE_DIR / "static" / "admin-vue" / "assets"),
        name="admin-vue-assets",
    )

    @app.on_event("startup")
    def startup() -> None:
        if settings.app_env == "local":
            init_db()

    @app.get("/health", tags=["health"])
    async def health() -> dict[str, str]:
        return {"status": "ok", "service": settings.app_name}

    @app.get("/", include_in_schema=False)
    def root_page() -> RedirectResponse:
        return RedirectResponse(url="/admin", status_code=307)

    @app.get("/admin", include_in_schema=False)
    @app.get("/admin/", include_in_schema=False)
    @app.get("/admin/{path:path}", include_in_schema=False)
    def admin_page(path: str = "") -> RedirectResponse:
        suffix = f"/{path}" if path else ""
        return RedirectResponse(url=f"/admin-vue{suffix}", status_code=307)

    @app.get("/admin-vue", include_in_schema=False)
    @app.get("/admin-vue/", include_in_schema=False)
    @app.get("/admin-vue/{path:path}", include_in_schema=False)
    def admin_vue_page(path: str = "") -> FileResponse:
        index_file = BASE_DIR / "static" / "admin-vue" / "index.html"
        return FileResponse(
            index_file,
            headers={
                "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
                "Pragma": "no-cache",
            },
        )

    return app


app = create_app()
