<script setup lang="ts">
import {Check, CopyDocument, Download, Promotion, Refresh, Tickets} from "@element-plus/icons-vue";
import {ElMessage, ElMessageBox} from "element-plus";
import {computed, onMounted, reactive, ref, watch} from "vue";
import {useRoute} from "vue-router";

import type {MatchBusinessCompletenessSide, MatchNotice, MatchRecord} from "@/api/dispatch";
import {useDispatchStore} from "@/stores/dispatch";
import {fmtDate} from "@/utils/format";

const route = useRoute();
const store = useDispatchStore();
const defaultFilters = {
  q: "",
  status: "active",
  action: "",
  notice: "",
  sort: "recommended",
  min_score: "",
};
const filters = reactive({
  ...defaultFilters,
});
const minScoreValue = computed<number | undefined>({
  get() {
    if (filters.min_score === "") return undefined;
    const value = Number(filters.min_score);
    return Number.isFinite(value) ? value : undefined;
  },
  set(value) {
    filters.min_score = value === undefined || value === null ? "" : String(value);
  },
});
const noticeFilters = reactive({
  status: "drafted",
  target: "",
});
const matchesLoaded = ref(false);
const noticesLoaded = ref(false);

const statusOptions = [
  ["active", "待处理"],
  ["all", "全部"],
  ["recommended", "已推荐"],
  ["confirmed", "已确认"],
  ["completed", "已完成"],
  ["rejected", "已拒绝"],
];

const actionOptions = [
  ["notify_now", "优先通知"],
  ["send_notice", "发通知"],
  ["fill_geo", "先补坐标"],
  ["complete_info", "先补资料"],
  ["confirm_time", "确认时间"],
  ["notice_failed", "处理通知失败"],
  ["notice_blocked", "补通知条件"],
  ["wait_reply", "等回复"],
  ["manual_review", "人工复核"],
  ["complete_trip", "推进成交"],
  ["candidate", "候选可看"],
];

function statusLabel(value: string | null) {
  return statusOptions.find(([key]) => key === value)?.[1] || value || "-";
}

function noticeLabel(value: string | null) {
  return (
    {
      unnotified: "未通知",
      blocked: "不可通知",
      drafted: "有草稿",
      sent: "已发送",
      partial_sent: "部分已通知",
      manual_sent: "人工已通知",
      stale: "需刷新",
      failed: "发送失败",
    }[value || ""] || value || "未生成"
  );
}

function matchSummary(match: MatchRecord) {
  const summary = match.match_summary || {};
  const route = summary.route || summary.cargo_route;
  const cargo = summary.cargo || summary.goods || summary.cargo_summary;
  const driver = summary.driver || summary.driver_summary;
  return {
    route: String(route || `货源 #${match.cargo_id} -> 车源 #${match.driver_id}`),
    cargo: String(cargo || match.reason || "-"),
    driver: String(driver || "-"),
  };
}

function actionAdvice(match: MatchRecord) {
  return match.match_summary?.action || {};
}

function dispatchAdvice(match: MatchRecord) {
  return match.match_summary?.dispatch_advice || {};
}

function actionTagType(tone: unknown) {
  return (
    {
      success: "success",
      warning: "warning",
      danger: "danger",
      info: "info",
      muted: "info",
      neutral: "info",
    }[String(tone || "")] || "info"
  );
}

function completionSide(match: MatchRecord, side: "cargo" | "vehicle"): MatchBusinessCompletenessSide {
  return match.match_summary?.business_completeness?.[side] || {};
}

function completionPercent(match: MatchRecord, side: "cargo" | "vehicle") {
  const value = Number(completionSide(match, side).completion_percent ?? 0);
  return Number.isFinite(value) ? Math.max(0, Math.min(100, value)) : 0;
}

function missingFields(match: MatchRecord, side: "cargo" | "vehicle") {
  return completionSide(match, side).missing_fields || [];
}

function replyPrompts(match: MatchRecord) {
  return match.match_summary?.business_completeness?.reply_prompts || [];
}

function completionStatus(match: MatchRecord) {
  return match.match_summary?.business_completeness?.ready_for_notice ? "资料齐" : "待补资料";
}

function noticeTargets(match: MatchRecord) {
  const notices = (match.details?.notices || {}) as Record<string, {status?: string; effective_status?: string; stale?: boolean; last_error?: string; last_failed_at?: string; last_error_code?: string} | undefined>;
  const statusOf = (notice: {status?: string; effective_status?: string; stale?: boolean; last_error?: string; last_failed_at?: string; last_error_code?: string} | undefined, ready: boolean) => {
    if (notice?.last_error || notice?.last_failed_at || notice?.last_error_code || notice?.status === "failed") return "failed";
    if (notice?.stale) return "stale";
    if (notice?.effective_status) return notice.effective_status;
    if (!ready && !["sent", "manual_sent"].includes(notice?.status || "")) return "blocked";
    return notice?.status || (ready ? "unnotified" : "blocked");
  };
  const targets: Array<{target: "cargo" | "driver"; label: string; ready: boolean; status: string}> = [
    {target: "cargo", label: "货主", ready: match.cargo_notice_ready, status: statusOf(notices.cargo, match.cargo_notice_ready)},
    {target: "driver", label: "司机", ready: match.driver_notice_ready, status: statusOf(notices.driver, match.driver_notice_ready)},
  ];
  return targets;
}

const draftableItems = computed(() =>
  store.matches.flatMap((match) =>
    noticeTargets(match)
      .filter((item) => item.ready && !["drafted", "sent", "manual_sent"].includes(item.status))
      .map((item) => ({match_id: match.id, target: item.target})),
  ),
);

const matchStats = computed(() => ({
  total: store.matches.length,
  highScore: store.matches.filter((match) => Number(match.score || 0) >= 70).length,
  draftable: draftableItems.value.length,
  notices: store.notices.length,
}));

function statText(value: number, loaded: boolean, loading: boolean) {
  return loading && !loaded ? "..." : String(value);
}

function statusType(value: string | null) {
  if (value === "confirmed" || value === "completed") return "success";
  if (value === "recommended") return "warning";
  if (value === "rejected") return "danger";
  return "info";
}

function scoreTone(score: string | number) {
  const value = Number(score || 0);
  if (value >= 75) return "strong";
  if (value >= 55) return "medium";
  return "weak";
}

function buildMatchParams() {
  const params = new URLSearchParams({limit: "60"});
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== "") params.set(key, String(value));
  });
  return params;
}

function buildNoticeParams() {
  const params = new URLSearchParams({limit: "200"});
  if (noticeFilters.status) params.set("status", noticeFilters.status);
  if (noticeFilters.target) params.set("target", noticeFilters.target);
  return params;
}

function noticeActionItem(row: {match_id: number; target: "cargo" | "driver"}) {
  return {match_id: row.match_id, target: row.target};
}

function noticeRowKey(row: MatchNotice) {
  return `${row.match_id}-${row.target}`;
}

async function loadAll() {
  const matchTask = store
    .loadMatches(buildMatchParams())
    .then(() => {
      matchesLoaded.value = true;
    })
    .catch((error) => {
      ElMessage.error(`匹配列表加载失败：${error.message || error}`);
    });
  const noticeTask = store
    .loadNotices(buildNoticeParams())
    .then(() => {
      noticesLoaded.value = true;
    })
    .catch((error) => {
      ElMessage.error(`通知队列加载失败：${error.message || error}`);
    });
  await Promise.allSettled([matchTask, noticeTask]);
}

async function rerunMatches() {
  const result = await store.runMatches();
  ElMessage.success(`重新匹配完成：新增 ${result.created} 条，更新 ${result.updated} 条，跳过 ${result.skipped} 条`);
  await loadAll();
}

async function draftVisibleNotices() {
  if (!draftableItems.value.length) {
    ElMessage.warning("当前筛选没有可生成通知的匹配");
    return;
  }
  const result = await store.draftNotices(draftableItems.value.slice(0, 50));
  ElMessage.success(`草稿生成完成：成功 ${result.drafted} 条，失败 ${result.failed} 条`);
  noticeFilters.status = "drafted";
  await loadAll();
}

async function sendNotice(row: {match_id: number; target: "cargo" | "driver"; status: string}) {
  if (!["drafted", "failed"].includes(row.status)) {
    ElMessage.warning("只有草稿或发送失败的通知可以发送");
    return;
  }
  const result = await store.sendNotices([noticeActionItem(row)]);
  if (result.sent) {
    ElMessage.success("企微通知已发送");
    noticeFilters.status = "sent";
  } else {
    ElMessage.error(result.results[0]?.error || "企微通知发送失败");
    noticeFilters.status = "failed";
  }
  await loadAll();
}

async function refreshNotice(row: {match_id: number; target: "cargo" | "driver"}) {
  const result = await store.draftNotices([noticeActionItem(row)]);
  if (result.drafted) {
    ElMessage.success("通知内容已刷新");
    noticeFilters.status = "drafted";
  } else {
    ElMessage.error(result.results[0]?.error || "通知刷新失败");
  }
  await loadAll();
}

async function markNoticeManualSent(row: {match_id: number; target: "cargo" | "driver"; status: string}) {
  if (row.status === "blocked") {
    ElMessage.warning("通知受限时需要先补齐业务资料或客户身份");
    return;
  }
  const label = row.target === "cargo" ? "货主" : "司机";
  let value = "";
  try {
    const promptResult = await ElMessageBox.prompt(`确认 ${label} 已通过电话或私微收到这条匹配通知？`, "人工已通知", {
      confirmButtonText: "确认标记",
      cancelButtonText: "取消",
      inputPlaceholder: "备注，可留空",
      inputType: "textarea",
    });
    value = promptResult.value;
  } catch {
    return;
  }
  const result = await store.markNoticesManualSent([noticeActionItem(row)], value || undefined);
  if (result.marked) {
    ElMessage.success("已标记人工通知");
    noticeFilters.status = "sent";
  } else {
    ElMessage.error(result.results[0]?.error || "人工标记失败");
  }
  await loadAll();
}

async function copyReplyPrompt(content: string | null | undefined) {
  const text = String(content || "").trim();
  if (!text) return;
  try {
    await navigator.clipboard.writeText(text);
    ElMessage.success("已复制追问话术");
  } catch {
    ElMessage.warning("复制失败，请手动选中文字");
  }
}

function applyRouteQuery() {
  const queryKeys = ["q", "status", "action", "notice", "sort", "min_score"] as const;
  queryKeys.forEach((key) => {
    const value = route.query[key];
    filters[key] = typeof value === "string" ? value : defaultFilters[key];
  });
}

onMounted(() => {
  applyRouteQuery();
  loadAll().catch((error) => ElMessage.error(error.message));
});

watch(
  () => route.query,
  () => {
    applyRouteQuery();
    loadAll().catch((error) => ElMessage.error(error.message));
  },
);
</script>

<template>
  <section class="page-section matches-page">
    <section class="matches-hero">
      <div>
        <p class="eyebrow">今日调度台</p>
        <h3>匹配调度</h3>
        <p>复核货源和车源的推荐关系，处理坐标、通知草稿和下一步调度动作。</p>
      </div>
      <div class="section-actions">
        <el-button :icon="Refresh" :loading="store.working" @click="rerunMatches">重新匹配</el-button>
        <el-button :icon="Tickets" :loading="store.working" @click="draftVisibleNotices">给当前匹配生成通知</el-button>
      </div>
    </section>

    <div class="matches-stats">
      <div class="matches-stat">
        <span>当前匹配</span>
        <strong>{{ statText(matchStats.total, matchesLoaded, store.loadingMatches) }}</strong>
      </div>
      <div class="matches-stat success">
        <span>高分推荐</span>
        <strong>{{ statText(matchStats.highScore, matchesLoaded, store.loadingMatches) }}</strong>
      </div>
      <div class="matches-stat warning">
        <span>可生成草稿</span>
        <strong>{{ statText(matchStats.draftable, matchesLoaded, store.loadingMatches) }}</strong>
      </div>
      <div class="matches-stat">
        <span>通知队列</span>
        <strong>{{ statText(matchStats.notices, noticesLoaded, store.loadingNotices) }}</strong>
      </div>
    </div>

    <section class="matches-panel">
      <div class="matches-panel-head">
        <div>
          <p class="eyebrow">推荐卡片</p>
          <h3>匹配列表</h3>
          <span v-if="store.loadingMatches && !matchesLoaded">正在加载匹配列表</span>
          <span v-else>当前筛选可生成 {{ draftableItems.length }} 条通知草稿</span>
        </div>
        <el-button tag="a" :href="`/api/admin/export/matches?${buildMatchParams().toString()}`" :icon="Download">导出</el-button>
      </div>
      <div class="match-filter-bar">
        <el-input v-model="filters.q" clearable placeholder="搜索线路/货物/司机/车牌" @keyup.enter="loadAll" />
        <el-select v-model="filters.status" @change="loadAll">
          <el-option v-for="[value, label] in statusOptions" :key="value" :value="value" :label="label" />
        </el-select>
        <el-select v-model="filters.action" clearable placeholder="下一步" @change="loadAll">
          <el-option v-for="[value, label] in actionOptions" :key="value" :value="value" :label="label" />
        </el-select>
        <el-select v-model="filters.notice" clearable placeholder="通知状态" @change="loadAll">
          <el-option value="unnotified" label="未通知" />
          <el-option value="blocked" label="不可通知" />
          <el-option value="drafted" label="有草稿" />
          <el-option value="failed" label="发送失败" />
          <el-option value="partial_sent" label="部分已通知" />
          <el-option value="sent" label="已发送" />
        </el-select>
        <el-input-number
          v-model="minScoreValue"
          class="match-score-filter"
          :min="0"
          :max="100"
          :step="5"
          controls-position="right"
          placeholder="最低分"
          @change="loadAll"
        />
        <el-button type="primary" @click="loadAll">筛选</el-button>
        <span class="count-text">{{ store.loadingMatches && !matchesLoaded ? "加载中" : `${store.matches.length} 条` }}</span>
      </div>

      <div class="match-card-grid-vue" v-loading="store.loadingMatches">
        <article v-for="match in store.matches" :key="match.id" class="match-card-vue" :class="`score-${scoreTone(match.score)}`">
          <div class="match-card-vue-head">
            <el-tag :type="statusType(match.status)">{{ statusLabel(match.status) }}</el-tag>
            <strong>{{ matchSummary(match).route }}</strong>
            <span class="match-score">{{ Number(match.score || 0).toFixed(0) }} 分</span>
          </div>
          <div class="match-action-strip">
            <el-tag :type="actionTagType(actionAdvice(match).tone)" effect="light">
              {{ actionAdvice(match).label || "候选可看" }}
            </el-tag>
            <span>{{ actionAdvice(match).detail || dispatchAdvice(match).summary || match.reason || "待人工复核" }}</span>
          </div>
          <div class="match-summary-block">
            <span>货源</span>
            <p>{{ matchSummary(match).cargo }}</p>
          </div>
          <div class="match-summary-block">
            <span>车源</span>
            <p>{{ matchSummary(match).driver }}</p>
          </div>
          <div class="match-readiness">
            <div class="match-readiness-head">
              <span>{{ completionStatus(match) }}</span>
              <small>{{ match.match_summary?.geo_quality_label || "地图待判断" }}</small>
            </div>
            <div class="match-progress-row">
              <span>货源</span>
              <el-progress :percentage="completionPercent(match, 'cargo')" :stroke-width="7" :show-text="false" />
              <strong>{{ completionPercent(match, "cargo") }}%</strong>
            </div>
            <div class="match-progress-row">
              <span>车源</span>
              <el-progress :percentage="completionPercent(match, 'vehicle')" :stroke-width="7" :show-text="false" />
              <strong>{{ completionPercent(match, "vehicle") }}%</strong>
            </div>
            <div v-if="missingFields(match, 'cargo').length || missingFields(match, 'vehicle').length" class="match-missing-row">
              <el-tag v-for="field in missingFields(match, 'cargo')" :key="`cargo-${field}`" type="warning" effect="plain">
                货源缺{{ field }}
              </el-tag>
              <el-tag v-for="field in missingFields(match, 'vehicle')" :key="`vehicle-${field}`" type="warning" effect="plain">
                车源缺{{ field }}
              </el-tag>
            </div>
            <div v-if="replyPrompts(match).length" class="match-reply-prompts">
              <div v-for="prompt in replyPrompts(match)" :key="`${match.id}-${prompt.target}`" class="match-reply-prompt">
                <span>{{ prompt.label || (prompt.target === "driver" ? "司机" : "货主") }}</span>
                <p>{{ prompt.content }}</p>
                <el-tooltip content="复制追问话术">
                  <el-button :icon="CopyDocument" circle size="small" @click="copyReplyPrompt(prompt.content)" />
                </el-tooltip>
              </div>
            </div>
          </div>
          <div class="match-advice-box">
            <strong>{{ dispatchAdvice(match).summary || "候选匹配，需要人工判断" }}</strong>
            <p v-if="(dispatchAdvice(match).risks || []).length">
              风险：{{ (dispatchAdvice(match).risks || []).slice(0, 2).join("；") }}
            </p>
            <p v-if="(dispatchAdvice(match).next_steps || []).length">
              下一步：{{ (dispatchAdvice(match).next_steps || []).slice(0, 2).join("；") }}
            </p>
          </div>
          <div class="match-chip-row">
            <el-tag v-for="item in noticeTargets(match)" :key="item.target" :type="['blocked', 'failed'].includes(item.status) ? 'danger' : 'info'">
              {{ item.label }} {{ noticeLabel(item.status) }}
            </el-tag>
          </div>
          <small>更新 {{ fmtDate(match.updated_at) }}</small>
        </article>
        <el-empty v-if="!store.loadingMatches && matchesLoaded && !store.matches.length" description="暂无匹配" />
      </div>
    </section>

    <section class="match-notice-panel">
      <div class="matches-panel-head">
        <div>
          <p class="eyebrow">通知处理</p>
          <h3>草稿与发送</h3>
          <span>复核货主和司机的通知草稿、失败原因与受限状态</span>
        </div>
        <el-button tag="a" :href="`/api/admin/export/match-notices?${buildNoticeParams().toString()}`" :icon="Download">导出</el-button>
      </div>
      <div class="notice-filter-bar">
        <el-select v-model="noticeFilters.status" clearable placeholder="全部通知" @change="loadAll">
          <el-option value="drafted" label="待发送草稿" />
          <el-option value="stale" label="需刷新" />
          <el-option value="failed" label="发送失败" />
          <el-option value="blocked" label="通知受限" />
          <el-option value="unnotified" label="未生成" />
          <el-option value="sent" label="已发送" />
        </el-select>
        <el-select v-model="noticeFilters.target" clearable placeholder="全部对象" @change="loadAll">
          <el-option value="cargo" label="货主" />
          <el-option value="driver" label="司机" />
        </el-select>
        <span class="count-text">{{ store.loadingNotices && !noticesLoaded ? "加载中" : `${store.notices.length} 条` }}</span>
      </div>
      <el-table class="match-notice-table" :data="store.notices" v-loading="store.loadingNotices" :row-key="noticeRowKey" height="360">
        <el-table-column label="匹配" width="90" prop="match_id" />
        <el-table-column label="对象" width="90">
          <template #default="{row}">{{ row.target === "cargo" ? "货主" : "司机" }}</template>
        </el-table-column>
        <el-table-column label="状态" width="110">
          <template #default="{row}"><el-tag>{{ noticeLabel(row.status) }}</el-tag></template>
        </el-table-column>
        <el-table-column label="客户" min-width="150">
          <template #default="{row}">{{ row.customer_name || row.customer_phone || "-" }}</template>
        </el-table-column>
        <el-table-column label="线路" min-width="180" prop="cargo_route" />
        <el-table-column label="内容/原因" min-width="260">
          <template #default="{row}">{{ row.content || row.block_reason || row.last_error || "-" }}</template>
        </el-table-column>
        <el-table-column label="操作" width="190" fixed="right">
          <template #default="{row}">
            <div class="notice-action-buttons">
              <el-button
                size="small"
                type="primary"
                :icon="Promotion"
                :loading="store.working"
                :disabled="!['drafted', 'failed', 'stale'].includes(row.status)"
                @click="row.status === 'stale' ? refreshNotice(row) : sendNotice(row)"
              >
                {{ row.status === "stale" ? "刷新" : row.status === "failed" ? "重试" : "发送" }}
              </el-button>
              <el-button
                size="small"
                :icon="Check"
                :loading="store.working"
                :disabled="row.status === 'blocked'"
                @click="markNoticeManualSent(row)"
              >
                人工
              </el-button>
            </div>
          </template>
        </el-table-column>
      </el-table>
    </section>
  </section>
</template>
