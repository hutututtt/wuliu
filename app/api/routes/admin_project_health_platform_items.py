from typing import Any

from app.api.routes.admin_models import ProjectHealthItem
from app.api.routes.admin_project_health_presenters import _project_health_item


def _project_health_platform_items(
    *,
    current_settings: Any,
    ai_ready: bool,
) -> list[ProjectHealthItem]:
    return [
        _project_health_item(
            "ai",
            "AI 理解兜底",
            "ready" if ai_ready else "warning",
            "ok" if ai_ready else "warning",
            "AI 已配置，可做复杂上下文理解。"
            if ai_ready
            else "当前为 mock/规则优先，复杂表达不会联网调用模型。",
            next_step=None
            if ai_ready
            else (
                "需要处理“老路线、还是上次那个、顺路车”更多复杂口语时，"
                "配置 AI_PROVIDER 和 AI_API_KEY。"
            ),
            priority=58,
        ),
        _project_health_item(
            "security",
            "公网安全",
            "ready" if current_settings.admin_password else "missing",
            "ok" if current_settings.admin_password else "danger",
            "后台已启用 Basic 登录保护。"
            if current_settings.admin_password
            else "后台未配置 ADMIN_PASSWORD，公网访问会被 fail-closed，但正式部署前必须设置。",
            next_step=None
            if current_settings.admin_password
            else "设置 ADMIN_USERNAME/ADMIN_PASSWORD 并重启服务。",
            priority=98,
        ),
        _project_health_item(
            "ops",
            "部署和监控",
            "warning",
            "warning",
            "已有 Docker、Cloudflare Tunnel、同步状态页；还缺健康告警和后台任务监控。",
            next_step="补充生产部署脚本、Celery/Redis 存活告警、企微同步失败告警。",
            priority=65,
        ),
    ]
