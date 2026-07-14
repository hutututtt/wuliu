[根目录](../../CLAUDE.md) > [app](../) > [api](./) > **routes**

# API 路由层

## 模块职责

FastAPI 路由定义层，负责：
- 企微消息接收与验证
- 企微客服同步
- 会话存档同步
- 后台管理 API（CRUD、诊断、通知、报表）
- 热力图数据接口

## 入口与启动

顶层路由挂载点：`app/api/router.py`
```python
api_router = APIRouter()
api_router.include_router(wecom.router, prefix="/wecom", tags=["wecom"])
api_router.include_router(wecom_audit.router, prefix="/wecom/audit", tags=["wecom-audit"])
api_router.include_router(admin.router, prefix="/admin", tags=["admin"])
api_router.include_router(heatmap.router, prefix="/admin/heatmap", tags=["heatmap"])
```

## 对外接口

### `wecom.py` — 企业微信回调
- `GET /api/wecom/callback` — Token 验证（echostr）
- `POST /api/wecom/callback` — 消息/事件接收，解密后交给 MessageIngestService
- `GET /api/wecom/config/status` — 配置状态检查
- `POST /api/wecom/kf/sync` — 手动触发客服消息同步

### `wecom_audit.py` — 会话存档
- `POST /api/wecom/audit/sync` — 触发存档同步
- `GET /api/wecom/audit/status` — 同步状态
- `POST /api/wecom/audit/groups/sync` — 同步群资料

### `admin.py` — 后台管理（最大的路由文件）
包含以下子模块的辅助文件：
- `admin_models.py` — Pydantic 模型定义（80+ 个 Schema）
- `admin_constants.py` — 常量定义（状态、字典、附件类型）
- `admin_utils.py` — 工具函数
- `admin_readers.py` — 列表查询辅助
- `admin_notice_helpers.py` — 匹配通知辅助
- `admin_followups.py` — 跟进查询辅助
- `admin_stats.py` — 统计报表

主要功能分组：
- 客户 CRUD + 导出
- 货源 CRUD + 导出
- 司机 CRUD + 导出
- 车辆 CRUD
- 消息管理 + 导出 + 解析调试 + 训练标注
- 业务会话提交
- 匹配记录 + 通知包 + 派单
- 跟进管理
- 地点坐标管理
- 地图配置诊断
- 系统体检（项目健康 / 运行健康）
- 告警中心
- 运营报表
- 操作日志

### `heatmap.py` — 热力图
- `GET /api/admin/heatmap/data` — GeoJSON + 列表数据
- `GET /api/admin/heatmap/cargo/{cargo_id}/matches` — 货源推荐车辆
- `POST /api/admin/heatmap/cargo/{cargo_id}/confirm-match` — 确认匹配
- `POST /api/admin/heatmap/cargo/{cargo_id}/reject-all` — 拒绝全部
- `GET /api/admin/heatmap/statistics` — 统计

### `wecom_errors.py`
- 企微错误处理

## 相关文件清单

| 文件 | 行数（估） | 职责 |
|------|-----------|------|
| `router.py` | ~10 | 顶层路由挂载 |
| `wecom.py` | ~200+ | 企微回调、同步触发 |
| `wecom_audit.py` | ~150+ | 会话存档同步 |
| `admin.py` | ~3000+ | 后台管理核心（含 models/constants/utils 等辅助） |
| `admin_models.py` | ~500+ | Pydantic Schema 定义 |
| `admin_constants.py` | ~100+ | 常量与字典配置 |
| `admin_utils.py` | ~50+ | 工具函数 |
| `admin_readers.py` | ~100+ | 查询辅助 |
| `admin_notice_helpers.py` | ~150+ | 通知构建 |
| `admin_followups.py` | ~50+ | 跟进查询 |
| `admin_stats.py` | ~100+ | 统计报表 |
| `heatmap.py` | ~303 | 热力图数据 API |
| `wecom_errors.py` | ~20+ | 错误处理 |

## 变更记录 (Changelog)

- **2026-07-01**：初始模块文档，识别 4 个路由组和 12 个路由文件
