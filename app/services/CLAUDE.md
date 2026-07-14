[根目录](../../CLAUDE.md) > [app](../) > **services**

# 业务逻辑服务层

## 模块职责

业务逻辑核心层，负责消息处理、分类、匹配、地理编码、自动回复、会话管理等全部业务逻辑。

## 服务文件一览

| 服务文件 | 职责 | 核心类/函数 |
|---------|------|------------|
| `message_ingest.py` | 消息入库、去重、客户创建、10秒聚合触发 | `MessageIngestService` |
| `message_classifier.py` | 规则分类器、15 种消息类型识别、正则提取 | `MessageClassifier.classify()` |
| `contextual_understanding.py` | 上下文理解、历史会话复用、AI 学习 | `ContextualUnderstandingService` |
| `local_message_filter.py` | FastText + NB 混合过滤器、模型训练 | `HybridMessageFilter` |
| `field_extractor_service.py` | 结构化字段提取与验证 | `FieldExtractorService` |
| `business_session_service.py` | 业务会话管理、消息应用、状态变更 | `BusinessSessionService` |
| `session_completion.py` | 会话完成逻辑 | `session_completion` |
| `matching_service.py` | Cargo x Vehicle 多对多匹配评分引擎 | `MatchingService._score()` |
| `geo_service.py` | 地理编码、驾车路径、方向计算、降级 | `GeoService` |
| `auto_reply_service.py` | 自动追问、通知发送 | `AutoReplyService` |
| `attachment_transcription.py` | 附件语音/图片转文本 | `AttachmentTranscriptionService` |
| `reprocess_service.py` | 消息重处理 | `ReprocessService` |
| `dedupe_service.py` | 消息去重 | 去重逻辑 |
| `wecom_crypto.py` | 企微消息加解密 | `WeComCryptoService` |
| `wecom_client.py` | 企微 API 客户端 | `WeComClient` |
| `wecom_kf_sync.py` | 客服消息同步 | `WeComKfSyncService` |
| `wecom_audit_sync.py` | 会话存档同步 | `WeComAuditSyncService` |
| `wecom_audit_client.py` | 存档 API 客户端 | 存档 SDK 封装 |
| `wecom_group_sync.py` | 群资料同步 | `WeComGroupSyncService` |
| `wecom_*_store.py` (3 个) | 事件/同步/存档数据存储 | Store 类 |
| `ai_learning_service.py` | AI 学习候选管理 | `AILearningService` |

## 入口与启动

所有服务均为无状态类实例，由 API 路由或 Celery 任务初始化时创建，共享一个 `Session` 实例。

## 关键依赖与配置

- **数据库**: SQLAlchemy Session（通过 `get_db()` 获取）
- **Redis**: 消息聚合缓冲队列 (`aggregation:customer:{id}`)
- **Celery**: 异步任务（`messages.aggregate_customer`）
- **高德地图**: 可选，通过 `AMAP_WEB_KEY` 控制
- **AI**: 可选，通过 `AI_PROVIDER` 控制

## 数据模型

此层不定义数据模型，通过 `app.models` 导入 SQLAlchemy 模型。

## 测试与质量

- 测试文件：
  - `tests/test_business_flow.py` — 完整业务流程测试
  - `tests/test_wecom_audit_ingest.py` — 存档入库测试
- 消息分类器有广泛的词库配置支持（`data/*_words.txt`）

## 常见问题 (FAQ)

**Q: 如何添加新的消息分类？**
A: 在 `message_classifier.py` 中添加新的正则模式和分类逻辑，然后在 `CATEGORIES` 相关常量中注册。

**Q: 匹配评分如何调整？**
A: 修改 `matching_service.py` 顶部的阈值常量（如 `MIN_RECOMMEND_SCORE`, `PICKUP_NEAR_KM` 等）。

## 相关文件清单

参照上方表格中的 22 个服务文件。

## 变更记录 (Changelog)

- **2026-07-01**：初始模块文档，识别 22 个服务文件和服务分层架构
