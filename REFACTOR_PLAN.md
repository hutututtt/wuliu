# 物流信息部撮合系统 · 重构计划

> 生成时间：2026-07-14  
> 目标：把一个 21 万行、500+ 文件的过度设计代码库，压缩成一个**你一个人能看懂、能维护**的工作台，让日常工作量降 50%。  
> 历史数据：**全清重来**（用户已确认）。

---

## 一、诊断复盘（为什么现在难用）

### 代码结构问题

- `app/api/routes/` 有 **506 个 .py 文件**、共 21954 行，但真正注册的 HTTP 端点只有 **96 个**。剩下 410+ 全是"一个函数一个文件"式的碎片模块（例：`admin_auto_reply_location_text.py` 只有 4 行、`admin_alert_business_sources.py` 只有 3 行纯 re-export）。
- 因为拆得太散产生了循环 import，靠 [`admin_facade.py`](app/api/routes/admin_facade.py) 用 `sys.modules` 反射规避——这是结构错乱的典型信号。
- 与此同时又有 5 个 1500 行以上的巨兽 service：`business_session_service.py`(2951) / `auto_reply_service.py`(1965) / `message_classifier.py`(1642) / `contextual_understanding.py`(1637) / `matching_service.py`(1556)。

### 功能层次过多

现在识别一条消息要走 4 层：

1. `AILearningService.match`（读 `data/learned_patterns.json` 里的正则；实际只有 4 条硬编码模式）
2. `MessageClassifier.classify`（手写规则/关键词，1600+ 行）
3. `local_message_filter`（fasttext + TF-IDF；用**代码里合成生成的假数据**训练）
4. DeepSeek AI 兜底

其中 (1)(3) 落地效果都很差，纯属为"AI 自学习"的美感堆的。

### 前端过度分散

12 个页面（首页/客户/消息/会话/货源/车源/匹配/跟进/地图/热力图/系统/词库），每天要在里面反复切换。你实际的工作是**一件事**：看新消息 → 判断有货/有车 → 撮合 → 通知。

### 自动回复模块过度膨胀

`auto_reply_service.py` 1965 行 + 30+ 个 `admin_auto_reply_*` 路由文件——功能本身要保留（微信客服通道确实支持主动发消息），但**实现被拆散/耦合到无法维护**：
- 30+ 个 `admin_auto_reply_*` route 文件互相 import，很多是纯 re-export
- 一个 service 类里塞了草稿生成、发送校验、去重、失败重试、通知阻塞、48h 窗口、会话状态跟踪…
- 目标：**保留自动回复能力**，但压到 ≤ 400 行 + 明确的作用域（仅客服单聊）

---

## 二、目标（写给自己看）

一句话：**做一个"我一天只需要开一个页面、只处理红点消息"的工作台**。

具体：

- 消息 → 只把"业务相关"的浮上来（闲聊/广告/表情包默认折叠）
- 每条业务消息 → **一眼看到**：起→终、货物/车型、吨位、时间、联系人
- 每条业务消息 → **一眼看到"能配谁"**：Top 3 推荐 + 分数 + 距离
- 一键"生成通知话术 + 复制到剪贴板"，你手动去企微里发
- 你手动改字段 → 系统记住"这个客户/这种句式的映射"，下次自动填对（真正有用的"学习"）

**明确不做的事**：
- 不再做多层分类模型
- 不再做 12 个业务看板
- 群聊/普通外部联系人**不做**任何自动回复（企微 API 也做不到）

**要保留但简化的能力**：
- **微信客服单聊**的自动回复：欢迎语、资料补全追问（例如客户只说了起点没说吨位，机器自动问一句）——但每一类都要能在系统里开关

---

## 三、新的数据模型（简化后）

因为数据全清，可以直接改 schema，砍冗余字段。目标是让整套模型不超过 10 张表。

### 保留 & 精简

| 表 | 字段（保留） | 变化 |
|---|---|---|
| `customers` | id, type(cargo_owner/driver/both/unknown), name, phone, wecom_external_userid, wecom_unionid, avatar_url, tags, remark, created_at, updated_at | 去掉：`common_routes`（迁到独立表或直接从历史消息聚合）、`credit_level`、`source_channel`（改 tag）、`gender` |
| `messages` | id, customer_id, source(kf/audit_dm/audit_group), external_msg_id, roomid, from_userid, sender_type, msg_type, content, processed_content, media_id, classification, parsed_result(JSON), raw_payload(JSON), created_at | 去掉：`training_label`/`training_note`/`training_labeled_at`（新学习机制不需要）、`parsing_meta`、`tolist`、`audit_seq`、`action` |
| `cargo` | id, customer_id, status(collecting/pending_match/matched/completed/cancelled), from_city, from_address, to_city, to_address, goods_name, weight_ton, volume_cbm, truck_type_required, truck_length_required, load_time, remark, source_message_id, created_at, updated_at | 加 `source_message_id`（追溯来源） |
| `drivers` | id, customer_id, name, phone, credit_tag, remark | 只做"人"，车辆和状态搬到 vehicles |
| `vehicles` | id, driver_id, plate_number, truck_type, truck_length, capacity_ton, status(available/on_trip/offline), current_city, current_address, target_city, target_address, available_time, source_message_id, updated_at | 保留但简化，去掉旧的 hybrid property |
| `match_records` | id, cargo_id, vehicle_id, score, reason, details(JSON), status(recommended/notified/confirmed/completed/rejected/superseded), recommended_at, notified_at, confirmed_at, closed_at, closed_by, close_reason | 去掉 `driver_id` hybrid + event listener（直接从 vehicle 关联查） |
| `wecom_group_chats` | roomid, name, owner_userid, member_count, last_message_at | 保留 |
| `wecom_group_members` | roomid, member_id, member_type(internal/external), name, userid, external_userid | 保留 |

### 新增

| 表 | 字段 | 用途 |
|---|---|---|
| `field_corrections` | id, message_id, customer_id, field_key, ai_value, corrected_value, source_text_hash, created_at | 记录你人工修正 → 下次遇到同款文本或同客户 field_key 直接命中（替代 learned_patterns.json） |
| `auto_reply_logs` | id, customer_id, message_id, reply_type(welcome/complete_info/match_confirmed), content, status(sent/failed/skipped), wecom_error, sent_at | 每次自动发出的记录，前端可看/可停/可重发 |

### 直接删除的表

- `ai_learning_candidates`（合并进 `field_corrections`）
- `auto_reply_locks`（改用 Redis SETEX 做短期去重锁，不再落库）
- `business_sessions`（session state 全放进 cargo/vehicle 的 status；不再需要额外的"收集中会话"表）
- `follow_ups`（改为"待撮合队列"，从 cargo/match_records 派生视图即可；不需要独立表）
- `geo_points` / `geo_routes`（保留时若用不到就删；地理服务改成缓存文件）
- `operation_log`（先删，需要再加）
- `wecom_audit_state`（改成 Redis key 存 cursor）

---

## 四、新的服务层（≤ 4 个核心服务）

| 服务 | 职责 | 目标行数 |
|---|---|---|
| `MessageIngestService` | 接收 WeCom 回调/存档 → 落 `messages` → 触发 `ExtractionService` → 触发 `MatchingService` | ≤ 250 |
| `ExtractionService` | 单一入口做"分类 + 字段抽取"。**2 层核心 + 3 条短路**（L0 缓存/修正/空内容 → L1 关键词粗过滤 → L2 DeepSeek 结构化抽取）。详见下方 4.1 | ≤ 550 |
| `MatchingService` | cargo × vehicle 打分推荐；保留现有评分逻辑（距离/车型/时间/顺路）但把 1556 行压到 ≤ 500 | ≤ 500 |
| `NoticeService` | 生成通知话术（不发）；提供剪贴板文案 + 可选"发到客服单聊"的手动动作 | ≤ 200 |
| `AutoReplyService` | **只服务于微信客服单聊**：欢迎语、资料补全追问、48h 窗口校验、失败重试。每类回复带开关 + 冷却时间；触发条件从 `ExtractionService` 的结果派生 | ≤ 400 |

### 直接删除的服务

- `ai_learning_service.py`（合并进 `ExtractionService`）
- `local_message_filter.py`（675 行，删）
- `dedupe_service.py`（470 行，业务复杂度不需要，改为在 ingest 里查唯一约束）
- `session_completion.py`
- `business_session_state.py`
- `matching_policy.py`（并进 `MatchingService`）
- `match_notices.py`（并进 `NoticeService`）
- `reprocess_service.py`（一个 API 端点足够）
- `field_extractor_service.py`
- `attachment_transcription.py` → 保留（企微语音需要转文字），但压到 ≤ 150 行
- `geo_service.py` → 保留但精简到 ≤ 300 行
- `contextual_understanding.py` → **重写**为 `ExtractionService`

### 保留的基础设施

- `wecom_client.py` / `wecom_audit_client.py` / `wecom_crypto.py` / `wecom_kf_sync.py` / `wecom_audit_sync.py` / `wecom_group_sync.py` / `wecom_errors.py` / `wecom_kf_event_store.py` / `wecom_sync_store.py` / `wecom_audit_store.py`（这些是官方接口封装，保留）

---

## 4.1 ExtractionService 详细设计

现在一条消息要过 4 层模型（AILearning → MessageClassifier → fasttext → DeepSeek），其中 2 层无效、一层用合成数据训练、一层 1642 行手写规则也盖不全。重新拆分为 **3 个任务**：

- 过滤：这条要不要处理（闲聊/广告/表情 → 丢；业务相关 → 留）
- 分类：货源 / 车源 / 更新已有 / 确认成交 / 取消
- 抽取：from_city / to_city / goods / weight / truck_type / truck_length / load_time / phone / plate_number …

关键判断：**抽取是开放集问题，规则写不完，交给 LLM；过滤是封闭集问题，规则就够了。**

### 架构：2 层核心 + 3 条短路

```
消息进来
   │
   ▼
┌────────────────────────────────────────────┐
│ L0 快速短路（≤ 30ms，不烧钱）                 │
│  a) field_corrections 精确命中 → 直接返回     │
│  b) SimHash 命中最近 24h 已解析过的相似文本    │
│     → 复用它的 parsed_result                    │
│  c) 消息为空/长度 < 3/纯表情/纯图片 → ignore  │
└────────────────────────────────────────────┘
   │ 未命中
   ▼
┌────────────────────────────────────────────┐
│ L1 关键词粗过滤（≤ 5ms，纯规则，≤ 100 行）        │
│  ● 黑名单命中（"红包/广告/招聘/@所有人…"）    │
│    → ignore                                     │
│  ● 白名单未命中任一业务信号                     │
│    （城市词表 ∪ 车型词 ∪ 货物词 ∪ 数字+吨/米）  │
│    → chat（保留但不深加工）                    │
└────────────────────────────────────────────┘
   │ 疑似业务
   ▼
┌────────────────────────────────────────────┐
│ L2 DeepSeek 结构化抽取（唯一 LLM 调用）          │
│  ● 强制 JSON 输出（response_format=json_object）  │
│    { classification, from_city, to_city,          │
│      goods_name, weight_ton, truck_type,          │
│      truck_length, load_time, phone,              │
│      plate_number, confidence }                   │
│  ● 失败/超时 → 标 unclassified，工作台人工处理   │
│  ● 成功 → 写回 parsed_result，写 SimHash 缓存      │
└────────────────────────────────────────────┘
   │
   ▼
[工作台改字段] → 写 field_corrections
           → 下次同源文本/同客户+同字段 直接命中 L0(a)
```

### 关键决策 & 理由

| 决策 | 理由 |
|---|---|
| 规则**只**做粗过滤，不做抽取 | 抽取是开放集问题，规则写不完（1642 行的 message_classifier.py 就是反面教材）。粗过滤是封闭集问题，几十个词根就够 |
| 仅 1 层 LLM 调用（分类 + 全字段一次拿） | 现在是 4 层串行，大部分是"以防万一"的兜底；合为一次同时减延迟、降成本 |
| 删除 fasttext + TF-IDF | 训练数据是 `SEED_TRAINING_SAMPLES` 代码里合成的，本质不比黑白名单强；以后人工标了真数据再提升到 L1 前 |
| SimHash 短期缓存 | 群聊刷屏/转发/机器人广告；同一段文本反复出现只调一次 LLM |
| `field_corrections` 才是"学习" | 现在的 AILearningService 只有 4 条硬编码模式，属于"AI 概念秀"。真正有价值的学习是你改一次口误，下次自动改对 |
| 强制 JSON 输出 | DeepSeek 支持 `response_format={"type":"json_object"}`，避免自由文本解析失败 |

### 成本估算（一天 3000 条示意）

- L0 缓存命中 ≈ 20%（转发/刷屏/修正）→ 600 条 免费
- L1 粗过滤丢弃 ≈ 60%（闲聊+广告）→ 1800 条 免费
- L2 真正调 LLM ≈ 600 条/天，单次 ≈ 300 token 输入 + 100 token 输出
- DeepSeek deepseek-chat 定价示意：输入 ≈ ¥0.5/百万 token、输出 ≈ ¥8/百万 token
- **一天 ≈ ¥0.6 / 一个月 ≈ ¥18**，不在工程取舍里考虑成本

### 子模块目录结构

```
app/services/extraction/
├── __init__.py           # ExtractionService.extract(message) 主入口
├── shortcut.py           # L0: SimHash / field_corrections / 空消息
├── prefilter.py          # L1: 黑白名单，≤ 100 行
├── llm_extractor.py      # L2: DeepSeek + retry + 超时处理，≤ 200 行
├── prompt.py             # prompt 模板 + JSON schema，独立文件方便调
└── field_corrections.py  # 读写 field_corrections 表
```

对比现状：

| 模块 | 现在 | 重构后 |
|---|---|---|
| contextual_understanding.py | 1637 | 删 |
| message_classifier.py | 1642 | ≤ 100（只留黑白名单入 prefilter.py） |
| local_message_filter.py | 675 | 删 |
| ai_learning_service.py | 165 | 删 |
| 合计 | **4119 行** | **≤ 550 行** |

### 冷启动 & 演进路径

- **上线时**：黑白名单种子从现有 `data/city_words.txt` / `data/goods_words.txt` 中拿（这两个词库是有价值的资产，保留）；LLM 直接跑
- **跑 1–2 周后**：从 `messages` 里挑 500 条真实样本人工标一遍 → 训一个真的 fasttext 放到 L1 前面，替代 60% 的 LLM 调用（省钱 + 提速）——但只有在真的成为瓶颈时才做
- **同时**：`field_corrections` 越攒越多，L0 命中率会自然上升

### DeepSeek prompt 骨架（可直接拷到 prompt.py）

```
你是一个物流信息部的消息解析器。输入一条微信消息，输出严格 JSON，字段如下：
{
  "classification": "cargo|vehicle|update|confirm|cancel|chat",
  "from_city": "...",       // 发货地/现在位置，统一到县级则略
  "to_city": "...",         // 到货地/目的地
  "goods_name": "...",      // 货物名称
  "weight_ton": null,       // 吨位（数字）
  "truck_type": "...",      // 高栏/厢式/平板/…
  "truck_length_m": null,   // 米（数字）
  "load_time": "...",       // ISO 日期或自然语言 "今天下午"
  "phone": "...",           // 11 位手机号
  "plate_number": "...",    // 车牌
  "confidence": 0.0         // 0–1，低于 0.6 将在工作台高亮提示
}
字段无法确定时就不要猜，直接置 null。不要输出说明文字。
```

---

## 五、新的 API surface（≤ 20 个端点）

按业务域分成 5 个路由文件（对应 admin-vue 工作台需求）：

```
app/api/routes/
├── wecom.py            # 回调 / 客服同步 / 存档同步（保留现状，仅压缩）
├── messages.py         # 消息流 / 单条重解析 / 字段修正
├── resources.py        # 客户 / 货源 / 车源 CRUD + 一键"标为货源/车源"
├── matches.py          # 匹配列表 / 生成推荐 / 生成通知话术 / 标记已通知
├── auto_reply.py       # 自动回复配置 / 触发日志 / 手动重发（仅客服单聊）
└── dashboard.py        # 首页数字（未处理消息数、待撮合货、可用车）
```

端点清单（示意）：

```
GET  /api/messages                 # 消息流：q / classification / roomid / limit
POST /api/messages/{id}/correct    # 修正抽取字段
POST /api/messages/{id}/reparse    # 重新走一次抽取
POST /api/messages/{id}/promote    # 手动"这条是货源/车源"
GET  /api/customers
GET  /api/customers/{id}
GET  /api/cargo?status=&q=
POST /api/cargo/{id}   PATCH/DELETE
GET  /api/drivers      / vehicles
GET  /api/matches?status=&min_score=&q=
POST /api/matches/run                    # 重算所有推荐
POST /api/matches/{id}/notice            # 生成话术 → 返回 text
POST /api/matches/{id}/mark-notified     # 记录"我已经手动发出去了"
POST /api/matches/{id}/confirm | reject | complete
GET  /api/auto-reply/settings            # 各类自动回复开关 / 服务时段 / 冷却时间
PUT  /api/auto-reply/settings
GET  /api/auto-reply/logs                # 最近自动发出的回复（成败）
POST /api/auto-reply/retry/{log_id}      # 失败重试
GET  /api/dashboard                      # 单接口聚合首页数字
```

对应现在 96 个端点，砍到 ≈ 22 个。

---

## 六、新的前端（单页工作台 + 3 个二级页）

```
admin-vue/src/views/
├── WorkbenchView.vue    # 主工作台（默认路由）
├── CustomerView.vue     # 客户档案（一个客户所有的消息+货+车+匹配）
├── ResourcesView.vue    # 货源/车源清单（表格，Tab 切换）
└── SystemView.vue       # WeCom 配置状态 / 同步按钮 / 词库
```

**删掉**：MigrationHome, MessagesView, SessionsView, CargoView, DriversView, MatchesView, FollowUpsView, MapView, HeatmapView, DictionariesView（词库并到 SystemView）。

### 主工作台布局

```
┌──────────────┬──────────────────────────┬───────────────────┐
│ 待处理流       │ 消息详情 + 抽取结果       │ 智能推荐            │
│              │                          │                   │
│ 🔴 新消息 (12) │ [头像] 客户张三 · 群聊XX  │ 货 #123 → Top 3:  │
│ ─────────    │ "临汾到郑州 10吨钢卷      │ ▸ 车A 88分 (顺路)  │
│ 张三 · 5min  │  明天装车"               │   [复制话术]       │
│  临汾→郑州    │                          │ ▸ 车B 76分         │
│              │ 类型：货源                │ ▸ 车C 65分         │
│ 李四 · 12min │ 起点：临汾 [编辑]         │                   │
│  9米6高栏    │ 终点：郑州 [编辑]         │ [标为已通知]       │
│              │ 货物：钢卷 · 10吨         │ [标为成交]         │
│ ...          │ 装车：2026-07-15         │                   │
│              │ [保存修正]  [重新解析]    │                   │
│ 已忽略 · 234  │                          │                   │
└──────────────┴──────────────────────────┴───────────────────┘
```

关键交互：

- **左列**：默认只显示 `classification ∈ {cargo, driver, update}` 的消息，闲聊/广告收起。5s 轮询或 SSE。
- **中列**：字段可现场编辑；保存时写 `field_corrections`（下次同客户或同源文本命中）。
- **右列**：调 `/api/matches?cargo_id=xxx` 拿 Top N；"复制话术"调 `/api/matches/{id}/notice` 拿到文案 → 一键复制。
- **快捷键**：`J`/`K` 上下条、`E` 编辑、`Enter` 保存、`I` 忽略、`M` 标为已通知。

---

## 七、微信客服 vs 会话存档 · 能力界定

写清楚这个是为了以后不再纠结：

| 场景 | 通道 | 能读 | 能主动发 | 系统策略 |
|---|---|---|---|---|
| 私聊：客户从「联系我」链接进来 | 微信客服 (kf) | ✅ 通过 `kf/sync_msg` 拉取 | ✅ [发送消息](https://developer.work.weixin.qq.com/document/path/94677)，受 48h 客户活跃窗口限制 | **开启**自动回复：欢迎语 + 资料补全追问 + 一键手动发 |
| 私聊：非客服链接（普通外部联系人） | 会话存档 | ✅ | ❌ 存档 API 无发送接口 | 只读；撮合话术由你手动去企微私聊里发 |
| 群聊（内部/客户群） | 会话存档 | ✅ | ❌ 存档 API 无发送接口 | 只读；撮合话术由你手动去群里发 |

**结论 & 决定**：
- **微信客服单聊**：保留自动回复，覆盖 3 类场景
  1. **欢迎语**：客户首次进入（`enter_session` 事件）
  2. **资料补全追问**：客户消息被识别为货源/车源但字段不全时，比如"缺装货时间"→ 机器发"请问几点装车？"
  3. **状态同步**：撮合确认后给客户回执（"已为您匹配到车牌 XXX 的车主，稍后联系"）
- 每类都要在 `SystemView` 里能独立开关 + 设置冷却时间（避免刷屏）
- 严格遵守 48h 活跃窗口：距离客户最后一条消息超过 48h 就不发（改为写入"待人工联系"提示）
- **群聊/普通外部联系人**：不发。只在工作台上生成话术让你复制
- 所有自动发出的消息都要在 `auto_reply_logs` 里留痕，前端可看/可停

---

## 八、里程碑（预估 4 周，每步都可回滚）

### Week 1 · 骨架先立起来（不动业务）
- [ ] 新建 git 分支 `refactor/2026-07`；导出当前 DB 结构做参考
- [ ] 建立目标 `app/services/` 骨架（4 个新服务的空壳 + 单测）
- [ ] 建立新的 `app/api/routes/*.py` 骨架（5 个文件）
- [ ] alembic 生成新 schema 迁移（初始化空库）
- [ ] `pyproject.toml` / lint 配置检查

### Week 2 · 后端替换 & 数据链路打通
- [ ] `MessageIngestService` 重写（≤ 250 行）
- [ ] `ExtractionService` 拆 3 子模块（共 ≤ 550 行）：
  - `shortcut.py` L0：field_corrections 命中 + SimHash 24h 缓存 + 空消息过滤
  - `prefilter.py` L1：黑白名单，种子从 `data/city_words.txt` / `data/goods_words.txt` 拿
  - `llm_extractor.py` L2：DeepSeek 强制 JSON 输出 + 重试 + 超时降级
- [ ] 建 `field_corrections` 表与写入 API（工作台改字段时自动回写）
- [ ] `MatchingService`：压 1556 → ≤ 500 行
- [ ] `NoticeService`：新写，生成话术文案
- [ ] `AutoReplyService`：重写（≤ 400 行），只保留 3 类客服单聊回复；删掉 30+ 个 `admin_auto_reply_*` 路由文件
- [ ] 用 sandbox 把回调回放一遍，确认消息能落库、能抽出字段、能产生匹配、能触发/记录自动回复

### Week 3 · 前端工作台
- [ ] 删除 8 个旧页面 + 相关 API/Store
- [ ] 实现 `WorkbenchView.vue` 三栏 + 快捷键
- [ ] 实现 `field_corrections` 保存 & 命中逻辑
- [ ] `CustomerView` + `ResourcesView` 简版
- [ ] `SystemView` 保留同步按钮 / 词库编辑 / **自动回复开关面板**（3 类回复独立开关 + 冷却时间 + 服务时段 + 最近日志）

### Week 4 · 回归 & 上线
- [ ] 真机走一整天，记录"哪些消息没识别对/推荐没上榜"
- [ ] 补规则或补 field_correction 样本
- [ ] 部署（`Dockerfile` / `docker-compose.yml` 走一遍验证）
- [ ] 老代码打 tag 后从主分支移除

---

## 九、量化目标

| 指标 | 现状 | 目标 |
|---|---|---|
| `app/` 代码行数 | ≈ 22 万 | ≤ 6 万 |
| `app/api/routes/` 文件数 | 506 | ≤ 12 |
| HTTP 端点数 | 96 | ≤ 22 |
| 单个 service 最大行数 | 2951 | ≤ 500（除 AutoReply ≤ 400） |
| 前端页面数 | 12 | 4 |
| 分类/抽取层数 | 4 | 2（规则 + AI 兜底） |
| 日均需要"盯"的消息比例 | ≈ 100% | ≤ 20%（其余机器自动折叠为闲聊/广告） |

---

## 十、待你确认的开放问题

在动手前，还有几个次要选择项需要你拍板（不是阻塞项，可以边做边定）：

1. **DeepSeek 调用预算**：每条业务消息都过一次 AI 太贵；建议只在"规则命中不足以填齐关键字段"时才调。你能接受这个策略吗？
2. **群聊消息噪声很大**：一个几百人的群一天几千条，其中真正是货/车信息的可能只有 5%。默认策略是"关键词粗过滤后再进抽取"，还是"全量进抽取但用便宜模型"？
3. **通知话术模板**：需要几套？（"发给货主/车主看的推荐"、"确认成交的口径"、"再问一次时间/联系人的话术"）
4. **自动回复触发策略**：
   - 资料补全追问是"识别到字段缺失立刻发"，还是"消息静默 N 分钟后还没补齐才发"？（后者更稳）
   - 一次会话里最多追问几次？（避免机器人反复追问同一个字段惹人烦）
   - 服务时段？例如只在 08:00–22:00 自动发，深夜静默
5. **是否需要移动端友好**：工作台是电脑用还是手机也要用？如果只桌面，UI 可以更宽松。

---

**这份计划文件位置**：`/Users/mate/Documents/物流/REFACTOR_PLAN.md`

计划先在这里评审 → 你满意后我就按 Week 1 开始动手。有任何一条觉得砍太狠或漏了什么，直接告诉我改。
