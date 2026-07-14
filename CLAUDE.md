# 物流企微后台 - 架构文档

## 变更记录 (Changelog)

- **2026-07-01 (18:51)**：增量扫描完成，更新 Vehicle 多对多匹配模型、热力图模块、前端 Leaflet 依赖、迁移脚本
- **2026-07-01**：初始架构扫描完成，识别核心模块、API端点、数据模型和业务流程

## 项目愿景

**单一场景聚焦**：物流企微客服入口 + 智能匹配后台的 FastAPI MVP。通过两个企微消息入口（客服聊天 + 会话存档），自动理解和匹配货源/司机，提供**热力图地图可视化**作为运营核心工具。

**核心价值**：把物流交易流程从"人工匹配 + 小时级"压到"自动推荐 + 秒级"，让后台运营者通过热力图实时看到货源和司机分布，快速响应。

## 架构总览

```
┌─────────────────────────────────────────────────────────────┐
│                    企业微信客服入口                           │
│                (WeChat Work Customer Service)                │
└─────────────────────┬───────────────────────────────────────┘
                      │ 回调 / 手动同步 / 定时拉取
                      ▼
┌─────────────────────────────────────────────────────────────┐
│              FastAPI 后台 (app/)                             │
│                                                               │
│  ┌─────────────────────────────────────────────────────┐    │
│  │ 消息入口 (wecom.py)                                  │    │
│  │ - /api/wecom/callback (企微回调)                     │    │
│  │ - /api/wecom/kf/sync (手动/定时拉取)               │    │
│  │ - /api/wecom/audit/* (会话存档入口)                 │    │
│  └─────────────────────────────────────────────────────┘    │
│                      │                                        │
│  ┌──────────────────▼──────────────────────────────────┐    │
│  │ 消息理解与分类 (services/)                          │    │
│  │ - message_ingest: 入库、去重、客户创建              │    │
│  │ - message_classifier: 规则+AI理解（货/车/确认等）   │    │
│  │ - local_message_filter: FastText + 朴素贝叶斯过滤   │    │
│  │ - contextual_understanding: 上下文/历史会话复用      │    │
│  └──────────────────┬──────────────────────────────────┘    │
│                      │                                        │
│  ┌──────────────────▼──────────────────────────────────┐    │
│  │ 业务会话与状态 (business_session_service)            │    │
│  │ - 10秒聚合、去重、缺字段追问                         │    │
│  │ - 跟进管理（待补、收齐、变更、异常）                 │    │
│  │ - 确认/拒绝/取消/完成闭环                            │    │
│  └──────────────────┬──────────────────────────────────┘    │
│                      │                                        │
│  ┌──────────────────▼──────────────────────────────────┐    │
│  │ 匹配引擎 (matching_service.py)                      │    │
│  │ - Cargo x Vehicle 多对多匹配                         │    │
│  │ - 距离、方向、绕行、车型、风险评分                   │    │
│  │ - 高德地理编码/驾车路径（可选）+ 本地降级             │    │
│  │ - 坐标/路线缓存                                      │    │
│  └──────────────────┬──────────────────────────────────┘    │
│                      │                                        │
│  ┌──────────────────▼──────────────────────────────────┐    │
│  │ 自动回复与通知 (auto_reply_service.py)              │    │
│  │ - 匹配通知包、收件箱队列                             │    │
│  │ - 业务资料更新、状态变更通知                         │    │
│  └──────────────────────────────────────────────────────┘    │
│                      │                                        │
│  ┌─────────────────────────────────────────────────────┐    │
│  │ 后台管理 API (admin.py + heatmap.py)                │    │
│  │ - 客户/货源/车辆/匹配 CRUD + 搜索筛选              │    │
│  │ - 热力图数据（GeoJSON 格式）                        │    │
│  │ - 系统诊断、地图配置、运营报表                       │    │
│  │ - 消息解析调试、词库管理、训练工具                   │    │
│  └─────────────────────────────────────────────────────┘    │
│                                                               │
│ 数据层 (models/schemas/)                                      │
│ - Customer, Cargo, Driver, Vehicle, Message, MatchRecord     │
│ - BusinessSession, FollowUp, GeoPoint, GeoRoute, etc.      │
│                                                               │
│ 任务队列 (jobs/tasks.py + celery_app.py)                    │
│ - 定时同步企微消息、10秒聚合、定期扫描缺字段              │
│ - 地点解析、AI理解缓存更新                                  │
└─────────────────────────────────────────────────────────────┘
                      │
        ┌─────────────┼─────────────┐
        ▼             ▼             ▼
    MySQL 8.4    Redis 7.2     Celery Beat
    (业务库)    (消息聚合、   (定时任务)
                 缓存、队列)
```

## 模块结构图

```mermaid
graph TD
    A["物流企微后台<br/>(根目录)"] --> B["app<br/>(FastAPI后台)"]
    A --> C["admin-vue<br/>(Vue3前端)"]
    A --> D["tests<br/>(测试用例)"]
    A --> E["static<br/>(产物资源)"]
    A --> F["migrations<br/>(迁移脚本)"]
    A --> G["data<br/>(数据文件)"]
    
    B --> B1["api/<br/>(路由层)"]
    B --> B2["services/<br/>(业务逻辑)"]
    B --> B3["models/<br/>(数据模型)"]
    B --> B4["jobs/<br/>(任务队列)"]
    B --> B5["core/<br/>(配置/认证)"]
    B --> B6["db/<br/>(数据库连接)"]
    
    B1 --> B1a["wecom.py<br/>(企微接口)"]
    B1 --> B1b["wecom_audit.py<br/>(会话存档)"]
    B1 --> B1c["admin.py<br/>(后台管理)"]
    B1 --> B1d["heatmap.py<br/>(热力图)"]
    
    B2 --> B2a["message_ingest<br/>(消息入库)"]
    B2 --> B2b["message_classifier<br/>(消息分类)"]
    B2 --> B2c["matching_service<br/>(匹配引擎)"]
    B2 --> B2d["business_session_service<br/>(会话管理)"]
    B2 --> B2e["auto_reply_service<br/>(自动回复)"]
    B2 --> B2f["geo_service<br/>(地理编码)"]
    
    B3 --> B3a["customer.py<br/>(客户)"]
    B3 --> B3b["cargo.py<br/>(货源)"]
    B3 --> B3c["driver.py<br/>(司机)"]
    B3 --> B3d["vehicle.py<br/>(车辆)"]
    B3 --> B3e["match_record.py<br/>(匹配)"]
    B3 --> B3f["business_session.py<br/>(会话)"]
    B3 --> B3g["message.py<br/>(消息)"]
    
    C --> C1["src/"]
    C1 --> C1a["views/<br/>(13 个页面)"]
    C1 --> C1b["api/<br/>(HTTP客户端)"]
    C1 --> C1c["stores/<br/>(Pinia状态)"]
    C1 --> C1d["router/<br/>(路由配置)"]
    
    C1a --> C1a1["CustomersView"]
    C1a --> C1a2["CargoView"]
    C1a --> C1a3["DriversView"]
    C1a --> C1a4["MatchesView"]
    C1a --> C1a5["MapView"]
    C1a --> C1a6["HeatmapView"]
    C1a --> C1a7["SystemView"]
    
    click B1a "./app/api/routes/CLAUDE.md" "查看 API 路由模块"
    click B2a "./app/services/CLAUDE.md" "查看 services 模块"
    click B3a "./app/models/CLAUDE.md" "查看 models 模块"
```

## 模块索引

| 模块路径 | 语言 | 入口 | 职责 |
|---------|------|------|------|
| `app/` | Python | `main.py` | FastAPI 应用主体，路由挂载、中间件初始化、静态资源托管 |
| `app/api/routes/` | Python | `router.py` | 三大路由集：wecom（企微接口）、wecom_audit（存档）、admin（后台管理）+ heatmap（热力图） |
| `app/services/` | Python | - | 业务逻辑服务层：消息入库、分类、匹配、地理编码、自动回复、会话聚合 |
| `app/models/` | Python | `__init__.py` | SQLAlchemy ORM 15个数据模型：Customer、Cargo、Driver、Vehicle、Message 等 |
| `app/schemas/` | Python | - | Pydantic 请求/响应模式定义 |
| `app/jobs/` | Python | `celery_app.py` | Celery 定时任务和异步队列调度 |
| `app/core/` | Python | `config.py` | 配置、环境变量、BasicAuth 中间件、Redis 客户端 |
| `app/db/` | Python | `session.py` | 数据库连接、ORM 初始化、轻量 Schema 迁移 |
| `app/cli.py` | Python | - | Typer 命令行工具：初始化数据库、训练过滤器模型 |
| `admin-vue/` | Vue 3 + TypeScript | `src/main.ts` | 后台前端应用：13 个管理页面 + Leaflet 地图集成 |
| `admin-vue/src/views/` | Vue | - | 13 个管理页面：客户、消息、会话、货源、司机、匹配、跟进、地图、热力图、系统、词库、首页 |
| `admin-vue/src/api/` | TypeScript | `http.ts` | HTTP 客户端、API 请求封装（business/dispatch/system/workflow/heatmap/dictionaries） |
| `admin-vue/src/stores/` | TypeScript | - | Pinia 全局状态管理（business/dispatch/system/workflow/dictionaries） |
| `admin-vue/src/router/` | TypeScript | `index.ts` | Vue Router 12 条路由配置 |
| `tests/` | Python | - | 4 个测试文件：admin_auth、admin_app、business_flow、wecom_audit_ingest |
| `migrations/` | SQL | - | 数据库迁移脚本：001 Vehicle 表创建、Driver → Vehicle 迁移 |
| `docker-compose.yml` | YAML | - | 开发环境编排：API、Worker、Beat、MySQL、Redis |
| `data/` | JSON/DB | - | 训练数据、模型文件、事件记录、数据库备份 |

## 核心 API 端点

### 企业微信接口 (`/api/wecom/*`)
- `GET/POST /api/wecom/callback` — 企业微信回调（回调Token验证、加密解密、事件分发）
- `POST /api/wecom/kf/sync` — 手动触发微信客服消息同步
- `GET /api/wecom/config/status` — 企微配置及同步状态检查

### 会话存档接口 (`/api/wecom/audit/*`)
- `POST /api/wecom/audit/sync` — 触发会话存档消息同步
- `GET /api/wecom/audit/status` — 存档同步状态
- `POST /api/wecom/audit/groups/sync` — 同步客户群资料

### 后台管理接口 (`/api/admin/*`)
#### 数据 CRUD
- `GET/POST /api/admin/customers` — 客户列表、创建
- `GET/PUT /api/admin/customers/{id}` — 客户详情、编辑
- `GET /api/admin/customers/{id}/messages` — 客户消息历史
- `GET/POST /api/admin/cargo` — 货源列表、创建
- `GET/POST /api/admin/drivers` — 司机列表、创建
- `GET/POST /api/admin/vehicles` — 车辆列表、创建
- `GET/POST /api/admin/matches` — 匹配列表、创建、重新派单

#### 业务功能
- `POST /api/admin/sessions/batch-commit` — 批量提交业务会话
- `GET /api/admin/followups` — 跟进待办列表
- `POST /api/admin/matches/auto-draft` — 一键生成通知草稿
- `POST /api/admin/matches/batch-send` — 批量发送匹配通知
- `POST /api/admin/matches/notice-queue` — 通知收件箱/队列管理

#### 热力图 (`/api/admin/heatmap/*`)
- `GET /api/admin/heatmap/data` — 获取热力图数据（GeoJSON + 列表格式）
- `GET /api/admin/heatmap/cargo/{cargo_id}/matches` — 某货源的所有推荐车辆
- `POST /api/admin/heatmap/cargo/{cargo_id}/confirm-match` — 确认匹配
- `POST /api/admin/heatmap/cargo/{cargo_id}/reject-all` — 关闭所有匹配
- `GET /api/admin/heatmap/statistics` — 热力图统计数据

#### 诊断与工具
- `GET /api/admin/system/project-health` — 项目体检
- `GET /api/admin/system/runtime-health` — 运行体检
- `GET /api/admin/system/map-production-config` — 地图配置诊断
- `POST /api/admin/geo/probe` — 地图接口测试
- `GET /api/admin/geo/points` — 地点坐标管理
- `POST /api/admin/message/parse-debug` — 消息解析调试
- `GET /api/admin/dictionaries` — 词库管理与查看

## 数据模型

### 核心业务模型（多对多匹配 —— Vehicle 架构）

**Customer** (客户/货主) — `app/models/customer.py`
- 企微 ID（wecom_external_userid 唯一）、名称、电话、头像、性别、标签(JSON)、常用路线(JSON)、信用等级
- 与 Message、Cargo、Driver、FollowUp、BusinessSession 关联

**Cargo** (货源) — `app/models/cargo.py`
- customer_id、装货城市/地址、卸货城市/地址、货物名称、重量、体积、车型要求、装货时间
- 状态：`collecting → pending_match → matched → completed / cancelled`
- 与 MatchRecord（一对多）关联

**Driver** (司机) — `app/models/driver.py`
- customer_id、司机名、电话、信用等级、备注
- 兼容性属性代理到最新 Vehicle（status、plate_number、truck_type、capacity_ton 等）
- 与 Vehicle（一对多）关联

**Vehicle** (车辆) — `app/models/vehicle.py` ⭐ 多对多中间实体
- driver_id、车牌号、车型、车长、载重吨数
- 当前位置(city/address)、目标位置(city/address)
- 状态：`available(可接) → on_trip(运输中) → offline(离线)`
- 与 MatchRecord（一对多）关联
- **一个司机可以拥有多辆车，每辆车独立参与匹配**

**Message** (消息) — `app/models/message.py`
- 来源(wecom_kf/wecom_audit_dm/wecom_audit_group)、发送人类型、内容、媒体ID、附件类型
- 分类(15类)、解析结果(JSON)、训练标签、审计序号、群聊ID
- 支持 attachment_transcription（语音/图片转文本）

**BusinessSession** (业务会话) — `app/models/business_session.py`
- 绑定客户、会话类型/状态、state (JSON 聚合信息)、last_message_id

**MatchRecord** (多对多匹配记录) — `app/models/match_record.py` ⭐ 核心
- `cargo_id` + `vehicle_id` = 唯一匹配记录
- 推荐信息：评分、原因、详情(JSON)
- 状态流转：`recommended → notified → (confirmed / rejected / closed_by_admin / completed)`
- 时间戳：recommended_at、notified_at、confirmed_at、closed_at

**FollowUp** (跟进) — `app/models/follow_up.py`
- 跟进类型、状态(open/closed)、标题、内容、到期时间、客户关联

**GeoPoint / GeoRoute** (地理缓存) — `app/models/geo_point.py` / `geo_route.py`
- 地点坐标缓存和驾车路线缓存，避免重复调用高德接口

**WeComAuditState / WeComGroupChat / WeComGroupMember** — 会话存档状态和群资料

**AILearningCandidate / OperationLog** — AI学习候选和操作日志

### 关键关系图

```
Customer (客户)
  ├─ 1 : N → Cargo (一个客户多个货源)
  ├─ 1 : N → Driver (一个客户-司机身份映射)
  └─ 1 : N → Message (一个客户多条消息)

Driver (司机)
  ├─ customer_id → Customer
  └─ 1 : N → Vehicle (一个司机多个车 ⭐)

Vehicle (车辆) ⭐ 匹配实体
  ├─ driver_id → Driver
  └─ 1 : N → MatchRecord (一个车可接多个货源)

Cargo (货源)
  ├─ customer_id → Customer
  └─ 1 : N → MatchRecord (一个货源可派给多个车辆)

MatchRecord (匹配) ⭐ 多对多枢纽
  ├─ cargo_id → Cargo
  ├─ vehicle_id → Vehicle
  └─ 状态转换：recommended → notified → (confirmed | rejected) → (closed_by_admin | completed)
```

## 关键业务流程

### 1. 消息入库 → 路线/车辆提取（10秒聚合）
```
企业微信回调 
  → WeComCryptoService 解密 
  → MessageIngestService 入库去重
    ├─ MessageClassifier 规则分类（15种分类器正则 + 词库）
    ├─ 本地过滤器 (FastText + 朴素贝叶斯 hybrid 策略)
    └─ AI 理解 (ContextualUnderstandingService，DeepSeek/OpenAI 兜底)
  → FieldExtractorService 提取并验证必填字段
  → 若缺字段 → FollowUp (session_missing) + 自动追问
  → BusinessSessionService.apply_message() 更新会话状态
  → 10秒聚合缓冲 → 批量创建/更新 Cargo/Vehicle
```

### 2. Cargo x Vehicle 多对多匹配 + 热力图展示
```
MatchingService.match_all():
  for cargo in Cargo(status=pending_match/collecting):
    for vehicle in Vehicle(status=available):
      score, reason, details = _score(cargo, vehicle):
        ├─ 装货地距离（80km内+24分，180km内+14分）
        ├─ 目的地匹配（同城+38分，附近+30分，顺路+26分）
        ├─ 车型/车长/载重匹配
        ├─ 时间窗口匹配（精确+10分，灵活+8分，冲突-28分）
        ├─ 客户信用风险评估
        ├─ 路线方向一致性
        └─ 绕行成本计算
      if score >= 45 (MIN_RECOMMEND_SCORE):
        upsert MatchRecord(cargo_id, vehicle_id, score, status='recommended')

热力图 API (GET /api/admin/heatmap/data):
  ├─ 待匹配货源 (Cargo.status=pending_match)
  ├─ 可用车辆 (Vehicle.status=available)
  ├─ 活跃推荐 (MatchRecord.status=recommended)
  └─ 返回 GeoJSON FeatureCollection + 列表数据
```

### 3. 确认/拒绝/关闭闭环
```
确认匹配（POST /heatmap/cargo/{id}/confirm-match）:
  → match.status = 'confirmed'
  → cargo.status = 'matched'
  → vehicle.status = 'on_trip'
  → 其他 matches → closed_by_admin (理由："其他司机已确认")

拒绝所有（POST /heatmap/cargo/{id}/reject-all）:
  → 所有非confirmed匹配 → closed_by_admin
  → cargo.status = 'pending_match' (重新匹配)
```

### 4. 定时任务（Celery Beat）
- 每 30 秒：`wecom.sync_kf_messages` — 企微客服消息定时兜底拉取
- 每 15 秒：`wecom.sync_audit_messages` — 会话存档消息拉取
- 每 300 秒：`wecom.sync_group_chats` — 客户群资料同步
- 每 300 秒：`sessions.scan_missing_auto_replies` — 兜底扫描缺字段会话并追问

## 技术栈

### 后端
- **框架**: FastAPI 0.111.0 + Uvicorn 0.30.1
- **ORM**: SQLAlchemy 2.0.31（声明式模型、轻量级 Schema 迁移）
- **任务队列**: Celery 5.4.0 + Redis 5.0.7
- **数据库**: MySQL 8.4（主库） / SQLite（本地开发）
- **缓存/消息队列**: Redis 7.2 (消息聚合缓冲、AI缓存)
- **AI**: OpenAI / DeepSeek 兼容接口（可选）+ FastText + 朴素贝叶斯本地过滤
- **地图**: 高德 Web 服务 + JS API（可选，含离线城市坐标降级）
- **加密**: cryptography（企微回调加密解密）
- **工具**: Typer CLI、httpx、pymysql

### 前端
- **框架**: Vue 3 + TypeScript
- **构建**: Vite 6
- **UI 库**: Element Plus 2.9
- **地图**: Leaflet 1.9（热力图可视化）
- **状态管理**: Pinia 2.3
- **路由**: Vue Router 4.5

### 开发与部署
- **容器化**: Docker + Docker Compose (API/Worker/Beat/MySQL/Redis)
- **数据库迁移**: Alembic + 手动 SQL 迁移（Vehicle 拆分）
- **代码质量**: Ruff 0.5+ (E/F/I/UP/B)
- **隧道**: Cloudflare Tunnel

## 运行与开发

### 快速启动（Docker）
```bash
cp .env.example .env
docker compose up --build
docker compose exec api python -m app.cli init-db
```

### 本地开发
```bash
# 后端
.venv/bin/uvicorn app.main:app --reload

# Celery Worker + Beat
.venv/bin/celery -A app.jobs.celery_app.celery_app worker --loglevel=info
.venv/bin/celery -A app.jobs.celery_app.celery_app beat --loglevel=info

# 前端
cd admin-vue && npm run dev
```

### 环境配置
关键环境变量见 `.env.example`：
- **企微参数**: `WECOM_CORP_ID`, `WECOM_KF_SECRET`, `WECOM_TOKEN`, `WECOM_ENCODING_AES_KEY`
- **地图**: `AMAP_WEB_KEY`, `AMAP_JS_KEY`, `AMAP_SECURITY_JS_CODE`
- **AI**: `AI_PROVIDER`(mock/openai/deepseek), `AI_API_KEY`, `AI_MODEL`
- **消息过滤**: `LOCAL_FILTER_ENABLED`, `LOCAL_FILTER_STRATEGY`(hybrid)
- **自动回复**: `AUTO_REPLY_MISSING_SESSION`, `AUTO_REPLY_SCAN_INTERVAL_SECONDS`

## 测试策略

- 单元测试/集成测试：`tests/` 目录下 4 个测试文件
  - `test_admin_auth.py` — Basic Auth 中间件测试
  - `test_admin_app.py` — 后台管理 API 集成测试
  - `test_business_flow.py` — 完整业务流程测试（含 mock 和 TestClient）
  - `test_wecom_audit_ingest.py` — 会话存档入库测试
- 手动测试：
  - 企微回调模拟：`curl -X POST /api/wecom/callback`
  - 消息解析调试：后台"词库管理"页面
  - 地图接口测试：后台"系统状态"页

## 编码规范

- **Python**: Ruff (line-length=100, select=E,F,I,UP,B)
- **Vue**: ESLint + Prettier（可选）
- **数据库**: 手动 SQL 迁移 + `_ensure_lightweight_schema_updates()` 自动补缺列
- **API**: Pydantic Schema 定义请求/响应，FastAPI 自动文档
- **注释**: 中文注释

## AI 使用指引

### 消息分类与理解（两层过滤 + AI 兜底）
1. **本地规则** (优先)：MessageClassifier 中的 15 种分类器，正则关键词匹配
2. **本地小模型** (可选)：FastText + 朴素贝叶斯 hybrid 策略
3. **AI 兜底** (可选)：DeepSeek/OpenAI，处理复杂上下文和省略表达

### 本地模型训练
```bash
python -m app.cli train-filter-simulated --total 10000 --valid-ratio 0.45
python -m app.cli train-filter --dataset data/your_real_train.jsonl
```

## 已知缺口与下一步

- [ ] 图片 OCR 和外部语音识别兜底
- [ ] 更复杂的 AI 理解和多轮问答诊断
- [ ] 测试覆盖（当前仅 4 个测试文件，无覆盖率报告）
- [ ] Vehicle 模型兼容性：Driver 的兼容性属性代理到最新 Vehicle，需注意多车场景
- [ ] 热力图坐标解析：当前 GeoJSON 特征坐标为 [0,0] 占位，需集成地理编码
- [ ] 生产部署文档和监控告警配置
- [ ] 权限和多租户支持

## 关键文件路径

| 文件 | 用途 |
|------|------|
| `/Users/mate/Documents/物流/app/main.py` | FastAPI 应用主入口 |
| `/Users/mate/Documents/物流/app/api/router.py` | 路由挂载 |
| `/Users/mate/Documents/物流/app/core/config.py` | 配置与环境变量 |
| `/Users/mate/Documents/物流/app/db/session.py` | ORM 初始化 + 轻量 Schema 迁移 |
| `/Users/mate/Documents/物流/app/models/vehicle.py` | ⭐ Vehicle 模型（多对多匹配实体） |
| `/Users/mate/Documents/物流/app/models/match_record.py` | ⭐ Cargo x Vehicle 匹配记录 |
| `/Users/mate/Documents/物流/app/services/matching_service.py` | ⭐ 匹配评分引擎 |
| `/Users/mate/Documents/物流/app/services/message_classifier.py` | 规则分类器（15种分类 + 词库） |
| `/Users/mate/Documents/物流/app/services/message_ingest.py` | 消息入库、去重、10秒聚合 |
| `/Users/mate/Documents/物流/app/services/business_session_service.py` | 业务会话管理 |
| `/Users/mate/Documents/物流/app/services/geo_service.py` | 地理编码 + 路线计算 |
| `/Users/mate/Documents/物流/app/api/routes/admin.py` | 后台管理 API（最大文件） |
| `/Users/mate/Documents/物流/app/api/routes/heatmap.py` | ⭐ 热力图数据 API |
| `/Users/mate/Documents/物流/app/jobs/tasks.py` | Celery 任务定义 |
| `/Users/mate/Documents/物流/app/jobs/celery_app.py` | Celery Beat 调度配置 |
| `/Users/mate/Documents/物流/admin-vue/src/main.ts` | Vue 前端主入口 |
| `/Users/mate/Documents/物流/admin-vue/src/router/index.ts` | 前端 12 条路由 |
| `/Users/mate/Documents/物流/admin-vue/src/views/HeatmapView.vue` | ⭐ 热力图页面 |
| `/Users/mate/Documents/物流/admin-vue/package.json` | 前端依赖（Leaflet 1.9） |
| `/Users/mate/Documents/物流/pyproject.toml` | Python 依赖声明 |
| `/Users/mate/Documents/物流/migrations/001_create_vehicle_table.sql` | ⭐ Vehicle 迁移（MySQL） |
| `/Users/mate/Documents/物流/migrations/001_create_vehicle_table_sqlite.sql` | ⭐ Vehicle 迁移（SQLite） |
| `/Users/mate/Documents/物流/docker-compose.yml` | 开发环境编排 |
| `/Users/mate/Documents/物流/.env.example` | 环境变量示例 |

---

**扫描完成于 2026-07-01 18:51:18 · 阶段 B（模块优先扫描）+ 阶段 C（热力图/Vehicle 深度补捞）已完成 · 下次建议补扫：admin.py 完整 API 列表、前端页面组件细节、geo_service 与高德 API 交互实现**
