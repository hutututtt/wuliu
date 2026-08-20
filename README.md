# 物流企微后台

这是一个面向物流客服、调度和运营的企业微信后台系统。后端基于 FastAPI、SQLAlchemy、Celery 和 Redis，前端是 Vue 3 + Element Plus 的管理台。项目的核心目标是把企业微信客服/会话存档消息转成结构化的货源、车源、业务会话和匹配推荐，并在后台完成补资料、通知、跟进、地图调度和系统诊断。

## 核心能力

- 企业微信客服回调验签、解密、消息同步、客户资料补全和客服消息发送。
- 企业微信会话内容存档样例导入；配置真实 SDK 后可拉取并解密会话存档文本消息，媒体下载仍是占位实现。
- 客户、消息、货源、司机/车源兼容字段、业务会话、匹配记录、跟进任务和操作日志管理；当前后台没有独立车辆 CRUD，车辆数据主要随司机最新车辆记录维护。
- 物流消息解析：规则解析为主，可选 DeepSeek 或 OpenAI Chat Completions 做上下文补全；本地 Naive Bayes + 可选 FastText 主要在 AI 补全前甄别非业务消息，降低把闲聊误送 AI 的概率；未安装 FastText 或缺少 `.bin` 模型时自动退回 Naive Bayes；解析出的城市、车型、货物和站点会按保守规则补充到本地词库，另有少量高频短句模式会沉淀到 `data/learned_patterns.json`。
- 业务会话流转：收集货源/车源字段，生成缺字段追问、已收齐跟进，人工或批量提交为业务单；同一客户多票待补资料会合并为编号列表追问，后续补资料会优先回写当前会话绑定的货源或车辆，避免串到同客户另一票；若客服已人工回复，或在本轮自动追问前已明确人工追问同一批缺字段，且客户没有新消息，后续扫描会跳过本轮自动追问，避免重复打扰；自动扫描和跟进页手动发送都会在企微发送前抢占数据库发送锁，避免多 worker 或重复点击导致同一会话追问重复外发；跟进页手动发送成功后也会记录已发送历史，供后续扫描按会话标记 24 小时挡重；多票同客户时，人工追问会按完整线路、唯一线路片段、货物、车牌等会话身份只跳过对应会话，其他仍缺资料的会话继续自动追问。
- 货车匹配：匹配记录绑定具体 `vehicle_id`，按装卸地、顺路程度、绕行成本、车型车长、载重、时间窗和客户信用等因素打分；明显车型、车长、载重不满足，以及货主和司机来自同一客户时会硬拦截并计入 `skipped`，车辆下线或推荐质量变差时会关闭旧的 `recommended`/`quoted` 推荐。报价和毛利用于司机报价后的财务同步、筛选、导出和仪表盘展示，不直接作为匹配评分项。
- 匹配调度建议：每条匹配会生成资料完整度、地图质量、下一步动作和风险/下一步建议；资料完整度会按当前货源/车辆实时重算，不依赖旧匹配详情缓存；只有城市或只有详细地址也可计入装卸地/当前位置完整度；缺业务资料时进入 `complete_info`，并生成可复制给货主或司机的追问话术；已有通知草稿进入 `send_notice`，缺坐标、通知失败、通知条件阻塞、一侧已触达但另一侧通知阻塞、已通知待回复、时间冲突等动作会按优先级提示调度处理。
- 匹配通知：为货主和司机生成通知草稿，支持在后台企微发送或人工标记已发送；自动生成通知草稿只处理当前动作建议为 `notify_now` 的高质量匹配，手动草稿接口仍允许运营在通过资料/通知条件校验后覆盖推进；发送失败会保留错误信息、进入失败队列/仪表盘/告警，并生成待人工处理跟进；因业务资料不全导致通知受限时，生成草稿、直接发送旧草稿或人工标记已通知失败都会同步生成通知阻塞待办，内容带上缺失字段和建议追问，并生成匹配级补资料草稿；跟进页发送匹配补资料草稿前会复核当前匹配和缺字段，发送成功后会建立绑定到具体货源/车辆的业务会话锚点，后续客户补资料会精确回写对应对象，资料收齐后立即关闭对应通知阻塞和补资料草稿；同一匹配同一侧如果因多次刷新残留了多个打开的补资料草稿，会保留最新草稿并自动关闭旧重复项。
- 地理能力：内置部分城市坐标；配置高德 Web Key 后可解析详细地址、缓存路线、计算驾驶距离。
- 调度辅助：自动推进就绪会话、重跑匹配、生成通知草稿、生成缺字段追问草稿，并执行货源/车源/匹配去重。
- 消息治理：后端支持附件队列、媒体预览、识别文本补录和重算；语音识别结果会入库，图片消息可使用企微 payload 内已有 OCR 文本，配置 AI 后可对图片媒体做 OCR；支持训练标注、自动预标注、训练集导出、真实/模拟样本训练和批量重算。
- 运维诊断：项目体检、运行依赖检查、告警、地图配置检查、操作日志和 CSV 导出。
- Vue 后台页面：首页、词库、客户、消息、会话、货源、车源、匹配、地图、跟进、系统状态；另保留热力图实验路由。

## 技术栈

- Python 3.11+
- FastAPI / Uvicorn
- SQLAlchemy 2.x
- SQLite 或 MySQL
- Redis
- Celery
- Node.js 22（`admin-vue/.nvmrc` 当前写为 `22`）
- Vue 3 / TypeScript / Vite / Pinia / Vue Router
- Element Plus / Leaflet + OpenStreetMap / 高德 JS API
- @antv/g2plot 首页运营图表
- Sass/SCSS 样式编译；fastText 本地过滤模型；可配置：高德地图、DeepSeek 或 OpenAI Chat Completions、企业微信会话存档 C SDK

## 目录结构

```text
app/
  main.py                 FastAPI 应用入口，挂载 API 和构建后的 Vue 静态文件
  api/routes/             管理端、企微、会话存档、热力图等接口
    admin.py/admin_*.py    管理端主接口，以及模型、读模型转换、通知、跟进、统计和 CSV/日志 helper
    wecom_errors.py        企微客服发送失败错误友好化映射，供后台回复和自动追问复用
  core/                   配置、Redis、后台 Basic Auth
  db/                     SQLAlchemy engine/session/init_db
  models/                 数据库模型
  schemas/                Pydantic 入参/出参模型
  services/               消息解析、同步、匹配、地理、自动回复等业务服务
  jobs/                   Celery app 和定时任务
  cli.py                  数据库初始化、本地过滤模型训练等命令
admin-vue/                Vue 管理后台源码
  src/router/             Vue Router，挂载在 /admin-vue/
  src/views/              首页、词库、客户、消息、会话、货源、车源、匹配、地图、跟进、系统和热力图页面
  src/api/                HTTP 客户端和业务/调度/工作流/系统/词库/热力图接口封装
  src/stores/             Pinia 状态管理
  src/utils/              日期、表单值、跟进话术等前端工具函数
data/                     本地 SQLite、词库、模型、样例、评测集和运行状态文件
migrations/               Driver/Vehicle 拆分相关 SQL 迁移脚本
tests/                    单元测试和业务流测试
static/admin-vue/         已提交的前端构建产物，后端用 /admin-vue 提供访问
static/vendor/            旧版静态资源依赖，当前 Vue 后台主要使用 Element Plus
cloudflared/              Cloudflare Tunnel 配置示例，把公网域名转发到本地 8000
sdk/                      本地可选的企业微信会话存档 SDK 目录，默认被 .gitignore 忽略
logs/                     本地进程日志目录，默认被 .gitignore 忽略
uv.lock                   uv 依赖锁定文件
```

## 运行方式

### 1. 准备环境

```bash
cp .env.example .env
```

本地开发默认使用 `sqlite:///./data/app.db`。首次启动时，如果 `APP_ENV=local`，后端会自动建表并做部分轻量 schema 补丁。

全新 clone 后，安全的最短启动流程是：

```bash
cp .env.example .env
uv sync --no-install-project --dev
nvm use 22
./scripts/start.sh
```

启动脚本会使用 `admin-vue/package-lock.json` 自动执行 `npm ci`。如果只启动后端，仍需先完成 Python 依赖安装；如果要使用消息聚合、企微同步和自动追问，还需运行 Redis、Celery worker 和 beat。

FastText 是可选能力，默认安装不需要 C++ 编译环境。项目会使用仓库内的 `data/message_filter_model.json` 运行 Naive Bayes；需要训练或加载 FastText 模型时，再执行：

```bash
uv sync --no-install-project --dev --extra fasttext
```

如果明确不使用 FastText，可在 `.env` 设置 `LOCAL_FILTER_STRATEGY=naive_bayes`；不设置时默认的 `hybrid` 也会自动降级。

本地开发也可以直接使用一键脚本启动/关闭后端和前端：

```bash
./scripts/start.sh
./scripts/stop.sh
```

脚本默认启动后端 `http://127.0.0.1:8000` 和前端管理端 `http://127.0.0.1:5173/admin-vue/`，运行日志写入 `logs/backend.log`、`logs/frontend.log`，进程 PID 写入 `.run/`。

公网访问后台时必须设置：

```env
ADMIN_USERNAME=admin
ADMIN_PASSWORD=your-strong-password
PUBLIC_BASE_URL=https://your-domain.example
```

未设置 `ADMIN_PASSWORD` 时，本地 `127.0.0.1`/`localhost` 可访问后台；公网主机访问 `/admin`、`/api/admin/*`、`/api/wecom/*` 会返回 503。企业微信回调 `/api/wecom/callback` 保持公开。当前认证中间件保护的是 `/admin` 和 API 前缀，`/admin-vue` 是构建后的静态 SPA 壳；生产入口建议统一走 `/admin`，或在反向代理层一起保护 `/admin-vue`。

### 2. 安装后端依赖

推荐使用 uv 创建虚拟环境并安装依赖，但暂时不要安装项目包本身：

```bash
uv sync --no-install-project --dev
```

原因是当前仓库采用平铺目录结构，`pyproject.toml` 尚未显式声明 setuptools 的包发现范围；在完整工作区里直接 `pip install -e .`、`pip install .` 或默认安装项目包时，setuptools 会扫描到 `app`、`sdk`、`logs`、`data`、`static`、`migrations`、`cloudflared` 等多个顶层目录并失败。

### 3. 启动后端

```bash
uv run --no-sync uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

访问：

- 后台入口：`http://127.0.0.1:8000/admin`
- 健康检查：`http://127.0.0.1:8000/health`
- OpenAPI：`http://127.0.0.1:8000/docs`

### 4. 启动任务进程

Redis 默认地址是 `redis://localhost:6379`。需要企业微信同步、自动追问扫描、聚合消息等后台任务时启动：

```bash
uv run --no-sync celery -A app.jobs.celery_app.celery_app worker --loglevel=info
uv run --no-sync celery -A app.jobs.celery_app.celery_app beat --loglevel=info
```

### 5. 启动或构建前端

开发模式：

```bash
cd admin-vue
nvm use 22
npm ci
npm run dev
```

开发服务器默认监听 `http://127.0.0.1:5173`，Vite 会把 `/api` 代理到 `http://127.0.0.1:8000`。已有 `package-lock.json`，CI 或干净环境也可以用 `npm ci` 代替 `npm install`。

构建到后端静态目录：

```bash
cd admin-vue
nvm use 22
npm run build
```

构建产物输出到已提交的 `static/admin-vue`，后端通过 `/admin-vue` 提供 SPA。修改前端源码后需要重新执行 `npm run build` 并提交更新后的构建产物。

本地只预览前端构建结果时可运行：

```bash
cd admin-vue
nvm use 22
npm run preview
```

生产或完整联调仍建议通过后端的 `/admin` 或 `/admin-vue` 入口访问，这样静态资源和 `/api` 都走同一个 FastAPI 服务。

### 6. Docker Compose 状态

仓库包含 `docker-compose.yml`，目标是启动 api、worker、beat、MySQL 和 Redis。当前 Compose 服务使用源码挂载并让 API 以 `--reload` 运行，更适合本地开发或完整联调，不是可直接照搬的生产镜像部署模板：

```bash
docker compose up --build
```

如果使用 Compose 的 MySQL，需要在 `.env` 中把 `DATABASE_URL` 配成类似：

```env
DATABASE_URL=mysql+pymysql://logistics:logistics@mysql:3306/logistics?charset=utf8mb4
```

Compose 容器内不要继续使用本机 `localhost` 访问 Redis，建议同时改成：

```env
REDIS_URL=redis://redis:6379/0
CELERY_BROKER_URL=redis://redis:6379/1
CELERY_RESULT_BACKEND=redis://redis:6379/2
```

注意：Compose 的 build context 是仓库根目录；当前 `Dockerfile` 的镜像层只复制 `pyproject.toml`、`README.md` 和 `app/` 后执行 `pip install .`，因此镜像层不会复现完整工作区的多顶层目录包发现错误；但仓库当前没有 `.dockerignore`，执行 `docker compose build` 时仍可能把 `.env`、`.venv`、`node_modules`、本地数据库和日志等发送给 Docker daemon，生产化前建议补上忽略规则。FastText 已改为可选依赖，只有显式安装 `fasttext` extra 时才需要 `gcc`/`g++`/`make` 等编译工具。即使依赖构建通过，镜像也没有复制 `data/`、`static/`、`migrations/`、`sdk/` 或前端构建产物。由于 `app/main.py` 启动时会挂载 `static/` 和 `static/admin-vue/assets`，单独运行这个镜像可能因静态目录缺失而启动失败。Compose 通过 `.:/app` 挂载完整工作区，可补齐运行文件；但生产镜像仍建议显式复制静态目录、数据词库/模型和可选会话存档 SDK，或调整后端静态挂载逻辑。

## 主要环境变量

| 变量 | 说明 |
| --- | --- |
| `APP_NAME` / `APP_ENV` | 应用名称；`APP_ENV=local` 时启动自动建表 |
| `APP_DEBUG` / `SECRET_KEY` / `PUBLIC_BASE_URL` | 调试开关、安全密钥和公网回调域名 |
| `DATABASE_URL` | SQLite 或 MySQL 连接串 |
| `REDIS_URL` | 运行缓存和游标 |
| `CELERY_BROKER_URL` / `CELERY_RESULT_BACKEND` | Celery Redis 队列 |
| `WECOM_SYNC_INTERVAL_SECONDS` | 企业微信客服消息定时同步间隔 |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` | 后台 Basic Auth |
| `WECOM_CORP_ID` / `WECOM_KF_SECRET` | 企业微信企业 ID 和客服 Secret |
| `WECOM_TOKEN` / `WECOM_ENCODING_AES_KEY` | 企业微信回调验签与解密 |
| `WECOM_KF_LINK` | 客服链接，仅作为配置展示 |
| `WECOM_CONTACT_SECRET` | 同步外部联系人和客户群 |
| `WECOM_AUDIT_ENABLED` / `WECOM_AUDIT_SECRET` | 是否启用真实会话内容存档 SDK，以及会话存档 Secret |
| `WECOM_AUDIT_PRIVATE_KEY_PATH` / `WECOM_AUDIT_PUBLIC_KEY_VERSION` | 会话存档私钥路径和公钥版本；公钥版本当前用于配置状态展示，真实解密调用主要依赖私钥、SDK 和企微返回的加密字段 |
| `WECOM_AUDIT_SDK_PATH` / `WECOM_AUDIT_SAMPLE_PATH` | 会话存档 C SDK 路径；本地样例 JSON 路径。样例路径存在时优先走样例模式，真实 SDK 联调时需要清空该路径或移走样例文件 |
| `WECOM_AUDIT_SYNC_INTERVAL_SECONDS` / `WECOM_GROUP_SYNC_INTERVAL_SECONDS` | 会话存档和客户群同步间隔 |
| `AMAP_WEB_KEY` | 后端高德地理编码和驾车路线 |
| `AMAP_JS_KEY` / `AMAP_SECURITY_JS_CODE` | 前端地图调度页的高德 JS API 配置 |
| `AI_PROVIDER` | `mock`/`none` 不联网；`deepseek` 使用 DeepSeek；其它非空值按 OpenAI Chat Completions 请求 |
| `AI_API_KEY` / `AI_MODEL` / `AI_MAX_TOKENS` | AI 解析和图片媒体 OCR 模型配置 |
| `AI_CACHE_ENABLED` / `AI_CACHE_TTL_SECONDS` / `AI_CACHE_PATH` | AI 解析缓存开关、TTL 和本地缓存文件 |
| `LOCAL_FILTER_ENABLED` / `LOCAL_FILTER_STRATEGY` | 本地业务消息过滤开关和策略，默认 `hybrid` |
| `LOCAL_FILTER_MODEL_PATH` / `LOCAL_FILTER_FASTTEXT_MODEL_PATH` | Naive Bayes 和 FastText 模型文件路径 |
| `LOCAL_FILTER_FASTTEXT_CONFIDENCE` / `LOCAL_FILTER_MIN_CONFIDENCE` | 本地过滤置信度阈值 |
| `AUTO_REPLY_MISSING_SESSION` / `AUTO_REPLY_SCAN_INTERVAL_SECONDS` | 是否自动向客户发送缺字段追问及扫描间隔 |
| `AUTO_REPLY_SERVICE_WINDOW` / `AUTO_REPLY_SERVICE_TIMEZONE` | 自动追问可发送时段和时区；空值不限制，例如 `09:00-21:00`；自动追问运行时读取 `.env`，兼容 `export KEY=value`、引号和行尾注释 |

## 业务链路

1. 企业微信回调进入 `/api/wecom/callback`，系统验签解密。
2. 客服消息事件会写入最新事件状态，并尝试通过 Celery 任务和 FastAPI 后台任务触发 `wecom.sync_kf_messages`。
3. `WeComKfSyncService` 调用企业微信 `kf/sync_msg` 拉取消息，写入 `messages`；同步 cursor 存在 Redis，回调事件 token 只在短时间窗口内使用，token 过期时需要等客户新消息再次触发。
4. `MessageIngestService` 创建或更新客户，提取文本、语音识别结果和图片 payload 内已有 OCR 文本；后台附件转写接口可在配置 AI 后下载图片媒体再做 OCR。
5. `ContextualUnderstandingService` 先查学习到的短句模式，再用规则解析；能识别批量路线、引用上一轮会话的短消息；必要时用 AI 补全，AI 结果会缓存。本地过滤器不是所有消息的前置总闸，而是在规则结果不够明确、准备调用 AI 且规则未判成货源/车源时，用来拦截明显非业务内容。规则或 AI 解析得到的城市、车型、货物和站点会经 `_learn_dictionary_words` 保守追加到本地词库，其中城市会过滤“全国”、附近/周边、多候选写法以及厂区/公司等疑似站点名称。`AILearningService` 另外会把少量稳定短句合并到 `data/learned_patterns.json`，当前主要是“某地这边有车”“还是去/到某地”“改到某地”这类模式。
6. 业务消息进入 `BusinessSessionService`，更新货源或车源会话状态。多路线/多条业务的复合消息会保留为一条原始 `messages` 记录，通过 `parsed_result.batch_items` 落多条货源或车源，不再拆出 `::segment::` 子消息。司机报价会优先绑定该司机最近已发送或人工标记已通知、且带内容指纹时仍与当前货源/车辆/报价文案一致的匹配；如果报价文本里带线路、货物、车牌、车型车长等身份片段，会先按这些片段绑定对应匹配，避免多票通知时串到最新通知；价格抽取会跳过车牌号和手机号，避免把车牌尾号误当报价；没有已触达通知线索时仍回退到最新活跃匹配，但不会回退到已有过期送达通知的旧匹配。司机带线路报价即使被规则初步识别成货源，报价绑定成功后也不会继续误建货源会话。客户回复确认、拒绝、完成、取消时，会回写确认/拒绝/完成/运输变更状态；确认和拒绝只处理已经真实送达或人工标记已通知且当前文案未过期的一侧，如果回复里带线路、货物、车牌、车型车长等身份片段，会先按这些片段绑定对应匹配，未明确命中时再按该客户侧通知送达时间绑定，避免旧匹配后来被系统更新后抢走新通知的回复，也避免多票通知时“某条确认/接不了”串到最新通知；完成和取消只处理已确认运输，同一客户存在多条已确认运输时，也会优先按回复里的身份片段绑定对应匹配，避免“某条已送达/取消”串到另一条更新更晚的运输。司机取消未确认的推荐/报价候选时，如果同一司机有多条打开候选且消息里能用线路、货物、车牌、车型车长等身份片段唯一命中匹配，只会关闭该匹配并下线绑定车辆；无法唯一命中时才回退到司机级取消，若命中的是带指纹但已过期的旧通知，则不会把这次拒绝/取消继续当成该旧匹配的回复。双方都确认后会把匹配置为 `confirmed`、货源置为 `matched`、车辆置为 `on_trip`，并关闭冲突推荐。
7. 会话完整后可在后台提交为货源 `cargo`，或提交为司机 `driver` 并同步创建/更新其 `vehicles` 车源记录，随后自动运行匹配。
8. `MatchingService` 只用可用车辆生成或更新推荐；匹配、通知和调度地图都以绑定车辆为准，而不是以司机兼容字段为准。常见车型同义写法会先归一化，例如 `厢车`/`箱货`、`高栏`/`高栏车`、`平板`/`板车`；泛称 `货车`/`车辆` 只当未知条件处理。明显车型、车长或载重不满足时不会生成推荐，同一客户名下的货源和车源也会硬拦截，避免把客户自己的两条信息误配并触发双边通知；已有 `recommended`/`quoted` 推荐会关闭为 `superseded`。所有进入 `superseded` 的旧匹配会同步关闭该匹配绑定的确认、运输变更、通知受限和发送失败待办，避免调度继续处理已失效推荐。后续车辆重新可用或车型、车长、载重等资料修正后，同一货源和车辆组合会复用原匹配记录重新激活为 `recommended`，保留通知等历史审计，避免恢复后的好车被旧关闭记录永久挡住；这个自动恢复只针对系统因推荐拦截、推荐失效、车辆不可用或通知前复核失效而关闭的 `superseded` 记录，即使货源仍停在 `matched` 也会被重跑匹配扫描到，客户/司机拒绝、运营人工关闭、确认冲突、取消、人工改派和去重关闭不会被自动复活。匹配详情会写入 `business_completeness`，管理端摘要和通知前校验会进一步按当前货源/车辆实时重算完整度，再生成 `action`、`dispatch_advice`、地图质量、待补字段和 `reply_prompts` 追问建议；低坐标质量优先提示补坐标，通知失败优先处理失败，一侧已触达而另一侧仍有当前可发送的通知草稿时继续进入发通知，若一侧已触达但另一侧仍未生成通知会提示补发通知，若缺企微身份、业务资料或发送条件导致通知阻塞，会进入 `notice_blocked` 提示先补通知条件，已触达一侧时会特别提示补齐另一侧；两侧都无待发/未生成/阻塞通知且已有触达记录后才进入等回复，真正时间冲突或司机过早到车进入确认时间；若没有已触达通知和更高优先级风险，业务字段缺失会先进入 `complete_info`，避免旧通知草稿掩盖当前资料缺口。手动重跑匹配会重新评估待匹配货源，以及仍挂着活跃推荐或可恢复系统失效推荐的 `matched` 货源；如果车辆下线、推荐低于阈值或硬条件不满足，旧推荐会失效，且无其他活跃匹配的货源会回到 `pending_match`。已确认的 `confirmed` 匹配不会被自动关闭，且会进入推进成交动作，不再生成通知受限或匹配补资料草稿，也不会继续出现在通知队列、通知导出或自动/手动通知推进入口；确认前残留的通知受限、发送失败和匹配级补资料草稿会自动关闭，只保留装车/承运成交跟进。
9. 后台可草拟通知、发送企微消息、确认、拒绝、完成或改派；`/match-notices/auto-draft` 和 `/dispatch/auto-advance` 中的通知草稿环节只挑选当前动作建议为 `notify_now` 的匹配，避免把 `quote_first`、`complete_info`、`fill_geo`、`manual_review`、`notice_blocked` 等仍需人工处理的候选自动推到通知队列；自动草稿入口也会跳过已经有草稿、已企微发送或已人工触达的通知侧，避免覆盖人工已通知记录。手动草稿接口 `/match-notices/draft` 不按 `notify_now` 拦截，用于运营复核后的覆盖推进，但发送企微或人工标记已通知前仍会按当前货源、车辆和报价重新生成文案，并重算当前匹配分、硬拦截条件和推荐阈值。若车型、车长、载重、同客户自匹配或低分等条件导致旧推荐失效，会先把匹配关闭为 `superseded`、保留原通知审计并阻止发送，避免资料变化后继续推进旧草稿。草稿已过期时先刷新再继续，避免资料变化后仍保留旧通知内容。发送企微失败会把草稿保留为可重试状态，记录 `last_error`/`last_error_code`/`last_failed_at`，通知队列、失败筛选、仪表盘、项目体检、告警和 CSV 导出按 `failed` 展示，内部草稿仍可重试；企微业务错误和 HTTP 请求失败都会生成发送失败待办，连续多条匹配通知失败时会按具体匹配和通知侧分别保留，并可通过人工标记已通知来精确关闭对应待办。普通客服回复成功只关闭普通回复失败待办，不会误关同客户其他匹配通知失败。通知队列会先展开全部活跃匹配的货主/司机通知项，再筛选状态并应用数量限制，失败项默认排在队列前面，避免较早的失败通知被最新普通草稿挤掉；通知队列、匹配列表 `notice` 筛选、仪表盘、匹配卡片和 CSV 导出都会按当前发送条件重算展示状态，旧草稿对应侧如果因业务资料或企微身份变缺，会显示为 `blocked` 而不是继续算作 `drafted`，带内容指纹的旧已发送通知如果因货源、车辆或报价变化导致当前文案不同，会保留历史审计但不再算当前触达，进入“刷新通知/补发通知”而不是误进入等回复；未带指纹的历史人工通知仍按兼容口径保留已触达。历史 `manual_sent` 状态也会按已触达处理，`status=sent` 队列筛选会兼容返回，Vue 匹配页显示为“人工已通知”且不纳入批量生成草稿。匹配列表和匹配导出的整体 `notice=sent` 只表示货主、司机两侧都已触达；如果只有一侧已发送或人工已通知，整体状态会显示为 `partial_sent`/“部分已通知”，并继续进入补发通知或补通知条件动作。人工标记可用于电话或私微已触达的场景，但仍会校验货源/车源业务资料是否收齐，避免把缺关键字段或当前推荐已失效的半成品匹配推进成已通知。通知阻塞待办如果是业务资料缺失导致，会写入“建议追问”和“缺失字段”，同时生成 `auto_reply` 类型的匹配级补资料草稿；这个同步不仅发生在生成草稿时，直接发送旧草稿失败或人工标记已通知失败时也会立即补齐待办和草稿；如果同一匹配同一侧已经残留多条打开的补资料草稿，刷新时只保留最新一条，其它重复草稿会自动关闭。跟进页一键发送匹配补资料草稿前会重新复核匹配是否仍活跃、资料是否仍缺失、话术是否已过期；若资料已补齐或该侧不再需要追问，会关闭过期草稿并阻止发送，若仍缺资料则先刷新阻塞待办和建议话术再发送。发送成功后会种下绑定到该匹配货源或车辆的 `BusinessSession`，客户后续补字段即使被识别成新的货源/车源消息，也会优先回写这个绑定对象；货主侧和司机侧资料补齐后，会立即关闭对应 `notice_blocked` 和 `match:{id}:{target}:missing_reply_draft` 待办，避免客服继续追问已补字段。资料补齐后，即使仍因企微身份缺失等通知条件阻塞，也会关闭旧的补资料追问草稿；如果是企微身份缺失，则只提示先补通知条件，不生成追问草稿。当前 Vue 匹配页露出筛选、重跑匹配、当前匹配生成通知草稿、通知队列、企微发送/失败重试、人工标记已通知、导出、下一步动作、资料完整度进度、缺资料追问话术复制、地图质量、风险和下一步建议；改派能力以管理 API 为准。
10. 跟进任务记录资料缺失、自动追问失败、匹配确认、运输变更等需要人工处理的事项。

定时任务由 Celery Beat 配置：

- `wecom.sync_kf_messages`：按 `WECOM_SYNC_INTERVAL_SECONDS` 同步企微客服消息。
- `wecom.sync_audit_messages`：按 `WECOM_AUDIT_SYNC_INTERVAL_SECONDS` 同步会话存档消息。
- `wecom.sync_group_chats`：按 `WECOM_GROUP_SYNC_INTERVAL_SECONDS` 同步客户群资料。
- `sessions.scan_missing_auto_replies`：按 `AUTO_REPLY_SCAN_INTERVAL_SECONDS` 扫描并处理缺字段自动追问。

消息聚合任务 `messages.aggregate_customer` 也是 Celery 任务，但不是 Beat 定时任务；它由消息入库流程按客户触发，默认使用 Redis 缓冲 10 秒内的多条客户消息，再合并做一次上下文解析；如果窗口内又来了新消息，旧聚合任务会标记为 `postponed`。这个聚合能力依赖 Redis 和 Celery，二者不可用时会记录日志并跳过聚合兜底，但单条消息仍会按入库时的解析结果创建或更新会话。聚合后的货源/车源/更新/混合消息会返回 `applied` 并尝试触发本次消息生成或更新的未完整会话缺字段自动追问；更新消息会先使用当前会话里的 `_cargo_id`/`_vehicle_id` 找到已绑定货源或车辆，找不到时才按会话字段匹配和最新实体回退，避免多票或多车补资料写错对象；匹配补资料草稿一键发送后也会建立这种绑定会话，即使后续客户补充被识别成 `cargo` 或 `driver` 新业务消息，也会优先写回对应匹配的货源或车辆，而不是串到同客户最新另一票。如果一条批量业务消息落出多票未完整会话，会合并成一条追问发送，追问文案会带上已知线路、货物或车辆上下文。同一客户存在多条未完成会话时，会按会话 ID 稳定排序，生成“这几条信息还差点资料”开头的编号列表，并为每条会话写入“会话 + 缺字段组合”级去重标记；如果某票补了一部分资料但仍缺剩余字段，会继续追问剩余字段，不会被上一轮会话级追问永久挡住。后台生成的缺字段追问草稿也会按客户合并成编号列表，并随会话状态同步刷新，客户补过的字段不会继续出现在待发送草稿里；如果刷新命中同一客户多个重叠的打开草稿，会合并保留所有仍在收集且仍缺字段的会话，避免只刷新其中一票时漏掉其它历史草稿里的有效会话；如果先前已经分别生成过单票或局部合并草稿，后续合并成多票草稿时会自动关闭被合并的旧草稿，避免客服看到重复待办；会话、匹配和失败标记在数据库查询时按字面量匹配，避免下划线等 SQL 通配符把无关待办误复用或误关闭。自动追问发送失败后的人工待办也会刷新“建议人工发送”内容，单会话和多票合并待办都会移除已补字段；如果存在多条重叠的打开失败待办，刷新或补齐其中一票时会先合并所有仍有效的会话并关闭旧待办，避免另一条历史失败待办里的会话被漏掉；某票资料补齐后会从合并待办里移除，避免客服继续追问已补字段；失败待办和后台草稿只复用仍打开的待办，不会把已发送、已跳过等历史记录重新改成待处理。匹配通知被业务资料阻塞而生成的补资料追问草稿，可在跟进页一键发送；发送前会按会话/匹配标记抢占 `auto_reply_locks`，已有发送中的同标记请求会返回 `sending` 或 409，不调用企微；锁过期后可由下一轮扫描或手动发送重新接管，成功或失败都会释放锁。发送成功只完成追问待办，不会把正式匹配通知误标为已送达，并会关闭同一会话或同一匹配侧已经被本次发送完全覆盖的重复自动追问草稿；还包含其它未发送会话的合并草稿会刷新为只保留剩余有效会话，如果剩余会话已不存在或已补齐则自动关闭；发送成功会额外写入 `自动追问已发送` 历史，普通会话草稿按会话标记供定时扫描 24 小时挡重，多票合并草稿只有整组标记都命中时才复用既有历史，避免只因其中一票有历史就漏记其它票；发送失败会按 `match_id` 和货主/司机侧精确生成失败待办；缺企微客户 ID 或客服账号时也会保留原追问草稿并生成可处理的失败待办，普通会话待办不带匹配失败标记，匹配补资料草稿会带 `match:{id}:{target}:reply_failed` 便于后续精确关闭；一键发送和复制话术都只截取 `建议发送`/`建议人工发送` 后的客户话术，遇到缺失字段、来源、会话/匹配/失败标记等内部元数据行会停止，避免把系统标记发给客户。定时扫描任务有 30 秒静默期，最新客户消息太近时会返回 `waiting_recent_message`，避免刚收到半句话就追问；配置 `AUTO_REPLY_SERVICE_WINDOW` 后，服务时段外会返回 `waiting_service_window` 并等下一轮扫描进入窗口后再发送，避免深夜自动打扰客户；如果扫描发现仍标记为收集中的会话其实已经资料完整，会把会话自愈推进到待落单，关闭旧缺资料/自动追问待办并创建待落单跟进；同一客户本轮还有其它会话继续缺资料或发送失败时，也会先提交这类完整会话的自愈结果。自动追问会用会话、缺字段组合和兼容旧格式的标记在 24 小时窗口内去重；有明确线路、货物或车辆身份的相同内容也会按 24 小时窗口挡重，但完全没有身份字段的泛化缺资料文案不会只因为内容一样就跨会话去重，避免客户连续发来不同新线索时漏追问；这类泛化追问若发送失败，人工待办也按会话标记分别复用或关闭，不会被相同文案串到另一票。如果其中某票 24 小时内已单独追问过，会跳过这票，只追问剩余会话。若客服已人工回复，或在本轮自动追问前已经明确追问同一批缺字段，且客户没有更新消息，扫描会返回 `staff_replied` 并写入已跳过记录，不再发送旧追问；普通人工回复不会误挡自动追问，客户后续补充新消息后也允许新一轮追问；同一客户多票待补且客服只追问了其中一票时，会用完整线路、当前客户待补会话里唯一出现的起终点片段、货物、车牌、车长、车型等身份判断只跳过对应会话；同线路多票会优先要求命中货物或车辆特征，单字货名如“煤”“砂”也可作为区分片段，若“煤”和“煤炭”这类长短片段同时出现，会按人工文本中最长的会话身份片段归属，避免短词被长词包含后误跳过另一票，剩余会话仍会继续自动追问。若因企微客户身份缺失等原因发送失败，会生成 `auto_reply` 跟进任务；身份补齐后可重新发送，成功后会关闭旧的自动追问待办，`自动追问已跳过` 记录不会永久阻塞后续重试。

## 后台页面

Vue Router 当前挂载在 `/admin-vue/` 下，页面路径包括 `/`、`/dictionaries`、`/customers`、`/messages`、`/sessions`、`/cargo`、`/drivers`、`/matches`、`/map`、`/followups`、`/system`，另有实验页 `/heatmap`。

- 首页概览：运营驾驶舱、待处理入口、KPI、通知队列、热门线路、业务漏斗和待办跟进。
- 词库管理：城市、车型、货物词库；消息解析调试。
- 客户管理：客户资料、企微来源、待回复状态和最近消息；后端另提供客户摘要接口，当前 Vue 客户页未单独露出摘要面板。
- 消息管理：消息列表、附件待识别统计、训练状态、训练标注、重算、客服回复；当前 Vue 消息页没有完整露出附件列表、媒体预览、识别文本补录、启动训练、训练集导出和自动预标注入口，这些能力主要以管理 API/接口封装为准。
- 会话中心：业务会话完整度、追问草稿、批量落单。
- 货源管理：货源列表、创建、修改、导出。
- 车源管理：通过司机列表维护司机及其最新车辆兼容字段，支持创建、修改、导出；当前没有独立 `/vehicles` CRUD 管理页或管理 API。
- 匹配调度：匹配记录、推荐理由、下一步动作、资料完整度、缺资料追问话术、地图质量、调度风险/建议、通知草稿、通知队列、企微发送/失败重试、人工标记已发送、失败筛选和导出；Vue 顶部“生成通知草稿”走手动 `/match-notices/draft` 路径，不等同于后端 `/match-notices/auto-draft`；后端管理接口另支持确认、拒绝、完成和改派，改派时按匹配绑定的车辆释放原车并重跑该货源匹配，当前 Vue 主匹配页主要露出通知推进和筛选导出能力。手动重跑匹配会显示新增、更新和跳过数量。
- 地图调度：货源/车辆/匹配点线、地理配置和路线状态；匹配连线按绑定车辆定位。页面使用高德 JS SDK 渲染地图，未配置 `AMAP_JS_KEY` 时会显示降级提示，但仍可查看调度点、匹配连线和坐标列表。
- 热力图匹配：`/admin-vue/heatmap` 保留实验路由，使用 Leaflet/OpenStreetMap 展示货源、车辆列表和基础统计，并提供独立的确认匹配、拒绝全部接口；当前不在左侧默认菜单中，页面统计主要来自 `/api/admin/heatmap/data`，且后端 GeoJSON 坐标仍是 `[0, 0]` 占位，不是主生产调度地图。
- 跟进管理：未处理、逾期、已完成跟进；自动追问草稿/失败待办可复制话术，也可在跟进页一键发送追问，成功后自动完成原待办。
- 系统状态：运行依赖、告警、项目体检、操作日志和日志导出；后端还提供自动回复设置、调度自动推进、地理坐标维护、消息训练启动和通知 bundle 等管理接口，当前 Vue 系统页主要是只读诊断和操作日志入口，没有完整露出这些操作。

## 常用 API

2026-07-03 重新按 `app.openapi()` 口径复核时，运行时 OpenAPI 共注册 104 个方法级入口：常规管理端 86 个、企业微信客服 6 个、企业微信会话存档/客户群 6 个、热力图 5 个、健康检查 1 个。热力图接口实际挂在 `/api/admin/heatmap` 下，路由模块自身也声明了 `heatmap` 标签，因此按 OpenAPI 原始标签计数会看到重复标签；按方法级入口实际仍是 5 个。

健康检查：

- `GET /health`

常规管理接口前缀为 `/api/admin`：

- `GET /dashboard`
- 系统诊断：`GET /runtime-health`、`GET /project-health`、`GET /alerts`、`GET /operation-logs`、`GET /export/operation-logs`、`GET /avatar`；头像代理只允许企业微信/微信头像域名。
- 词库和解析：`GET /dictionaries`、`GET /dictionaries/{dictionary_name}`、`PUT /dictionaries/{dictionary_name}`、`POST /message-parser/debug`
- 自动回复设置：`GET /settings/auto-reply`、`PATCH /settings/auto-reply`
- 客户：`GET /customers`、`POST /customers`、`GET /customers/{customer_id}`、`GET /customers/{customer_id}/summary`、`PATCH /customers/{customer_id}`、`GET /customers/{customer_id}/messages`、`POST /customers/{customer_id}/reply`
- 客户跟进：`POST /customers/{customer_id}/follow-ups`、`GET /customers/{customer_id}/follow-ups`
- 消息：`GET /messages`、`GET /messages/recent`、`GET /messages/attachments`、`GET /messages/{message_id}/media`
- 消息处理：`PATCH /messages/{message_id}/processed-content`、`POST /messages/{message_id}/transcribe`、`POST /messages/{message_id}/reprocess`、`POST /messages/reprocess`
- 消息训练：`GET /messages/training/status`、`GET /messages/training/export`、`PATCH /messages/{message_id}/training-label`、`POST /messages/training/train`、`POST /messages/training/train-simulated`、`POST /messages/training/auto-label`
- 会话：`GET /sessions`、`PATCH /sessions/{session_id}`、`GET /sessions/{session_id}/reply-draft`、`POST /sessions/reply-drafts`、`POST /sessions/missing-reply-drafts`、`POST /sessions/{session_id}/commit`、`POST /sessions/commit-batch`
- 调度自动化：`POST /dispatch/auto-advance`、`POST /dispatch/dedupe`、`GET /dispatch-map`；自动推进会按开关执行就绪会话落单、重跑匹配、通知草稿、缺字段追问草稿和去重，其中通知草稿只自动处理 `notify_now` 匹配。
- 货源：`GET /cargo`、`POST /cargo`、`PATCH /cargo/{cargo_id}`
- 车源：`GET /drivers`、`POST /drivers`、`PATCH /drivers/{driver_id}`
- 匹配：`GET /matches`、`POST /matches/run`、`PATCH /matches/{match_id}`、`POST /matches/{match_id}/reassign`；`/matches/run` 返回 `created`、`updated` 和 `skipped`
- 匹配通知：`GET /match-notices`、`POST /match-notices/draft`、`POST /match-notices/auto-draft`、`POST /match-notices/send`、`POST /match-notices/manual-sent`、`POST /match-notices/{match_id}/{target}/manual-sent`、`GET /matches/{match_id}/notice`、`POST /matches/{match_id}/notice-bundle`
- 跟进：`GET /follow-ups`、`PATCH /follow-ups/{follow_up_id}`、`POST /follow-ups/{follow_up_id}/send-auto-reply`
- 地理和地图：`GET /geo/status`、`GET /map/config`、`POST /geo/probe`、`POST /geo/sync`、`GET /matching/strategy`、`GET /geo/points`、`PUT /geo/points`、`GET /geo/routes`、`POST /geo/routes/calculate`、`GET /geo/missing-match-locations`、`POST /geo/missing-match-locations/sync`
- 导出：`GET /export/customers`、`GET /export/messages`、`GET /export/cargo`、`GET /export/drivers`、`GET /export/sessions`、`GET /export/follow-ups`、`GET /export/matches`、`GET /export/match-notices`

企业微信接口前缀：

- `GET /api/wecom/callback`：企业微信 URL 验证。
- `POST /api/wecom/callback`：接收加密回调。
- `POST /api/wecom/kf/sync`：手动同步客服消息。
- `GET /api/wecom/kf/sync/status`：查看客服消息同步 cursor。
- `POST /api/wecom/kf/sync/reset`：重置客服消息同步 cursor。
- `GET /api/wecom/config/status`：企微配置和最近同步状态。
- `GET /api/wecom/audit/status`：会话内容存档状态。
- `GET /api/wecom/audit/sdk/check`：检查会话存档 SDK 或样例模式。
- `POST /api/wecom/audit/sync`：同步会话存档消息。
- `POST /api/wecom/audit/groups/sync`：同步客户群。
- `GET /api/wecom/audit/groups`：查看已同步客户群。
- `GET /api/wecom/audit/groups/{roomid}/members`：查看客户群成员。

实验热力图接口：

- `GET /api/admin/heatmap/data`：返回货源/车辆 GeoJSON、列表和统计；当前 GeoJSON 坐标仍是 `[0, 0]` 占位，更适合用列表和统计数据。
- `GET /api/admin/heatmap/cargo/{cargo_id}/matches`：查看某货源推荐车辆。
- `POST /api/admin/heatmap/cargo/{cargo_id}/confirm-match`：确认货源和车辆匹配，关闭其他匹配。
- `POST /api/admin/heatmap/cargo/{cargo_id}/reject-all`：关闭某货源当前活跃的推荐/报价匹配；已拒绝、已失效、已完成等历史匹配不会被改写，若该货源仍有已确认/已完成运输则不会回退货源状态。
- `GET /api/admin/heatmap/statistics`：返回待匹配货源、可用车辆和匹配统计。

## CLI

```bash
uv run --no-sync python -m app.cli init-db
uv run --no-sync python -m app.cli generate-filter-data --total 10000
uv run --no-sync python -m app.cli train-filter-simulated --total 10000
uv run --no-sync python -m app.cli train-filter --dataset data/real_message_filter_train.jsonl
uv run --no-sync python -m app.cli predict-filter "临汾到郑州 10吨钢卷 明天装车"
```

命令由 Typer 提供。不同安装方式下也可以直接执行 `python app/cli.py ...`。

## 数据库和迁移

本地默认 SQLite，表结构由 SQLAlchemy 模型创建。`migrations/001_create_vehicle_table.sql` 和 `migrations/001_create_vehicle_table_sqlite.sql` 是 Driver/Vehicle 拆分迁移脚本，用于把原先挂在司机上的车辆字段迁移到 `vehicles` 表，并把 `match_records.driver_id` 改为 `vehicle_id`。

当前模型中：

- `drivers` 保存司机身份、联系电话、信用和备注；为兼容旧调用仍保留状态、车牌、车型、位置等属性，但这些值实际来自该司机最新的 `vehicles` 记录。
- `vehicles` 保存车牌、车型、车长、载重、当前位置、去向、可用时间和状态；匹配服务和调度地图按当前绑定车辆读取这些字段。
- `match_records` 关联 `cargo_id` 和 `vehicle_id`，`driver_id` 只是由车辆反推的兼容属性；匹配详情中的 `recommendation_gates` 记录硬拦截原因和推荐质量等级，`business_completeness` 记录货源/车源完整度、阻塞通知的缺字段和面向货主/司机的建议追问。
- `messages` 保存企微客服和会话存档消息，包含原始 payload、处理后文本、分类、解析结果、解析元数据和训练标注。
- `business_sessions` 保存从消息抽取出来、尚未或已经落单的货源/车源会话状态。
- `follow_ups` 保存资料缺失、自动追问、通知阻塞、匹配确认、运输变更等待处理事项。
- `auto_reply_locks` 保存自动追问发送前的短期幂等锁，防止 worker 扫描和跟进页手动发送并发重复外发；过期锁会被后续扫描或手动发送接管。
- `geo_points` / `geo_routes` 缓存坐标和路线，手工维护坐标会使相关路线缓存失效。
- `operation_logs` 记录后台创建、更新、训练、重算、调度推进等操作；当前各 CSV 导出接口直接返回文件，不写入操作日志。
- `wecom_audit_states`、`wecom_group_chats`、`wecom_group_members` 保存会话存档游标和客户群资料。
- `ai_learning_candidates` 和 `data/learned_patterns.json` 保存从解析结果沉淀的简单短句模式；解析阶段还会保守补充本地词库文件。

当前主链路的货源/车源完整度由 `session_completion.py` 和 `BusinessSessionService` 判定；`FieldExtractorService` 是保留的字段提取/追问 helper，里面的必填字段定义不代表当前会话落单标准。

## 数据文件

- `data/city_words.txt`、`data/truck_words.txt`、`data/goods_words.txt`、`data/site_words.txt` 是消息解析词库；城市、车型、货物和站点词会被解析链路保守追加，后台词库管理当前主要暴露城市、车型和货物三类。
- `data/message_filter_model.json` 是仓库内的小型业务消息过滤模型；`data/message_filter_fasttext.bin` 是本地生成的大型 FastText 模型，不纳入 Git。FastText 包和模型都是可选的，缺少任一项时自动使用 Naive Bayes。
- `data/message_filter_fasttext.train.txt`、`data/simulated_message_filter_train.jsonl`、`data/message_filter_training_report.json` 和 `data/evals/*` 是本地训练/评测产物，不纳入 Git。
- `data/real_message_filter_train.jsonl` 是后台按真实人工标注导出的训练集路径，按需生成。
- `data/app.db` 是本地默认 SQLite 数据库；`data/logistics.db` 或其它 `data/*.db` 属于本机旧库/备用库；`data/*.bak`、`data/app.db.backup_*` 是本地备份或清理前快照，不属于部署必需文件，默认被 `.gitignore` 忽略。
- `data/wecom_audit_sample.json` 可用于本地模拟会话内容存档同步；默认 `.env.example` 指向该文件，文件存在时 `/api/wecom/audit/sdk/check` 会显示 `sample` 模式，真实 SDK 联调前要清空 `WECOM_AUDIT_SAMPLE_PATH` 或移走该样例。
- `data/latest_wecom_callback*.json`、`data/wecom_callback_history.json`、`data/wecom_kf_event.json`、`data/latest_wecom_sync.json`、`data/latest_wecom_audit_sync.json` 记录最近回调、客服事件和同步状态，便于排查企微配置。
- `data/ai_understanding_cache.json` 是 AI 上下文解析的文件缓存；Redis 可用时也会写入 Redis 缓存。

## 测试

```bash
uv run --no-sync python -m unittest discover -s tests
```

前端类型检查：

```bash
cd admin-vue
nvm use 22
npm run typecheck
```

测试覆盖了后台认证、后台基础页面/API、消息解析、业务会话、自动追问、匹配、通知、地理路线、导出、企微会话存档样例导入等流程。当前 `unittest discover` 有 434 个用例。当前测试会出现 Starlette TestClient/httpx、FastAPI `on_event`、SQLAlchemy `datetime.utcnow()` 相关 deprecation warning；是否通过以本地执行上述命令为准。

## 当前注意事项

- 当前 `pyproject.toml` 未显式配置 setuptools 包发现；使用 uv 时建议先按上文的 `--no-install-project` 流程运行。
- 当前 Basic Auth 中间件保护 `/admin`、`/api/admin/*` 和 `/api/wecom/*`，不直接拦截 `/admin-vue` 静态壳；公网部署时建议只暴露 `/admin` 入口，或在 Nginx/Cloudflare 等反向代理层同时保护 `/admin-vue`。
- Compose 的 build context 是仓库根目录，但当前 `Dockerfile` 镜像层只复制 `pyproject.toml`、`README.md` 和 `app/`，不会把仓库根目录的 `data/`、`static/`、`migrations/`、`sdk/` 一起打进镜像；默认 `pip install .` 不安装 FastText，若显式安装 `fasttext` extra 则可能因缺少编译工具失败，镜像运行时也仍会缺静态前端、词库/模型、样例数据和可选 SDK 文件。`.dockerignore` 会排除 `.env`、虚拟环境、前端依赖和本地数据，避免它们进入 Docker 构建上下文。Compose 的源码挂载能补齐运行文件；单独镜像部署需要额外处理。
- `static/admin-vue/` 是随仓库提交的构建产物，修改前端源码后需要在 Node 22 下重新构建并提交；若手工删除该目录，后端启动前必须先执行 `admin-vue` 下的 `npm run build`。
- `cloudflared/config.example.yml` 是 Tunnel 配置模板；复制为本地 `cloudflared/config.yml` 后填写 tunnel id、credentials 路径和 hostname。本地配置默认被 `.gitignore` 忽略。
- `logs/`、`celerybeat-schedule*`、`data/*.db`、`data/*.bak`、`data/ai_understanding_cache.json`、`data/latest_*_sync.json` 等都是本地运行产物或状态文件，仓库规则默认忽略；迁移部署时只按需要保留业务数据库、词库、模型和企微/AI/地图配置。
- `sdk/` 目录属于本地可选运行依赖，`.env.example` 默认把会话存档 C SDK 指向 `/app/sdk/wecom_audit/C_sdk/libWeWorkFinanceSdk_C.so`，但仓库规则会忽略该目录。
- 会话内容存档真实 SDK 模式需要清空样例路径，并配置 `WECOM_AUDIT_SDK_PATH`、私钥和企业微信配置；当前可拉取和解密文本消息，`download_media` 仍是占位实现。
- 高德未配置时，后端地理能力会退回内置城市坐标和道路距离估算，详细厂区/园区地址可能无法解析；地图调度页还需要单独配置 `AMAP_JS_KEY` 才能渲染高德底图，未配置时保留列表数据展示。
- 自动追问开关和服务时段可通过 `.env` 或 `/api/admin/settings/auto-reply` 调整；该接口会回写 `.env` 中的 `AUTO_REPLY_MISSING_SESSION`、`AUTO_REPLY_SERVICE_WINDOW` 和 `AUTO_REPLY_SERVICE_TIMEZONE`，读取和写回都兼容常见 dotenv 写法，当前 Vue 管理台没有独立设置页。
- `/api/admin/heatmap/data` 目前返回的 GeoJSON 坐标是 `[0, 0]` 占位，热力图页面路由存在但不在默认侧栏；更精确的地图调度数据来自 `/api/admin/dispatch-map` 和地理缓存接口。
- 发送企微客服消息受企业微信会话窗口限制，失败会返回友好错误并可生成跟进任务。
- `DriverRead` 和部分后台列表仍保留司机级兼容字段；多车司机的精确调度应以 `vehicles` 和 `match_records.vehicle_id` 为准。
