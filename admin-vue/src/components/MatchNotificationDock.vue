<script setup lang="ts">
import {
  Bell,
  CircleCheck,
  Close,
  Connection,
  Promotion,
  Refresh,
  Warning,
} from "@element-plus/icons-vue";
import {computed, onBeforeUnmount, onMounted, ref} from "vue";
import {useRouter} from "vue-router";

import {
  fetchFollowUps,
  fetchMatches,
  fetchMatchNotices,
  type FollowUp,
  type MatchNotice,
  type MatchRecord,
} from "@/api/dispatch";
import {fmtDate} from "@/utils/format";

type ReminderTone = "danger" | "warning" | "success" | "primary" | "info";

interface ReminderItem {
  key: string;
  title: string;
  detail: string;
  count: number;
  tone: ReminderTone;
  to: string;
  action: string;
  icon: typeof Warning;
  samples: string[];
}

const router = useRouter();
const open = ref(false);
const loading = ref(false);
const error = ref("");
const lastLoadedAt = ref<string | null>(null);
const failedNotices = ref<MatchNotice[]>([]);
const blockedNotices = ref<MatchNotice[]>([]);
const staleNotices = ref<MatchNotice[]>([]);
const draftedNotices = ref<MatchNotice[]>([]);
const highScoreUnnotified = ref<MatchRecord[]>([]);
const followUps = ref<FollowUp[]>([]);
let refreshTimer: number | undefined;

function params(values: Record<string, string>) {
  const result = new URLSearchParams();
  Object.entries(values).forEach(([key, value]) => {
    if (value) result.set(key, value);
  });
  return result;
}

function matchRoute(match: MatchRecord) {
  const summary = match.match_summary || {};
  return String(summary.route || summary.cargo_route || `匹配 #${match.id}`);
}

function noticeName(item: MatchNotice) {
  const target = item.target === "driver" ? "司机" : "货主";
  const name = item.customer_name || item.customer_phone || target;
  return `${target} ${name}`;
}

function followUpLabel(item: FollowUp) {
  return item.customer_name || item.customer_phone || item.title || `跟进 #${item.id}`;
}

function sampleLines<T>(items: T[], mapper: (item: T) => string) {
  return items.slice(0, 3).map(mapper).filter(Boolean);
}

const focusedFollowUps = computed(() =>
  followUps.value.filter((item) =>
    ["match_cancellation", "match_confirmed", "notice_blocked", "reply_failed"].includes(item.follow_type),
  ),
);

const reminders = computed<ReminderItem[]>(() => {
  const items: ReminderItem[] = [];
  if (failedNotices.value.length) {
    items.push({
      key: "failed",
      title: "通知发送失败",
      detail: "企微通知没有送达，先重试或改走人工触达。",
      count: failedNotices.value.length,
      tone: "danger",
      to: "/matches?notice=failed",
      action: "处理失败",
      icon: Warning,
      samples: sampleLines(failedNotices.value, (item) => `#${item.match_id} ${noticeName(item)}`),
    });
  }
  if (blockedNotices.value.length) {
    items.push({
      key: "blocked",
      title: "通知条件受限",
      detail: "客户企微身份或业务资料不足，会挡住匹配推进。",
      count: blockedNotices.value.length,
      tone: "warning",
      to: "/matches?notice=blocked",
      action: "补齐条件",
      icon: Bell,
      samples: sampleLines(blockedNotices.value, (item) => item.block_reason || `#${item.match_id} ${noticeName(item)}`),
    });
  }
  if (staleNotices.value.length) {
    items.push({
      key: "stale",
      title: "通知需刷新",
      detail: "业务资料已变化，先刷新通知内容再触达客户。",
      count: staleNotices.value.length,
      tone: "warning",
      to: "/matches?notice=stale",
      action: "去刷新",
      icon: Refresh,
      samples: sampleLines(staleNotices.value, (item) => `#${item.match_id} ${noticeName(item)}`),
    });
  }
  if (draftedNotices.value.length) {
    items.push({
      key: "drafted",
      title: "草稿待发送",
      detail: "货主或司机通知已经生成，复核后可以发出。",
      count: draftedNotices.value.length,
      tone: "primary",
      to: "/matches?notice=drafted",
      action: "去发送",
      icon: Promotion,
      samples: sampleLines(draftedNotices.value, (item) => `#${item.match_id} ${noticeName(item)}`),
    });
  }
  if (highScoreUnnotified.value.length) {
    items.push({
      key: "high-score",
      title: "高分匹配待通知",
      detail: "推荐分较高但还没触达双方，适合优先生成通知。",
      count: highScoreUnnotified.value.length,
      tone: "success",
      to: "/matches?notice=unnotified&min_score=70&sort=score",
      action: "看高分",
      icon: Connection,
      samples: sampleLines(highScoreUnnotified.value, (item) => `${matchRoute(item)} · ${Number(item.score || 0).toFixed(0)}分`),
    });
  }
  if (focusedFollowUps.value.length) {
    items.push({
      key: "followups",
      title: "匹配跟进待办",
      detail: "包含成交跟进、运输变更、通知受限和回复失败。",
      count: focusedFollowUps.value.length,
      tone: "info",
      to: "/followups?status=open",
      action: "看跟进",
      icon: Bell,
      samples: sampleLines(focusedFollowUps.value, followUpLabel),
    });
  }
  return items;
});

const totalCount = computed(() => reminders.value.reduce((sum, item) => sum + item.count, 0));
const topReminder = computed(() => reminders.value[0] || null);
const statusText = computed(() => {
  if (loading.value) return "正在刷新匹配提醒";
  if (error.value) return "提醒刷新失败";
  if (!totalCount.value) return "暂无匹配提醒";
  return `${totalCount.value} 项匹配提醒`;
});

async function loadReminders() {
  loading.value = true;
  error.value = "";
  try {
    const [failed, blocked, stale, drafted, highScore, openFollowUps] = await Promise.all([
      fetchMatchNotices(params({status: "failed", limit: "20"})),
      fetchMatchNotices(params({status: "blocked", limit: "20"})),
      fetchMatchNotices(params({status: "stale", limit: "20"})),
      fetchMatchNotices(params({status: "drafted", limit: "20"})),
      fetchMatches(params({status: "active", notice: "unnotified", min_score: "70", sort: "score", limit: "20"})),
      fetchFollowUps(params({status: "open", limit: "40"})),
    ]);
    failedNotices.value = failed;
    blockedNotices.value = blocked;
    staleNotices.value = stale;
    draftedNotices.value = drafted;
    highScoreUnnotified.value = highScore;
    followUps.value = openFollowUps;
    lastLoadedAt.value = new Date().toISOString();
  } catch (err) {
    error.value = err instanceof Error ? err.message : "匹配提醒加载失败";
  } finally {
    loading.value = false;
  }
}

function go(to: string) {
  open.value = false;
  router.push(to);
}

onMounted(() => {
  loadReminders();
  refreshTimer = window.setInterval(loadReminders, 60000);
});

onBeforeUnmount(() => {
  if (refreshTimer) window.clearInterval(refreshTimer);
});
</script>

<template>
  <div class="match-notification-dock" :class="{open}">
    <section v-if="open" class="match-notification-panel" aria-label="匹配提醒">
      <header class="match-notification-head">
        <div>
          <p class="eyebrow">调度提醒</p>
          <h3>{{ statusText }}</h3>
          <span v-if="lastLoadedAt">更新 {{ fmtDate(lastLoadedAt) }}</span>
        </div>
        <div class="match-notification-actions">
          <el-tooltip content="刷新提醒">
            <el-button :icon="Refresh" circle :loading="loading" @click="loadReminders" />
          </el-tooltip>
          <el-tooltip content="收起">
            <el-button :icon="Close" circle @click="open = false" />
          </el-tooltip>
        </div>
      </header>

      <div v-if="error" class="match-notification-error">
        <Warning />
        <span>{{ error }}</span>
      </div>

      <div v-else-if="reminders.length" class="match-notification-list">
        <article v-for="item in reminders" :key="item.key" class="match-notification-item" :class="`tone-${item.tone}`">
          <div class="match-notification-icon">
            <component :is="item.icon" />
          </div>
          <div class="match-notification-body">
            <div class="match-notification-title">
              <strong>{{ item.title }}</strong>
              <span>{{ item.count }}</span>
            </div>
            <p>{{ item.detail }}</p>
            <ul v-if="item.samples.length">
              <li v-for="sample in item.samples" :key="sample">{{ sample }}</li>
            </ul>
          </div>
          <el-button text type="primary" @click="go(item.to)">{{ item.action }}</el-button>
        </article>
      </div>

      <div v-else class="match-notification-empty">
        <CircleCheck />
        <strong>当前没有待处理的匹配提醒</strong>
        <span>通知失败、通知受限、高分待通知和成交跟进会在这里汇总。</span>
      </div>
    </section>

    <button class="match-notification-trigger" type="button" @click="open = !open">
      <Bell />
      <span>{{ topReminder?.title || statusText }}</span>
      <strong v-if="totalCount" :aria-label="`${totalCount} 项匹配提醒`">{{ totalCount > 99 ? "99+" : totalCount }}</strong>
    </button>
  </div>
</template>
