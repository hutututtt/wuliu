from app.api.routes.admin_map_config_item_factory import _map_config_item
from app.api.routes.admin_map_config_key_checks import _same_amap_key_configured
from app.api.routes.admin_models import MapConfigCheckItem
from app.core.config import settings


def _map_config_items(host: str, is_local_host: bool) -> list[MapConfigCheckItem]:
    same_amap_key = _same_amap_key_configured()
    items = [
        _map_config_item(
            "public_base_url",
            "公网访问域名",
            "warning" if is_local_host else "ready",
            f"当前识别域名：{host or '-'}。",
            next_step="线上部署时配置 PUBLIC_BASE_URL=https://你的域名。"
            if is_local_host or not settings.public_base_url
            else None,
        ),
        _map_config_item(
            "amap_web_key",
            "高德 Web 服务 Key",
            "ready" if settings.amap_web_key else "warning",
            "已配置，后端可优先使用高德地理编码和驾车路径。"
            if settings.amap_web_key
            else "未配置，匹配仍可使用离线/手工坐标和道路估算。",
            next_step=None
            if settings.amap_web_key
            else "需要真实地址解析和驾车距离时，配置 AMAP_WEB_KEY。",
        ),
        _map_config_item(
            "amap_js_key",
            "高德 JS API Key",
            "ready" if settings.amap_js_key else "warning",
            "已配置，地图调度页可以加载高德 JS 地图。"
            if settings.amap_js_key
            else "未配置，地图调度页会显示点位清单但不渲染地图画布。",
            next_step=None if settings.amap_js_key else "配置 AMAP_JS_KEY 后刷新后台。",
        ),
        _map_config_item(
            "amap_security_js_code",
            "JS API 安全密钥",
            "ready"
            if settings.amap_security_js_code
            else "warning"
            if settings.amap_js_key
            else "missing",
            "已配置，前端加载 JS API 时会注入 securityJsCode。"
            if settings.amap_security_js_code
            else "未配置安全密钥。",
            next_step=None
            if settings.amap_security_js_code
            else "在高德控制台查看 JS API 安全密钥，配置 AMAP_SECURITY_JS_CODE。",
        ),
        _map_config_item(
            "key_separation",
            "Key 用途隔离",
            "warning" if same_amap_key else "ready",
            "Web 服务 Key 和 JS API Key 使用了同一个值。"
            if same_amap_key
            else "Web 服务和 JS API 可分别配置，便于限制权限和排查额度。",
            next_step="建议在高德控制台分别创建 Web 服务 Key 与 JS API Key。"
            if same_amap_key
            else None,
        ),
    ]
    if settings.amap_js_key:
        items.append(
            _map_config_item(
                "js_domain_whitelist",
                "JS 域名白名单",
                "warning" if is_local_host else "ready",
                f"JS API 应允许当前访问域名：{host or '-'}。",
                next_step="上线后到高德控制台把正式后台域名加入 JS API Key 的域名白名单。"
                if is_local_host
                else "确认高德控制台 JS API Key 已允许这个后台域名。",
            )
        )
    return items
