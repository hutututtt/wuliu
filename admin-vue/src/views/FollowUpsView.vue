<script setup lang="ts">
import {
  Bell,
  Check,
  Connection,
  CopyDocument,
  Download,
  EditPen,
  Flag,
  Message,
  Refresh,
  RefreshLeft,
  Search,
  Tickets,
  User,
  Van,
} from "@element-plus/icons-vue";
import {ElMessage} from "element-plus";
import {computed, onMounted, reactive} from "vue";
import {useRouter} from "vue-router";

import type {FollowUp} from "@/api/dispatch";
import {useDispatchStore} from "@/stores/dispatch";
import {fmtDate} from "@/utils/format";
import {autoReplyState, autoReplySuggestedText} from "@/utils/followUp";

const router = useRouter();
const store = useDispatchStore();
const filters = reactive({
  q: "",
  status: "open",
  follow_type: "",
  due: "",
});

const typeLabels: Record<string, string> = {
  session_missing: "补资料",
  auto_reply: "自动追问",
  session_ready: "待落单",
  match_confirmed: "成交跟进",
  match_cancellation: "运输变更",
  notice_blocked: "通知受限",
  reply_failed: "回复失败",
  manual: "人工事项",
};

const typeOrder = [
  "match_cancellation",
  "auto_reply",
  "session_missing",
  "session_ready",
  "match_confirmed",
  "notice_blocked",
  "reply_failed",
  "manual",
];

const queueCards = [
  {
    key: "exceptions",
    label: "追问兜底",
    hint: "自动追问草稿/失败、通知/回复受限、运输变更",
    types: ["match_cancellation", "auto_reply", "notice_blocked", "reply_failed"],
    tone: "danger",
  },
  {
    key: "missing",
    label: "资料补齐",
    hint: "货源/车源缺字段，先补再落单",
    types: ["session_missing"],
    tone: "warning",
  },
  {
    key: "ready",
    label: "可落单",
    hint: "会话资料已收齐，进入货源/车源与匹配",
    types: ["session_ready"],
    tone: "success",
  },
  {
    key: "confirmed",
    label: "成交推进",
    hint: "双方确认后跟装车、到场、在途",
    types: ["match_confirmed"],
    tone: "primary",
  },
];

const followedTypes = computed(() => {
  const known = new Set(typeOrder);
  const fromData = store.followUps.map((item) => item.follow_type).filter((item) => item && !known.has(item));
  return [...typeOrder, ...Array.from(new Set(fromData))];
});

const openFollowUps = computed(() => store.followUps.filter((item) => item.status === "open"));
const sortedFollowUps = computed(() => [...store.followUps].sort(compareFollowUps));

const followStats = computed(() => {
  const now = Date.now();
  const items = store.followUps;
  return {
    total: items.length,
    open: items.filter((item) => item.status === "open").length,
    overdue: items.filter((item) => item.status === "open" && dueTime(item) !== null && dueTime(item)! < now).length,
    ready: items.filter((item) => item.status === "open" && item.follow_type === "session_ready").length,
  };
});

const queueStats = computed(() =>
  queueCards.map((card) => ({
    ...card,
    count: openFollowUps.value.filter((item) => card.types.includes(item.follow_type)).length,
  })),
);

function typeLabel(value: string) {
  return typeLabels[value] || value || "-";
}

function followUpTypeLabel(row: FollowUp) {
  if (row.follow_type === "auto_reply") return autoReplyState(row).label;
  return typeLabel(row.follow_type);
}

function dueTime(row: Pick<FollowUp, "due_at">) {
  if (!row.due_at) return null;
  const value = new Date(row.due_at).getTime();
  return Number.isNaN(value) ? null : value;
}

function isOverdue(row: FollowUp) {
  const value = dueTime(row);
  return row.status === "open" && value !== null && value < Date.now();
}

function compareFollowUps(a: FollowUp, b: FollowUp) {
  if (a.status !== b.status) return a.status === "open" ? -1 : 1;
  const overdueDiff = Number(isOverdue(b)) - Number(isOverdue(a));
  if (overdueDiff) return overdueDiff;
  const dueA = dueTime(a) ?? Number.POSITIVE_INFINITY;
  const dueB = dueTime(b) ?? Number.POSITIVE_INFINITY;
  if (dueA !== dueB) return dueA - dueB;
  const orderA = typeOrder.indexOf(a.follow_type);
  const orderB = typeOrder.indexOf(b.follow_type);
  const scoreA = orderA >= 0 ? orderA : typeOrder.length;
  const scoreB = orderB >= 0 ? orderB : typeOrder.length;
  if (scoreA !== scoreB) return scoreA - scoreB;
  return b.id - a.id;
}

function parseContext(row: FollowUp) {
  const content = row.content || "";
  const sessionId = content.match(/business_session:(\d+)/)?.[1] || null;
  const matchId = content.match(/match:(\d+):/)?.[1] || row.title.match(/匹配#(\d+)/)?.[1] || null;
  const missingFields = content.match(/缺失字段：([^\n]+)/)?.[1] || null;
  const replyAdvice = content.match(/建议追问：([^\n]+)/)?.[1] || null;
  const sendAdvice = autoReplySuggestedText(row);
  const source = content.match(/来源：([^\n]+)/)?.[1] || null;
  const messageId = content.match(/消息ID：([^\n]+)/)?.[1] || null;
  const reason = content.match(/原因：([^\n]+)/)?.[1] || null;
  return {sessionId, matchId, missingFields, replyAdvice, sendAdvice, source, messageId, reason};
}

function cleanContent(row: FollowUp) {
  const content = row.content || "";
  const lines = content
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => {
      if (!line) return false;
      return !/^business_session[:_]/.test(line) && !/^match:\d+:/.test(line) && !/^auto_reply:/.test(line);
    });
  return lines.join("\n") || "暂无跟进内容";
}

function customerName(row: FollowUp) {
  return row.customer_name || row.customer_phone || `客户 #${row.customer_id}`;
}

function customerSearchTerm(row: FollowUp) {
  return row.customer_phone || row.customer_name || "";
}

function businessAction(row: FollowUp) {
  if (row.follow_type === "session_ready") return "去会话中心落单";
  if (row.follow_type === "session_missing") return "去会话中心补资料";
  if (row.follow_type === "auto_reply") return autoReplyState(row).action;
  if (row.follow_type === "match_confirmed") return "去匹配调度跟进";
  if (row.follow_type === "match_cancellation") return "去匹配调度改派";
  if (["notice_blocked", "reply_failed"].includes(row.follow_type)) return "去消息/通知处理";
  return "查看客户上下文";
}

function canCloseDirectly(row: FollowUp) {
  return row.follow_type !== "session_ready";
}

function canSendAutoReply(row: FollowUp) {
  const state = autoReplyState(row);
  return (
    row.status === "open"
    && row.follow_type === "auto_reply"
    && ["draft", "match_draft", "failed"].includes(state.kind)
    && Boolean(autoReplySuggestedText(row))
  );
}

function treatmentHint(row: FollowUp) {
  const context = parseContext(row);
  if (row.follow_type === "session_missing") return context.missingFields ? `需要补：${context.missingFields}` : "补齐关键字段后再落单";
  if (row.follow_type === "auto_reply") {
    const state = autoReplyState(row);
    if (state.kind === "match_draft" && context.missingFields) return `匹配补资料：${context.missingFields}`;
    if (state.kind === "draft" && context.missingFields) return `追问草稿：${context.missingFields}`;
    return state.hint;
  }
  if (row.follow_type === "session_ready") return "资料已完整，落成货源/车源后会触发匹配";
  if (row.follow_type === "match_confirmed") return "确认装车、车辆到位、装卸联系人和在途状态";
  if (row.follow_type === "match_cancellation") return context.reason ? `先确认变更原因：${context.reason}` : "确认改派、取消或结算口径";
  if (row.follow_type === "notice_blocked") {
    if (context.replyAdvice) return context.missingFields ? `先追问：${context.missingFields}` : "先按建议追问补齐业务资料";
    return "先补客户企微身份或改走人工通知";
  }
  if (row.follow_type === "reply_failed") return "检查客服会话状态，必要时请客户先发消息";
  return "结合客户最近消息判断下一步";
}

function cardTone(row: FollowUp) {
  if (row.follow_type === "auto_reply") return autoReplyState(row).tone;
  if (isOverdue(row) || ["match_cancellation", "notice_blocked", "reply_failed"].includes(row.follow_type)) return "danger";
  if (row.follow_type === "session_missing") return "warning";
  if (row.follow_type === "session_ready") return "success";
  if (row.follow_type === "match_confirmed") return "primary";
  return "default";
}

function iconFor(row: FollowUp) {
  if (row.follow_type === "session_ready") return Tickets;
  if (row.follow_type === "match_confirmed" || row.follow_type === "match_cancellation") return Connection;
  if (row.follow_type === "session_missing" || row.follow_type === "auto_reply") return Message;
  if (row.follow_type === "manual") return EditPen;
  return Bell;
}

function setQueueFilter(types: string[]) {
  filters.status = "open";
  filters.follow_type = types.length === 1 ? types[0] : "";
  filters.due = "";
  loadFollowUps().catch((error) => ElMessage.error(error.message));
}

function buildParams() {
  const params = new URLSearchParams({limit: "300"});
  if (filters.q) params.set("q", filters.q);
  if (filters.status) params.set("status", filters.status);
  if (filters.follow_type) params.set("follow_type", filters.follow_type);
  if (filters.due) params.set("due", filters.due);
  return params;
}

async function loadFollowUps() {
  await store.loadFollowUps(buildParams());
}

async function patchFollowUp(id: number, status: "open" | "done") {
  await store.patchFollowUp(id, status);
  ElMessage.success(status === "done" ? "跟进已完成" : "跟进已重开");
  await loadFollowUps();
}

function goCustomer(row: FollowUp) {
  const q = customerSearchTerm(row);
  router.push({path: "/customers", query: q ? {q} : {}});
}

function goBusiness(row: FollowUp) {
  const q = customerSearchTerm(row);
  if (row.follow_type === "auto_reply") {
    const state = autoReplyState(row);
    if (state.kind === "match_draft") {
      router.push({path: "/matches", query: q ? {q} : {}});
      return;
    }
    if (state.kind === "draft") {
      router.push({path: "/sessions", query: q ? {q} : {}});
      return;
    }
    router.push({path: "/messages", query: q ? {q} : {}});
    return;
  }
  if (["session_missing", "session_ready"].includes(row.follow_type)) {
    router.push({path: "/sessions", query: q ? {q} : {}});
    return;
  }
  if (["match_confirmed", "match_cancellation", "notice_blocked"].includes(row.follow_type)) {
    router.push({path: "/matches", query: q ? {q} : {}});
    return;
  }
  router.push({path: "/messages", query: q ? {q} : {}});
}

async function copyAutoReplyText(row: FollowUp) {
  const text = autoReplySuggestedText(row);
  if (!text) return;
  try {
    await navigator.clipboard.writeText(text);
    ElMessage.success("已复制追问话术");
  } catch {
    ElMessage.warning("复制失败，请手动选中文字");
  }
}

async function sendAutoReply(row: FollowUp) {
  await store.sendAutoReplyFollowUp(row.id);
  ElMessage.success("追问已发送");
  await loadFollowUps();
}

onMounted(() => {
  loadFollowUps().catch((error) => ElMessage.error(error.message));
});
</script>

<template>
  <section class="page-section followups-page">
    <div class="followups-hero">
      <div>
        <p class="eyebrow">运营兜底台</p>
        <h3>跟进管理</h3>
        <p>把企微消息、会话补资料、落单、匹配确认和运输变更收成一个人工处理队列。</p>
      </div>
      <div class="section-actions">
        <el-button tag="a" :href="`/api/admin/export/follow-ups?${buildParams().toString()}`" :icon="Download">导出</el-button>
        <el-button :icon="Refresh" :loading="store.loadingFollowUps" @click="loadFollowUps">刷新</el-button>
      </div>
    </div>

    <div class="followups-stats">
      <div class="followups-stat">
        <span>当前队列</span>
        <strong>{{ followStats.total }}</strong>
      </div>
      <div class="followups-stat warning">
        <span>待处理</span>
        <strong>{{ followStats.open }}</strong>
      </div>
      <div class="followups-stat danger">
        <span>逾期/立即</span>
        <strong>{{ followStats.overdue }}</strong>
      </div>
      <div class="followups-stat success">
        <span>待落单</span>
        <strong>{{ followStats.ready }}</strong>
      </div>
    </div>

    <section class="followup-queue-strip">
      <button
        v-for="card in queueStats"
        :key="card.key"
        type="button"
        :class="['followup-queue-card', card.tone]"
        @click="setQueueFilter(card.types)"
      >
        <span>{{ card.label }}</span>
        <strong>{{ card.count }}</strong>
        <small>{{ card.hint }}</small>
      </button>
    </section>

    <section class="followups-panel">
      <div class="followups-panel-head">
        <div>
          <strong>人工处理队列</strong>
          <p>{{ filters.status === "open" ? "按异常、逾期、业务阶段排序，先处理会阻塞流程的事项" : "查看已闭环的跟进记录" }}</p>
        </div>
        <span class="count-text">{{ store.followUps.length }} 条</span>
      </div>

      <div class="followup-filter-bar">
        <el-input v-model="filters.q" clearable placeholder="客户/电话/线路/匹配号" :prefix-icon="Search" @keyup.enter="loadFollowUps" />
        <el-select v-model="filters.status" clearable placeholder="全部状态" @change="loadFollowUps">
          <el-option value="open" label="待处理" />
          <el-option value="done" label="已完成" />
        </el-select>
        <el-select v-model="filters.follow_type" clearable placeholder="全部场景" @change="loadFollowUps">
          <el-option v-for="value in followedTypes" :key="value" :value="value" :label="typeLabel(value)" />
        </el-select>
        <el-select v-model="filters.due" clearable placeholder="全部时间" @change="loadFollowUps">
          <el-option value="overdue" label="逾期/立即" />
          <el-option value="scheduled" label="有跟进时间" />
          <el-option value="unscheduled" label="未设置时间" />
        </el-select>
        <el-button type="primary" @click="loadFollowUps">筛选</el-button>
      </div>

      <div class="followup-card-grid" v-loading="store.loadingFollowUps">
        <article
          v-for="row in sortedFollowUps"
          :key="row.id"
          :class="['followup-card', `tone-${cardTone(row)}`, {overdue: isOverdue(row)}]"
        >
          <div class="followup-card-head">
            <div class="followup-title-line">
              <span class="followup-type-icon">
                <component :is="iconFor(row)" />
              </span>
              <div>
                <strong>{{ row.title }}</strong>
                <p>{{ customerName(row) }}</p>
              </div>
            </div>
            <div class="followup-tags">
              <el-tag effect="plain">{{ followUpTypeLabel(row) }}</el-tag>
              <el-tag :type="row.status === 'open' ? 'warning' : 'success'">{{ row.status === "open" ? "待处理" : "已完成" }}</el-tag>
              <el-tag v-if="isOverdue(row)" type="danger">立即</el-tag>
            </div>
          </div>

          <div class="followup-business-context">
            <div>
              <Flag />
              <span>处置建议</span>
              <strong>{{ treatmentHint(row) }}</strong>
            </div>
            <div v-if="parseContext(row).sessionId">
              <Tickets />
              <span>会话</span>
              <strong>#{{ parseContext(row).sessionId }}</strong>
            </div>
            <div v-if="parseContext(row).matchId">
              <Connection />
              <span>匹配</span>
              <strong>#{{ parseContext(row).matchId }}</strong>
            </div>
            <div v-if="parseContext(row).sendAdvice">
              <Message />
              <span>话术</span>
              <strong>{{ autoReplyState(row).kind === "failed" ? "待人工发" : "待发送" }}</strong>
            </div>
            <div v-if="parseContext(row).messageId && parseContext(row).messageId !== '-'">
              <Message />
              <span>消息</span>
              <strong>#{{ parseContext(row).messageId }}</strong>
            </div>
          </div>

          <p class="followup-content">{{ cleanContent(row) }}</p>

          <div class="followup-time-row">
            <span>跟进 {{ fmtDate(row.due_at) || "未设置" }}</span>
            <span>更新 {{ fmtDate(row.updated_at) || "-" }}</span>
            <span v-if="row.completed_at">完成 {{ fmtDate(row.completed_at) }}</span>
          </div>

          <div class="followup-card-foot">
            <el-button text :icon="User" @click="goCustomer(row)">客户</el-button>
            <el-button text type="primary" :icon="Van" @click="goBusiness(row)">{{ businessAction(row) }}</el-button>
            <el-button
              v-if="autoReplySuggestedText(row)"
              text
              type="primary"
              :icon="CopyDocument"
              @click="copyAutoReplyText(row)"
            >
              复制话术
            </el-button>
            <el-button
              v-if="canSendAutoReply(row)"
              text
              type="success"
              :icon="Message"
              :loading="store.working"
              @click="sendAutoReply(row)"
            >
              发送追问
            </el-button>
            <el-button
              v-if="row.status === 'open' && canCloseDirectly(row)"
              text
              type="primary"
              :icon="Check"
              :loading="store.working"
              @click="patchFollowUp(row.id, 'done')"
            >
              完成
            </el-button>
            <el-tag v-else-if="row.status === 'open'" effect="plain" type="info">落单后自动完成</el-tag>
            <el-button
              v-else
              text
              type="primary"
              :icon="RefreshLeft"
              :loading="store.working"
              @click="patchFollowUp(row.id, 'open')"
            >
              重开
            </el-button>
          </div>
        </article>
        <el-empty v-if="!store.loadingFollowUps && !store.followUps.length" description="暂无跟进" />
      </div>
    </section>
  </section>
</template>
