[根目录](../../CLAUDE.md) > **admin-vue**

# 后台管理前端

## 模块职责

Vue 3 + TypeScript 单页应用，提供物流后台管理的所有前端页面，包括客户管理、货源管理、车源管理、匹配调度、热力图、地图调度、系统状态等。

## 入口与启动

- 入口：`src/main.ts` — 创建 Vue 应用，挂载 Element Plus、Pinia、Vue Router
- 开发：`npm run dev`（Vite HMR）
- 构建：`npm run build`（产物写入 `../static/admin-vue/`）
- 构建前检查：`vue-tsc --noEmit`

## 对外接口

### 页面路由（12 条）

| 路由 | 组件 | 功能 |
|------|------|------|
| `/` | `MigrationHome.vue` | 首页概览/运营报表 |
| `/customers` | `CustomersView.vue` | 客户管理 |
| `/messages` | `MessagesView.vue` | 消息管理 |
| `/sessions` | `SessionsView.vue` | 会话中心 |
| `/cargo` | `CargoView.vue` | 货源管理 |
| `/drivers` | `DriversView.vue` | 车源管理 |
| `/matches` | `MatchesView.vue` | 匹配调度 |
| `/followups` | `FollowUpsView.vue` | 跟进管理 |
| `/map` | `MapView.vue` | 地图调度 |
| `/heatmap` | `HeatmapView.vue` | 热力图匹配 |
| `/system` | `SystemView.vue` | 系统状态 |
| `/dictionaries` | `DictionariesView.vue` | 词库管理 |

### API 客户端模块

| 文件 | 职责 |
|------|------|
| `src/api/http.ts` | 基础 HTTP 客户端（fetch 封装、错误处理） |
| `src/api/business.ts` | 客户/货源/司机 CRUD API |
| `src/api/dispatch.ts` | 匹配/通知/跟进 API |
| `src/api/system.ts` | 系统诊断/配置 API |
| `src/api/workflow.ts` | 工作流/会话 API |
| `src/api/heatmap.ts` | 热力图数据 API |
| `src/api/dictionaries.ts` | 词库管理 API |

### Pinia 状态管理

| Store | 职责 |
|-------|------|
| `stores/business.ts` | 客户/货源/司机状态 |
| `stores/dispatch.ts` | 匹配/通知/跟进状态 |
| `stores/system.ts` | 系统配置/状态 |
| `stores/workflow.ts` | 消息/会话工作流状态 |
| `stores/dictionaries.ts` | 词库状态 |

## 关键依赖与配置

### package.json 核心依赖
```json
{
  "element-plus": "^2.9.3",    // UI 组件库
  "leaflet": "^1.9.4",         // 地图库（热力图）
  "pinia": "^2.3.1",           // 状态管理
  "vue": "^3.5.13",            // 框架
  "vue-router": "^4.5.0"       // 路由
}
```

### 构建配置
- Vite 6.0+
- TypeScript 5.7
- vue-tsc 2.2（类型检查）
- sass-embedded（SCSS 编译）

## 数据模型

前端类型定义分布在对应的 API 客户端文件中：
- `src/views/types.ts` — 视图相关类型
- `src/views/HeatmapView.ts` — 热力图专用类型
- 各 API 文件导出的 interface 类型

## 相关文件清单

| 路径 | 职责 |
|------|------|
| `src/main.ts` | 入口 |
| `src/App.vue` | 根组件 |
| `src/styles.css` | 全局样式 |
| `src/router/index.ts` | 路由配置 |
| `src/views/MigrationHome.vue` | 首页 |
| `src/views/CustomersView.vue` | 客户管理 |
| `src/views/MessagesView.vue` | 消息管理 |
| `src/views/SessionsView.vue` | 会话中心 |
| `src/views/CargoView.vue` | 货源管理 |
| `src/views/DriversView.vue` | 车源管理 |
| `src/views/MatchesView.vue` | 匹配调度 |
| `src/views/FollowUpsView.vue` | 跟进管理 |
| `src/views/MapView.vue` | 地图调度 |
| `src/views/HeatmapView.vue` | 热力图 |
| `src/views/HeatmapView.ts` | 热力图逻辑 |
| `src/views/SystemView.vue` | 系统状态 |
| `src/views/DictionariesView.vue` | 词库管理 |
| `src/api/http.ts` | HTTP 客户端 |
| `src/api/business.ts` | 业务 API |
| `src/api/dispatch.ts` | 匹配 API |
| `src/api/system.ts` | 系统 API |
| `src/api/workflow.ts` | 工作流 API |
| `src/api/heatmap.ts` | 热力图 API |
| `src/api/dictionaries.ts` | 词库 API |
| `src/stores/business.ts` | 业务 Store |
| `src/stores/dispatch.ts` | 匹配 Store |
| `src/stores/system.ts` | 系统 Store |
| `src/stores/workflow.ts` | 工作流 Store |
| `src/stores/dictionaries.ts` | 词库 Store |
| `src/utils/format.ts` | 格式化工具 |
| `package.json` | 依赖声明 |
| `vite.config.ts` | Vite 配置 |
| `tsconfig.json` | TS 配置 |

## 变更记录 (Changelog)

- **2026-07-01**：初始模块文档，识别 13 个页面组件、6 个 API 模块、5 个 Pinia Store
