[根目录](../../CLAUDE.md) > [app](../) > **core**

# 核心配置与认证模块

## 模块职责

FastAPI 应用的核心基础设施层：
- 环境变量与配置管理
- HTTP Basic Auth 中间件
- Redis 客户端初始化

## 入口与启动

| 文件 | 职责 |
|------|------|
| `config.py` | Pydantic Settings 配置管理，60 个环境变量 |
| `admin_auth.py` | HTTP Basic Auth 中间件，保护 /admin、/api/admin、/api/wecom 路径 |
| `redis.py` | Redis 客户端初始化（从 REDIS_URL 创建） |

## 认证策略

- 公开路径：`/api/wecom/callback` 不受认证保护
- 受保护前缀：`/admin`、`/api/admin`、`/api/wecom`
- 本地开发（无 ADMIN_PASSWORD）：不拦截
- 公网部署：必须设置 `ADMIN_PASSWORD`，强制 Basic Auth

## 配置说明

核心配置通过 `app/core/config.py` 的 `Settings` 类管理，关键分组：
- **应用**: APP_NAME, APP_ENV, APP_DEBUG, SECRET_KEY, PUBLIC_BASE_URL
- **数据库/缓存**: DATABASE_URL, REDIS_URL, CELERY_BROKER_URL, CELERY_RESULT_BACKEND
- **企微**: WECOM_CORP_ID, WECOM_KF_SECRET, WECOM_TOKEN, WECOM_ENCODING_AES_KEY
- **会话存档**: WECOM_AUDIT_ENABLED, WECOM_AUDIT_SECRET, WECOM_AUDIT_SDK_PATH
- **地图**: AMAP_WEB_KEY, AMAP_JS_KEY, AMAP_SECURITY_JS_CODE
- **AI**: AI_PROVIDER, AI_API_KEY, AI_MODEL, AI_CACHE_ENABLED
- **消息过滤**: LOCAL_FILTER_ENABLED, LOCAL_FILTER_STRATEGY, LOCAL_FILTER_*_CONFIDENCE

## 相关文件清单

| 文件 | 行数（估） | 职责 |
|------|-----------|------|
| `__init__.py` | ~1 | 包标记 |
| `config.py` | ~66 | Pydantic Settings |
| `admin_auth.py` | ~65 | Basic Auth 中间件 |
| `redis.py` | ~5 | Redis 客户端 |

## 变更记录 (Changelog)

- **2026-07-01**：初始模块文档
