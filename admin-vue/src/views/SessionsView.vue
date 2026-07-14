<script setup lang="ts">
import {
  ArrowRight,
  Box,
  Calendar,
  Coin,
  Download,
  EditPen,
  Goods,
  Message,
  OfficeBuilding,
  Refresh,
  ScaleToOriginal,
  Search,
  Tickets,
  Timer,
  UploadFilled,
  Van,
} from "@element-plus/icons-vue";
import {ElMessage, ElMessageBox} from "element-plus";
import {computed, onMounted, reactive} from "vue";
import {useRoute} from "vue-router";

import type {BusinessSession} from "@/api/workflow";
import {useWorkflowStore} from "@/stores/workflow";
import {fmtDate} from "@/utils/format";

const route = useRoute();
const store = useWorkflowStore();
const filters = reactive({
  session_type: "",
  status: "",
  q: "",
});

const sessionTypeOptions = [
  ["cargo", "货源"],
  ["driver", "车源"],
];

const sessionStatusOptions = [
  ["collecting", "收集中"],
  ["ready", "已就绪"],
  ["closed", "已关闭"],
];

const readySessionIds = computed(() => store.sessions.filter((item) => item.status === "ready").map((item) => item.id));
const sessionStats = computed(() => {
  const sessions = store.sessions;
  return {
    total: sessions.length,
    ready: sessions.filter((item) => item.status === "ready").length,
    collecting: sessions.filter((item) => item.status === "collecting").length,
    avgCompletion: sessions.length
      ? Math.round(sessions.reduce((sum, item) => sum + (item.completion_percent || 0), 0) / sessions.length)
      : 0,
  };
});

function typeLabel(value: string) {
  return sessionTypeOptions.find(([key]) => key === value)?.[1] || value;
}

function statusLabel(value: string) {
  return sessionStatusOptions.find(([key]) => key === value)?.[1] || value;
}

function sessionSummary(session: BusinessSession) {
  const state = session.state || {};
  const parts = [
    state.from_city && state.to_city ? `${state.from_city} -> ${state.to_city}` : null,
    state.goods_name,
    state.weight_ton ? `${state.weight_ton} 吨` : null,
    [state.truck_length, state.truck_type].filter(Boolean).join(" "),
  ].filter(Boolean);
  return parts.join(" / ") || session.last_message_content || `会话 #${session.id}`;
}

function stateText(session: BusinessSession, key: string, fallback = "未填") {
  const value = session.state?.[key];
  if (value === null || value === undefined || value === "") return fallback;
  return String(value);
}

function tonText(value: unknown, fallback = "0") {
  if (value === null || value === undefined || value === "") return fallback;
  return `${value} 吨`;
}

function mainAmount(session: BusinessSession) {
  const state = session.state || {};
  return session.session_type === "driver"
    ? tonText(state.capacity_ton || state.weight_ton, "0")
    : tonText(state.weight_ton || state.capacity_ton, "0");
}

function netWeightText(session: BusinessSession) {
  const value = session.state?.net_weight_ton || session.state?.weight_ton || session.state?.capacity_ton;
  return value ? `${value} 吨${session.state?.net_weight_ton ? "" : "(待确认)"}` : "未填";
}

function differenceText(session: BusinessSession) {
  const value = session.state?.weight_diff_ton || session.state?.difference_ton;
  return value ? `${value} 吨` : "未填";
}

function deductionText(session: BusinessSession) {
  const value = session.state?.deduction_ton || session.state?.tare_deduction_ton;
  return value ? `${value} 吨` : "未填";
}

function missingLabel(field: string) {
  const labels: Record<string, string> = {
    from_city: "去向",
    to_city: "去向",
    truck_length: "车长",
    truck_type: "车型",
    goods_name: "品名",
    weight_ton: "重量",
    plate_number: "车号",
    factory_name: "厂家",
  };
  return labels[field] || field;
}

function buildParams() {
  const params = new URLSearchParams({limit: "200"});
  if (filters.status) params.set("status", filters.status);
  if (filters.session_type) params.set("session_type", filters.session_type);
  if (filters.q) params.set("q", filters.q);
  return params;
}

async function loadSessions() {
  await store.loadSessions(buildParams());
}

async function showReplyDraft(session: BusinessSession) {
  const draft = await store.getSessionDraft(session.id);
  await ElMessageBox.alert(draft.content, `追问草稿：${session.customer_name || session.customer_phone || session.customer_id}`, {
    confirmButtonText: "知道了",
  });
}

async function commitOne(session: BusinessSession) {
  const result = await store.commitOne(session.id);
  ElMessage.success(`${result.created ? "已新增" : "已更新"}${result.entity_type === "driver" ? "车源" : "货源"} #${result.entity_id}`);
  await loadSessions();
}

async function commitReady() {
  if (!readySessionIds.value.length) {
    ElMessage.warning("当前筛选没有已就绪会话");
    return;
  }
  const result = await store.commitReady(readySessionIds.value);
  ElMessage.success(`批量落单完成：成功 ${result.committed} 条，失败 ${result.failed} 条`);
  await loadSessions();
}

onMounted(() => {
  if (typeof route.query.q === "string") filters.q = route.query.q;
  loadSessions().catch((error) => ElMessage.error(error.message));
});
</script>

<template>
  <section class="page-section sessions-page">
    <div class="sessions-hero">
      <div>
        <p class="eyebrow">业务状态</p>
        <h3>会话中心</h3>
        <p>把企微消息沉淀成可处理队列，优先补齐关键字段，再把已就绪会话落成货源或车源。</p>
      </div>
      <div class="section-actions">
        <el-button tag="a" :href="`/api/admin/export/sessions?${buildParams().toString()}`" :icon="Download">导出</el-button>
        <el-button :icon="UploadFilled" :loading="store.working" @click="commitReady">批量落单</el-button>
        <el-button :icon="Refresh" :loading="store.loadingSessions" @click="loadSessions">刷新</el-button>
      </div>
    </div>

    <div class="sessions-stats">
      <div class="sessions-stat">
        <span>当前会话</span>
        <strong>{{ sessionStats.total }}</strong>
        <small>来自消息识别</small>
      </div>
      <div class="sessions-stat success">
        <span>可落单</span>
        <strong>{{ sessionStats.ready }}</strong>
        <small>可批量处理</small>
      </div>
      <div class="sessions-stat">
        <span>收集中</span>
        <strong>{{ sessionStats.collecting }}</strong>
        <small>等待补字段</small>
      </div>
      <div class="sessions-stat">
        <span>平均完整度</span>
        <strong>{{ sessionStats.avgCompletion }}%</strong>
        <small>字段提取质量</small>
      </div>
    </div>

    <section class="sessions-panel">
      <div class="sessions-panel-head">
        <div>
          <strong>会话队列</strong>
          <p>{{ readySessionIds.length ? `${readySessionIds.length} 条已就绪，可批量落单` : "优先补齐缺字段后再落单" }}</p>
        </div>
        <span class="count-text">{{ store.sessions.length }} 条</span>
      </div>

      <div class="session-filter-bar">
        <el-select v-model="filters.session_type" clearable placeholder="全部类型" @change="loadSessions">
          <el-option v-for="[value, label] in sessionTypeOptions" :key="value" :value="value" :label="label" />
        </el-select>
        <el-select v-model="filters.status" clearable placeholder="全部状态" @change="loadSessions">
          <el-option v-for="[value, label] in sessionStatusOptions" :key="value" :value="value" :label="label" />
        </el-select>
        <el-input v-model="filters.q" clearable placeholder="客户、电话、缺字段" :prefix-icon="Search" @keyup.enter="loadSessions" />
        <el-button type="primary" :icon="Search" @click="loadSessions">筛选</el-button>
      </div>

      <div class="session-card-grid" v-loading="store.loadingSessions">
        <article v-for="session in store.sessions" :key="session.id" class="session-card">
          <div class="session-card-head">
            <div class="session-main-amount">
              <span class="session-type-orb">
                <Van v-if="session.session_type === 'driver'" />
                <Box v-else />
              </span>
              <strong>{{ mainAmount(session) }}</strong>
            </div>
            <div class="session-card-tags">
              <span class="session-pill type">
                <Van v-if="session.session_type === 'driver'" />
                <Box v-else />
                {{ typeLabel(session.session_type) }}
              </span>
              <span :class="['session-pill', session.status === 'ready' ? 'ready' : 'collecting']">
                {{ statusLabel(session.status) }}
              </span>
            </div>
          </div>

          <div class="session-route-line">
            <strong>{{ stateText(session, "from_city", "起点待确认") }}</strong>
            <ArrowRight />
            <strong>{{ stateText(session, "to_city", "终点待确认") }}</strong>
            <span>{{ sessionSummary(session) }}</span>
          </div>

          <div class="session-field-grid">
            <div class="session-field">
              <Calendar />
              <span>卸日期：</span>
              <strong>{{ stateText(session, "date", "未填") }}</strong>
            </div>
            <div class="session-field">
              <Tickets />
              <span>车号：</span>
              <strong>{{ stateText(session, "plate_number", "未填") }}</strong>
            </div>
            <div class="session-field">
              <OfficeBuilding />
              <span>厂：</span>
              <strong>{{ stateText(session, "factory_name", stateText(session, "to_city")) }}</strong>
            </div>
            <div class="session-field">
              <Goods />
              <span>净重：</span>
              <strong>{{ netWeightText(session) }}</strong>
            </div>
            <div class="session-field">
              <ScaleToOriginal />
              <span>差值：</span>
              <strong>{{ differenceText(session) }}</strong>
            </div>
            <div class="session-field">
              <Coin />
              <span>扣杂：</span>
              <strong>{{ deductionText(session) }}</strong>
            </div>
          </div>

          <div class="session-progress-row">
            <span>完整度</span>
            <div class="session-progress-track">
              <i :style="{width: `${session.completion_percent || 0}%`}"></i>
            </div>
            <strong>{{ session.completion_percent || 0 }}%</strong>
          </div>

          <div class="session-missing-fields">
            <span>需补充信息：</span>
            <strong v-if="!(session.missing_fields || []).length" class="session-complete">字段完整</strong>
            <button v-for="field in session.missing_fields || []" :key="field" class="session-missing-pill" type="button">
              {{ missingLabel(field) }}
            </button>
          </div>

          <div class="session-suggestion">
            <div>
              <span><Message /> 建议追问</span>
              <p>{{ session.suggested_reply || session.last_message_content || "暂无追问建议" }}</p>
            </div>
            <EditPen />
          </div>

          <div class="session-card-foot">
            <small><Timer />{{ fmtDate(session.updated_at) }}</small>
            <div>
              <el-button text type="primary" :icon="Message" @click="showReplyDraft(session)">追问</el-button>
              <el-button v-if="session.status === 'ready'" text type="primary" :icon="UploadFilled" @click="commitOne(session)">
                落单
              </el-button>
              <el-button text disabled :icon="EditPen">编辑</el-button>
            </div>
          </div>
        </article>
        <el-empty v-if="!store.loadingSessions && !store.sessions.length" description="暂无会话" />
      </div>
    </section>
  </section>
</template>
