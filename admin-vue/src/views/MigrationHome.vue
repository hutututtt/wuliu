<script setup lang="ts">
import {
  Bell,
  ChatDotRound,
  Connection,
  DataAnalysis,
  Download,
  Location,
  MapLocation,
  Refresh,
  Tickets,
  TrendCharts,
  Van,
} from "@element-plus/icons-vue";
import {ElMessage} from "element-plus";
import {computed, nextTick, onBeforeUnmount, onMounted, ref, watch} from "vue";

import type {DashboardRead} from "@/api/system";
import {useSystemStore} from "@/stores/system";
import {fmtDate} from "@/utils/format";
import {autoReplyState} from "@/utils/followUp";

type ChartKind = "donut" | "bar" | "column";
type ChartData = Array<Record<string, string | number>>;
type PlotInstance = {render: () => void; destroy: () => void};
type PlotConstructor = new (container: HTMLElement, options: unknown) => PlotInstance;
type PlotConstructors = {
  Pie: PlotConstructor;
  Bar: PlotConstructor;
  Column: PlotConstructor;
};

const store = useSystemStore();
const statusChartRef = ref<HTMLDivElement | null>(null);
const actionChartRef = ref<HTMLDivElement | null>(null);
const routeChartRef = ref<HTMLDivElement | null>(null);
const funnelChartRef = ref<HTMLDivElement | null>(null);
const chartInstances: PlotInstance[] = [];
let renderToken = 0;

const dashboard = computed(() => store.dashboard);

const statusLabels: Record<string, string> = {
  collecting: "收集中",
  pending_match: "待匹配",
  matched: "已匹配",
  completed: "已完成",
  cancelled: "已取消",
  available: "可接",
  on_trip: "运输中",
  offline: "离线",
  recommended: "已推荐",
  confirmed: "已确认",
  rejected: "已拒绝",
  superseded: "已失效",
  open: "待处理",
  done: "已完成",
};

const customerTypeLabels: Record<string, string> = {
  cargo_owner: "货主",
  driver: "司机",
  both: "货主+司机",
  fleet: "车队",
  broker: "信息部",
  unknown: "未知",
};

const followTypeLabels: Record<string, string> = {
  session_missing: "补资料",
  auto_reply: "自动追问",
  session_ready: "待落单",
  match_confirmed: "成交跟进",
  match_cancellation: "运输变更",
  notice_blocked: "通知受限",
  reply_failed: "回复失败",
  manual: "人工事项",
};

const commandCards = computed(() => {
  const data = dashboard.value;
  return [
    {
      label: "待回复客户",
      value: num(data?.totals.pending_replies),
      hint: `24h 新消息 ${num(data?.last_24h.messages)} 条`,
      action: "先回消息",
      icon: ChatDotRound,
      tone: "danger",
      to: "/messages?reply_only=true",
    },
    {
      label: "待落单会话",
      value: num(data?.totals.ready_sessions),
      hint: `收集中 ${num(data?.totals.collecting_sessions)} 个`,
      action: "落货/落车",
      icon: Tickets,
      tone: "success",
      to: "/sessions?status=ready",
    },
    {
      label: "可接车辆",
      value: num(data?.business.available_drivers),
      hint: `在途 ${num(data?.business.on_trip_drivers)} 台`,
      action: "看可调度",
      icon: Van,
      tone: "primary",
      to: "/drivers?status=available",
    },
    {
      label: "跟进异常",
      value: num(data?.status.follow_ups.open),
      hint: `通知/回复受限 ${noticeRiskCount(data)} 条`,
      action: "处理阻塞",
      icon: Bell,
      tone: "warning",
      to: "/followups?status=open",
    },
  ];
});

const kpis = computed(() => {
  const data = dashboard.value;
  return [
    {
      label: "匹配转化",
      value: `${num(data?.analytics.match_conversion_rate).toFixed(1)}%`,
      hint: data?.analytics.match_conversion_label || "0/0",
      icon: TrendCharts,
    },
    {
      label: "通知送达",
      value: `${num(data?.analytics.notice_send_rate).toFixed(1)}%`,
      hint: data?.analytics.notice_send_label || "0/0",
      icon: Connection,
    },
    {
      label: "司机响应",
      value: `${num(data?.analytics.driver_response_rate).toFixed(1)}%`,
      hint: data?.analytics.driver_response_label || "0/0",
      icon: ChatDotRound,
    },
    {
      label: "复购客户",
      value: `${num(data?.analytics.repeat_customer_rate).toFixed(1)}%`,
      hint: `${num(data?.analytics.repeat_customers)} 个客户多次留资`,
      icon: DataAnalysis,
    },
  ];
});

const noticeRows = computed(() => {
  const total = dashboard.value?.notice_queue.total || {};
  return [
    ["drafted", "待发送草稿", "warning"],
    ["failed", "发送失败", "danger"],
    ["blocked", "通知受限", "danger"],
    ["unnotified", "未生成", "info"],
    ["sent", "已发送", "success"],
  ].map(([key, label, tone]) => ({
    key,
    label,
    tone,
    value: num(total[key]),
  }));
});

const strategyLines = computed(() => {
  const strategy = dashboard.value?.matching_strategy_snapshot;
  if (!strategy) return [];
  return [
    ["距离策略", strategy.distance_mode],
    ["地理服务", strategy.selected_provider],
    ["推荐阈值", `${strategy.min_recommend_score} 分`],
    ["额度", strategy.free_quota_summary],
  ];
});

const openFollowUps = computed(() => dashboard.value?.follow_ups || []);
const topPriority = computed(() => {
  const cards = commandCards.value;
  return [...cards].sort((a, b) => b.value - a.value)[0] || cards[0];
});
const operationPulse = computed(() => {
  const data = dashboard.value;
  return [
    {label: "客户", value: num(data?.totals.customers)},
    {label: "消息", value: num(data?.totals.messages)},
    {label: "货源", value: num(data?.totals.cargo)},
    {label: "车源", value: num(data?.totals.drivers)},
    {label: "匹配", value: num(data?.totals.matches)},
  ];
});
const flowSteps = computed(() => {
  const data = dashboard.value;
  return [
    {label: "消息进入", value: num(data?.totals.messages), hint: `待回复 ${num(data?.totals.pending_replies)}`},
    {label: "会话收集", value: num(data?.totals.collecting_sessions), hint: `待落单 ${num(data?.totals.ready_sessions)}`},
    {label: "资源入库", value: num(data?.totals.cargo) + num(data?.totals.drivers), hint: `车 ${num(data?.totals.drivers)} / 货 ${num(data?.totals.cargo)}`},
    {label: "匹配推进", value: num(data?.totals.matches), hint: `确认 ${num(data?.business.confirmed_matches)}`},
    {label: "人工兜底", value: num(data?.status.follow_ups.open), hint: `异常 ${noticeRiskCount(data)}`},
  ];
});
const syncBadge = computed(() => {
  const recent = dashboard.value?.recent;
  const status = recent?.wecom_sync_status || "unknown";
  const raw = recent?.wecom_sync_error || "";
  let summary = fmtDate(recent?.wecom_sync_at) || "等待消息同步";
  if (raw) {
    if (raw.includes("60020") || raw.includes("not allow to access from your ip")) {
      const ip = extractWeComFromIp(raw);
      summary = ip ? `IP ${ip} 未加白` : "当前公网 IP 未加入企微可信 IP，客服消息同步受限";
    } else if (raw.includes("95007") || raw.includes("token")) {
      summary = "消息 token 已失效，等客户新消息后会自动同步";
    } else {
      summary = "同步失败，去系统状态查看详情";
    }
  }
  return {
    status,
    summary,
    tone: status === "ok" ? "success" : raw ? "danger" : "warning",
  };
});

function extractWeComFromIp(raw: string) {
  const match = raw.match(/from ip:\s*([0-9a-fA-F:.]+)/i);
  return match?.[1] || "";
}

function num(value: unknown) {
  const parsed = Number(value ?? 0);
  return Number.isFinite(parsed) ? parsed : 0;
}

function statusLabel(value: string) {
  return statusLabels[value] || value || "未知";
}

function customerTypeLabel(value: string) {
  return customerTypeLabels[value] || value || "未知";
}

function followTypeLabel(value: string, item?: DashboardRead["follow_ups"][number]) {
  if (value === "auto_reply" && item) return autoReplyState(item).label;
  return followTypeLabels[value] || value || "跟进";
}

function noticeRiskCount(data: DashboardRead | null | undefined) {
  const types = data?.status.follow_up_types || {};
  return num(types.notice_blocked) + num(types.reply_failed) + num(types.auto_reply) + num(types.match_cancellation);
}

function objectToChartData(source: Record<string, number> | undefined, labeler = (value: string) => value) {
  return Object.entries(source || {})
    .filter(([, value]) => num(value) > 0)
    .map(([key, value]) => ({name: labeler(key), value: num(value)}));
}

function buildStatusData() {
  const data = dashboard.value;
  return [
    ...objectToChartData(data?.status.cargo, statusLabel).map((item) => ({...item, group: "货源"})),
    ...objectToChartData(data?.status.drivers, statusLabel).map((item) => ({...item, group: "车源"})),
    ...objectToChartData(data?.status.matches, statusLabel).map((item) => ({...item, group: "匹配"})),
  ];
}

function buildActionData() {
  return (dashboard.value?.match_action_summary || [])
    .filter((item) => num(item.count) > 0)
    .map((item) => ({name: item.label, value: num(item.count), detail: item.detail}));
}

function buildRouteData() {
  return (dashboard.value?.analytics.hot_routes || [])
    .filter((item) => num(item.count) > 0)
    .map((item) => ({route: item.route, count: num(item.count)}));
}

function buildPipelineData() {
  const data = dashboard.value;
  return [
    {name: "客户线索", value: num(data?.totals.customers)},
    {name: "业务消息", value: num(data?.totals.messages)},
    {name: "收集中会话", value: num(data?.totals.collecting_sessions)},
    {name: "待落单会话", value: num(data?.totals.ready_sessions)},
    {name: "货源/车源", value: num(data?.totals.cargo) + num(data?.totals.drivers)},
    {name: "匹配推荐", value: num(data?.totals.matches)},
    {name: "确认/完成", value: num(data?.business.confirmed_matches) + num(data?.business.completed_matches)},
  ].filter((item) => item.value > 0);
}

function destroyCharts() {
  while (chartInstances.length) {
    chartInstances.pop()?.destroy();
  }
}

function mountPlot(container: HTMLElement | null, kind: ChartKind, data: ChartData, constructors: PlotConstructors) {
  if (!container || !data.length) return;
  const common = {
    data,
    autoFit: true,
    height: 260,
    animation: false,
    theme: {
      colors10: ["#1677ff", "#16a66a", "#ff7a1a", "#dc2626", "#64748b", "#8b5cf6", "#0891b2"],
    },
  };
  let plot: PlotInstance;
  if (kind === "donut") {
    plot = new constructors.Pie(container, {
      ...common,
      angleField: "value",
      colorField: "name",
      radius: 0.82,
      innerRadius: 0.62,
      legend: {position: "bottom"},
      statistic: {title: false, content: false},
    });
  } else if (kind === "bar") {
    plot = new constructors.Bar(container, {
      ...common,
      xField: "value",
      yField: "name",
      legend: false,
      color: "#1677ff",
      appendPadding: [8, 72, 8, 8],
      label: {
        position: "right",
        layout: [{type: "limit-in-plot"}],
      },
      xAxis: {
        nice: true,
        grid: {line: {style: {stroke: "#edf2f7"}}},
      },
    });
  } else {
    plot = new constructors.Column(container, {
      ...common,
      xField: "route",
      yField: "count",
      legend: false,
      color: "#16a66a",
      xAxis: {label: {autoHide: true, autoRotate: false}},
      label: {position: "top"},
    });
  }
  chartInstances.push(plot);
  plot.render();
}

async function renderCharts() {
  const token = ++renderToken;
  destroyCharts();
  await nextTick();
  if (token !== renderToken) return;
  const [{Pie}, {Bar}, {Column}] = await Promise.all([
    import("@antv/g2plot/esm/plots/pie"),
    import("@antv/g2plot/esm/plots/bar"),
    import("@antv/g2plot/esm/plots/column"),
  ]);
  const constructors = {Pie, Bar, Column} as unknown as PlotConstructors;
  if (token !== renderToken) return;
  mountPlot(statusChartRef.value, "donut", buildStatusData(), constructors);
  mountPlot(actionChartRef.value, "bar", buildActionData(), constructors);
  mountPlot(routeChartRef.value, "column", buildRouteData(), constructors);
  mountPlot(funnelChartRef.value, "bar", buildPipelineData(), constructors);
}

async function loadDashboard() {
  try {
    await store.loadSystem(new URLSearchParams({limit: "8"}));
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "加载驾驶舱失败");
  }
}

watch(dashboard, () => {
  renderCharts();
});

onMounted(() => {
  loadDashboard();
});

onBeforeUnmount(() => {
  renderToken += 1;
  destroyCharts();
});
</script>

<template>
  <section class="page-section home-page dashboard-page" v-loading="store.loadingSystem">
    <div class="home-hero dashboard-hero">
      <div>
        <p class="eyebrow">Logistics Command Center</p>
        <div class="dashboard-hero-titleline">
          <h3>运营驾驶舱</h3>
          <el-button class="dashboard-refresh-button" :icon="Refresh" :loading="store.loadingSystem" @click="loadDashboard">刷新</el-button>
        </div>
        <p>从企微消息到业务会话、货源车源、匹配通知和人工跟进，按真实业务堵点汇总今天该先处理什么。</p>
        <div class="dashboard-pulse-row">
          <span v-for="item in operationPulse" :key="item.label">
            {{ item.label }} <strong>{{ item.value }}</strong>
          </span>
        </div>
      </div>
      <div class="dashboard-hero-actions">
        <div class="dashboard-priority-card">
          <span>今日优先级</span>
          <strong>{{ topPriority?.label || "暂无任务" }}</strong>
          <small>{{ topPriority?.value || 0 }} 项待处理 · {{ topPriority?.action || "保持观察" }}</small>
          <RouterLink v-if="topPriority" :to="topPriority.to">进入处理</RouterLink>
        </div>
        <div class="dashboard-sync-card">
          <span>企微同步</span>
          <strong :class="`sync-${syncBadge.tone}`">{{ syncBadge.status }}</strong>
          <small>{{ syncBadge.summary }}</small>
        </div>
      </div>
    </div>

    <div class="dashboard-command-grid">
      <RouterLink v-for="item in commandCards" :key="item.label" :to="item.to" :class="['dashboard-command-card', item.tone]">
        <span class="dashboard-command-icon"><component :is="item.icon" /></span>
        <div>
          <span>{{ item.label }}</span>
          <strong>{{ item.value }}</strong>
          <small>{{ item.hint }}</small>
          <em>{{ item.action }}</em>
        </div>
      </RouterLink>
    </div>

    <div class="dashboard-kpi-grid">
      <article v-for="item in kpis" :key="item.label" class="dashboard-kpi-card">
        <span><component :is="item.icon" /></span>
        <div>
          <small>{{ item.label }}</small>
          <strong>{{ item.value }}</strong>
          <em>{{ item.hint }}</em>
        </div>
      </article>
    </div>

    <section class="dashboard-flow-band">
      <div class="dashboard-flow-head">
        <div>
          <strong>业务流转节奏</strong>
          <p>客服线索进入后，沿着会话、资源、匹配、通知和人工兜底推进。</p>
        </div>
        <RouterLink to="/sessions">查看会话</RouterLink>
      </div>
      <div class="dashboard-flow-steps">
        <div v-for="(step, index) in flowSteps" :key="step.label" class="dashboard-flow-step">
          <span>{{ String(index + 1).padStart(2, "0") }}</span>
          <strong>{{ step.label }}</strong>
          <em>{{ step.value }}</em>
          <small>{{ step.hint }}</small>
        </div>
      </div>
    </section>

    <div class="dashboard-layout">
      <section class="dashboard-panel span-2">
        <div class="dashboard-panel-head">
          <div>
          <strong>业务链路体量</strong>
          <p>从企微线索、业务消息、会话收集到资源和匹配的真实数量。</p>
          </div>
          <el-tag type="info">真实数据</el-tag>
        </div>
        <div ref="funnelChartRef" class="dashboard-chart">
          <el-empty v-if="!buildPipelineData().length" description="暂无链路数据" />
        </div>
      </section>

      <section class="dashboard-panel">
        <div class="dashboard-panel-head">
          <div>
            <strong>资源状态分布</strong>
            <p>货源、车源、匹配三条主线的库存状态。</p>
          </div>
        </div>
        <div ref="statusChartRef" class="dashboard-chart">
          <el-empty v-if="!buildStatusData().length" description="暂无状态数据" />
        </div>
      </section>

      <section class="dashboard-panel">
        <div class="dashboard-panel-head">
          <div>
            <strong>匹配下一步</strong>
            <p>系统为活跃匹配给出的调度动作建议。</p>
          </div>
        </div>
        <div ref="actionChartRef" class="dashboard-chart">
          <el-empty v-if="!buildActionData().length" description="暂无活跃匹配" />
        </div>
      </section>

      <section class="dashboard-panel">
        <div class="dashboard-panel-head">
          <div>
            <strong>热门线路</strong>
            <p>来自货源、车源和客户常用线路的聚合。</p>
          </div>
        </div>
        <div ref="routeChartRef" class="dashboard-chart">
          <el-empty v-if="!buildRouteData().length" description="暂无线路数据" />
        </div>
      </section>

      <section class="dashboard-panel">
        <div class="dashboard-panel-head">
          <div>
            <strong>通知队列</strong>
            <p>货主和司机通知是否已草拟、发送或受限。</p>
          </div>
          <RouterLink class="dashboard-panel-link" to="/matches">处理通知</RouterLink>
        </div>
        <div class="dashboard-notice-grid">
          <div v-for="item in noticeRows" :key="item.key" :class="['dashboard-notice-item', item.tone]">
            <span>{{ item.label }}</span>
            <strong>{{ item.value }}</strong>
          </div>
        </div>
      </section>

      <section class="dashboard-panel">
        <div class="dashboard-panel-head">
          <div>
            <strong>缺字段排行</strong>
            <p>会话收集中最常缺的信息，用于优化追问话术。</p>
          </div>
          <RouterLink class="dashboard-panel-link" to="/sessions">去补资料</RouterLink>
        </div>
        <div class="dashboard-rank-list">
          <div v-for="item in dashboard?.session_missing_fields || []" :key="item.field" class="dashboard-rank-item">
            <span>{{ item.field }}</span>
            <div><i :style="{width: `${Math.min(100, item.count * 18)}%`}"></i></div>
            <strong>{{ item.count }}</strong>
          </div>
          <el-empty v-if="!(dashboard?.session_missing_fields || []).length" description="暂无缺字段" />
        </div>
      </section>

      <section class="dashboard-panel">
        <div class="dashboard-panel-head">
          <div>
            <strong>客户结构</strong>
            <p>判断当前客户池更偏货主、司机还是信息部。</p>
          </div>
          <RouterLink class="dashboard-panel-link" to="/customers">客户池</RouterLink>
        </div>
        <div class="dashboard-customer-types">
          <div v-for="item in dashboard?.analytics.customer_type_counts || []" :key="item.type">
            <span>{{ customerTypeLabel(item.type) }}</span>
            <strong>{{ item.count }}</strong>
          </div>
          <el-empty v-if="!(dashboard?.analytics.customer_type_counts || []).length" description="暂无客户结构" />
        </div>
      </section>

      <section class="dashboard-panel">
        <div class="dashboard-panel-head">
          <div>
            <strong>匹配策略快照</strong>
            <p>当前匹配计算依赖的地理和推荐阈值。</p>
          </div>
          <RouterLink class="dashboard-panel-link" to="/map">地图调度</RouterLink>
        </div>
        <div class="dashboard-strategy-list">
          <div v-for="[label, value] in strategyLines" :key="label">
            <span>{{ label }}</span>
            <strong>{{ value }}</strong>
          </div>
        </div>
      </section>

      <section class="dashboard-panel span-2">
        <div class="dashboard-panel-head">
          <div>
            <strong>待处理跟进</strong>
            <p>只展示仍会阻塞业务闭环的开放跟进。</p>
          </div>
          <RouterLink class="dashboard-panel-link" to="/followups">跟进台</RouterLink>
        </div>
        <div class="dashboard-follow-list">
          <RouterLink v-for="item in openFollowUps" :key="item.id" class="dashboard-follow-row" to="/followups">
            <span>{{ followTypeLabel(item.follow_type, item) }}</span>
            <div>
              <strong>{{ item.title }}</strong>
              <small>{{ item.customer_name || item.customer_phone || `客户 #${item.customer_id}` }}</small>
            </div>
            <em>{{ fmtDate(item.due_at) || "未设置" }}</em>
          </RouterLink>
          <el-empty v-if="!openFollowUps.length" description="暂无待处理跟进" />
        </div>
      </section>

      <section class="dashboard-panel">
        <div class="dashboard-panel-head">
          <div>
            <strong>快捷入口</strong>
            <p>进入高频业务操作页面。</p>
          </div>
        </div>
        <div class="dashboard-entry-grid">
          <RouterLink to="/messages"><ChatDotRound />消息</RouterLink>
          <RouterLink to="/sessions"><Tickets />会话</RouterLink>
          <RouterLink to="/cargo"><Location />货源</RouterLink>
          <RouterLink to="/drivers"><Van />车源</RouterLink>
          <RouterLink to="/matches"><Connection />匹配</RouterLink>
          <RouterLink to="/map"><MapLocation />地图</RouterLink>
          <RouterLink to="/followups"><Bell />跟进</RouterLink>
          <RouterLink to="/system"><DataAnalysis />系统</RouterLink>
        </div>
      </section>

      <section class="dashboard-panel">
        <div class="dashboard-panel-head">
          <div>
            <strong>数据更新</strong>
            <p>判断驾驶舱里的业务数据是否新鲜。</p>
          </div>
        </div>
        <div class="dashboard-time-list">
          <div>
            <span>最近消息</span>
            <strong>{{ fmtDate(dashboard?.recent.message_at) || "暂无" }}</strong>
          </div>
          <div>
            <span>最近客户变化</span>
            <strong>{{ fmtDate(dashboard?.recent.customer_at) || "暂无" }}</strong>
          </div>
          <div>
            <span>24h 新客户</span>
            <strong>{{ dashboard?.last_24h.customers || 0 }}</strong>
          </div>
          <div>
            <span>报表导出</span>
            <el-button tag="a" href="/api/admin/export/matches" :icon="Download">匹配数据</el-button>
          </div>
        </div>
      </section>
    </div>
  </section>
</template>
