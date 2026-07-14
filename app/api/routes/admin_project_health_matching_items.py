from app.api.routes.admin_models import ProjectHealthItem
from app.api.routes.admin_project_health_presenters import _project_health_item


def _matching_health_item(metrics: dict[str, int]) -> ProjectHealthItem:
    return _project_health_item(
        "matching",
        "匹配调度",
        "ready" if metrics["active_matches"] else "warning",
        "ok" if metrics["active_matches"] else "warning",
        (
            f"当前活跃匹配 {metrics['active_matches']} 条，"
            "已支持分数、时间、风险、地图质量排序。"
        ),
        next_step=None if metrics["active_matches"] else "新增或同步更多货源/车源后执行重新匹配。",
        priority=80,
    )
