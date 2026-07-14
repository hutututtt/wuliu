<script setup lang="ts">
import {Box, ChatDotRound, Delete, Download, Promotion, Refresh, RefreshRight, Tickets, Van} from "@element-plus/icons-vue";
import {ElMessage} from "element-plus";
import {computed, nextTick, onMounted, reactive, ref, watch} from "vue";
import {useRoute} from "vue-router";

import type {Message} from "@/api/workflow";
import {useWorkflowStore} from "@/stores/workflow";
import {fmtDate} from "@/utils/format";

interface Conversation {
  key: string;
  customerId: number | null;
  title: string;
  subtitle: string;
  avatarUrl: string | null;
  latestAt: string | null;
  latestText: string;
  needsReply: boolean;
  messages: Message[];
}

const store = useWorkflowStore();
const route = useRoute();
const selectedKey = ref("");
const replyContent = ref("");
const chatListRef = ref<HTMLElement | null>(null);
const filters = reactive({
  q: "",
  classification: "",
  training_label: "",
  reply_only: false,
  limit: 120,
});

const classificationOptions = [
  ["cargo", "货源"],
  ["driver", "车源"],
  ["update", "更新"],
  ["chat", "聊天"],
  ["ignore", "忽略"],
  ["unclassified", "未识别"],
];

const trainingOptions = [
  ["unlabeled", "未标注"],
  ["auto_review", "待复核"],
  ["labeled", "已标注"],
  ["business", "业务"],
  ["other", "闲聊"],
];

function classificationLabel(value: string | null) {
  return classificationOptions.find(([key]) => key === value)?.[1] || value || "未识别";
}

function trainingLabel(value: string | null) {
  if (!value) return "未标注";
  return trainingOptions.find(([key]) => key === value)?.[1] || value;
}

function parseReviewLabel(message: Message) {
  const meta = message.parsing_meta;
  if (meta?.parse_source !== "rule_ai_pending") return "";
  const status = meta.ai_error_status ? ` · ${meta.ai_error_status}` : "";
  return `AI待复核${status}`;
}

function messageText(message: Message) {
  return message.processed_content || message.content || `[${message.msg_type}]`;
}

function isSystemEvent(message: Message) {
  return !message.customer_id && (message.msg_type === "event" || message.classification === "ignore");
}

function avatarText(value: string | null | undefined, fallback: string) {
  const text = String(value || "").trim();
  return text ? text.slice(0, 1).toUpperCase() : fallback;
}

function messageAvatarText(message: Message) {
  if (message.sender_type === "customer") return avatarText(message.customer_name || message.customer_phone, "客");
  return "服";
}

function conversationAvatarText(conversation: Conversation) {
  return avatarText(conversation.title, "客");
}

function hasCustomerAvatar(message: Message) {
  return message.sender_type === "customer" && Boolean(message.customer_avatar_url);
}

type ParsedRecord = Record<string, unknown>;

function parsedValueFrom(record: ParsedRecord | null | undefined, key: string) {
  const value = record?.[key];
  if (value === null || value === undefined || value === "" || value === 0) return "";
  return String(value);
}

function routeTextFrom(record: ParsedRecord | null | undefined) {
  const from = parsedValueFrom(record, "from_city") || parsedValueFrom(record, "current_city") || parsedValueFrom(record, "from_address") || parsedValueFrom(record, "current_address");
  const to = parsedValueFrom(record, "to_city") || parsedValueFrom(record, "target_city") || parsedValueFrom(record, "to_address") || parsedValueFrom(record, "target_address");
  return from && to ? `${from} -> ${to}` : from || to;
}

function routePartsFrom(record: ParsedRecord | null | undefined) {
  return {
    from: parsedValueFrom(record, "from_city") || parsedValueFrom(record, "current_city") || parsedValueFrom(record, "from_address") || parsedValueFrom(record, "current_address"),
    to: parsedValueFrom(record, "to_city") || parsedValueFrom(record, "target_city") || parsedValueFrom(record, "to_address") || parsedValueFrom(record, "target_address"),
  };
}

function weightTextFrom(record: ParsedRecord | null | undefined) {
  const weight = parsedValueFrom(record, "weight_ton") || parsedValueFrom(record, "capacity_ton");
  return weight ? `${weight}吨` : "";
}

const statusCardMap: Record<string, {typeLabel: string; actionLabel: string; accentClass: string}> = {
  update: {typeLabel: "更新", actionLabel: "查看会话", accentClass: "update"},
  confirm: {typeLabel: "确认", actionLabel: "查看匹配", accentClass: "status"},
  reject: {typeLabel: "拒绝", actionLabel: "查看匹配", accentClass: "status"},
  cancel: {typeLabel: "取消", actionLabel: "查看跟进", accentClass: "status"},
  complete: {typeLabel: "完成", actionLabel: "查看匹配", accentClass: "status"},
};

function buildBusinessRecord(classification: string | null | undefined, record: ParsedRecord | null | undefined) {
  const normalizedClass = String(classification || "");
  const routeParts = routePartsFrom(record);
  const route = routeTextFrom(record);
  const plate = parsedValueFrom(record, "plate_number");
  const goods = parsedValueFrom(record, "goods_name");
  const truckType = parsedValueFrom(record, "truck_type") || parsedValueFrom(record, "truck_type_required");
  const truckLength = parsedValueFrom(record, "truck_length") || parsedValueFrom(record, "truck_length_required");
  const fromAddress = parsedValueFrom(record, "from_address") || parsedValueFrom(record, "current_address");
  const toAddress = parsedValueFrom(record, "to_address") || parsedValueFrom(record, "target_address");
  const weight = weightTextFrom(record);
  const time = parsedValueFrom(record, "date") || parsedValueFrom(record, "load_time") || parsedValueFrom(record, "available_time");
  const reason = parsedValueFrom(record, "reason");
  const primary = route || plate || goods || reason;
  const details = [
    plate && route ? plate : "",
    fromAddress && fromAddress !== routeParts.from ? fromAddress : "",
    toAddress && toAddress !== routeParts.to ? toAddress : "",
    goods,
    truckType,
    truckLength,
    weight,
    time,
  ].filter(Boolean);
  if (["cargo", "driver"].includes(normalizedClass)) {
    if (!primary && !details.length) return null;
    const isDriver = normalizedClass === "driver";
    return {
      typeLabel: isDriver ? "车源" : "货源",
      actionLabel: isDriver ? "查看车源" : "查看货源",
      to: isDriver ? "/drivers" : "/cargo",
      accentClass: isDriver ? "driver" : "cargo",
      from: routeParts.from,
      toName: routeParts.to,
      primary,
      details,
    };
  }
  const statusConfig = statusCardMap[normalizedClass];
  if (!statusConfig) return null;
  const statusDetails = [
    parsedValueFrom(record, "confirmed") === "true" ? "已确认" : "",
    parsedValueFrom(record, "rejected") === "true" ? "已拒绝" : "",
    parsedValueFrom(record, "cancelled") === "true" ? "已取消" : "",
    parsedValueFrom(record, "completed") === "true" ? "已完成" : "",
    ...details,
  ].filter(Boolean);
  if (!primary && !statusDetails.length) return null;
  return {
    typeLabel: statusConfig.typeLabel,
    actionLabel: statusConfig.actionLabel,
    to: normalizedClass === "cancel" ? "/followups" : normalizedClass === "update" ? "/sessions" : "/matches",
    accentClass: statusConfig.accentClass,
    from: routeParts.from,
    toName: routeParts.to,
    primary,
    details: statusDetails.length ? statusDetails : [classificationLabel(normalizedClass)],
  };
}

function buildBusinessRecordFromApi(record: ParsedRecord | null | undefined) {
  const normalizedClass = String(parsedValueFrom(record, "type") || "");
  const statusConfig = statusCardMap[normalizedClass];
  const entityType = parsedValueFrom(record, "entity_type");
  const accentClass = normalizedClass === "driver" || entityType === "driver"
    ? "driver"
    : normalizedClass === "cargo" || entityType === "cargo"
      ? "cargo"
      : statusConfig?.accentClass || "update";
  const details = Array.isArray(record?.details) ? record.details.map((item) => String(item)).filter(Boolean) : [];
  const primary = parsedValueFrom(record, "primary");
  if (!primary && !details.length) return null;
  return {
    typeLabel: normalizedClass === "driver" || entityType === "driver" ? "车源" : normalizedClass === "cargo" || entityType === "cargo" ? "货源" : statusConfig?.typeLabel || classificationLabel(normalizedClass),
    actionLabel: normalizedClass === "driver" || entityType === "driver" ? "查看车源" : normalizedClass === "cargo" || entityType === "cargo" ? "查看货源" : statusConfig?.actionLabel || "查看会话",
    to: entityType === "driver" || normalizedClass === "driver" ? "/drivers" : entityType === "cargo" || normalizedClass === "cargo" ? "/cargo" : normalizedClass === "cancel" ? "/followups" : normalizedClass === "update" ? "/sessions" : "/matches",
    accentClass,
    from: parsedValueFrom(record, "from"),
    toName: parsedValueFrom(record, "to"),
    primary,
    details,
  };
}

function businessRecords(message: Message) {
  if (Array.isArray(message.business_records) && message.business_records.length) {
    return message.business_records
      .map((item) => buildBusinessRecordFromApi(item as ParsedRecord))
      .filter((record): record is NonNullable<ReturnType<typeof buildBusinessRecordFromApi>> => Boolean(record));
  }
  const batchItems = message.parsed_result?.batch_items;
  if (Array.isArray(batchItems)) {
    return batchItems
      .map((item) => {
        const batchItem = item as ParsedRecord;
        return buildBusinessRecord(
          String(batchItem.classification || message.classification || ""),
          (batchItem.parsed_result as ParsedRecord | undefined) || batchItem,
        );
      })
      .filter((record): record is NonNullable<ReturnType<typeof buildBusinessRecord>> => Boolean(record));
  }
  const single = buildBusinessRecord(message.classification, message.parsed_result || {});
  return single ? [single] : [];
}

function buildParams() {
  const params = new URLSearchParams({limit: String(filters.limit), offset: "0"});
  if (filters.q) params.set("q", filters.q);
  if (filters.classification) params.set("classification", filters.classification);
  if (filters.training_label) params.set("training_label", filters.training_label);
  if (filters.reply_only) params.set("reply_only", "true");
  return params;
}

const conversations = computed<Conversation[]>(() => {
  const map = new Map<string, Conversation>();
  const visibleMessages = store.messages.items.filter((message) => !isSystemEvent(message));
  for (const message of visibleMessages) {
    const key = message.customer_id ? `customer:${message.customer_id}` : `message:${message.id}`;
    const title = message.customer_name || message.customer_phone || (message.customer_id ? `客户 #${message.customer_id}` : "未绑定客户");
    const current =
      map.get(key) ||
      ({
        key,
        customerId: message.customer_id,
        title,
        subtitle: message.customer_phone || message.source || "",
        avatarUrl: message.customer_avatar_url,
        latestAt: message.created_at,
        latestText: messageText(message),
        needsReply: false,
        messages: [],
      } satisfies Conversation);
    current.messages.push(message);
    if (!current.avatarUrl && message.customer_avatar_url) current.avatarUrl = message.customer_avatar_url;
    const latest = current.messages.reduce((prev, item) =>
      new Date(item.created_at || 0).getTime() > new Date(prev.created_at || 0).getTime() ? item : prev,
    );
    current.latestAt = latest.created_at;
    current.latestText = messageText(latest);
    current.needsReply = current.customerId !== null && latest.sender_type === "customer";
    map.set(key, current);
  }
  for (const conversation of map.values()) {
    conversation.messages.sort(
      (a, b) => new Date(a.created_at || 0).getTime() - new Date(b.created_at || 0).getTime(),
    );
  }
  return [...map.values()].sort((a, b) => new Date(b.latestAt || 0).getTime() - new Date(a.latestAt || 0).getTime());
});

const selectedConversation = computed(() => {
  if (!selectedKey.value && conversations.value.length) selectedKey.value = conversations.value[0].key;
  return conversations.value.find((item) => item.key === selectedKey.value) || conversations.value[0] || null;
});

const messageStats = computed(() => ({
  total: store.messages.items.filter((message) => !isSystemEvent(message)).length,
  conversations: conversations.value.length,
  pending: conversations.value.filter((item) => item.needsReply).length,
  attachments: store.attachments.total,
}));

async function scrollChatToBottom(behavior: ScrollBehavior = "auto") {
  await nextTick();
  const element = chatListRef.value;
  if (!element) return;
  element.scrollTo({top: element.scrollHeight, behavior});
}

async function loadMessages() {
  await Promise.all([store.loadMessages(buildParams()), store.loadTrainingStatus(), loadAttachmentSummary()]);
  if (!conversations.value.some((item) => item.key === selectedKey.value)) {
    selectedKey.value = conversations.value[0]?.key || "";
  }
  await scrollChatToBottom();
}

async function loadAttachmentSummary() {
  const params = new URLSearchParams({limit: "1", offset: "0", pending_only: "true"});
  await store.loadAttachments(params);
}

async function sendReply() {
  const conversation = selectedConversation.value;
  const content = replyContent.value.trim();
  if (!conversation?.customerId) {
    ElMessage.warning("请选择可以回复的客户会话");
    return;
  }
  if (!content) {
    ElMessage.warning("请输入回复内容");
    return;
  }
  await store.sendReply(conversation.customerId, content);
  replyContent.value = "";
  ElMessage.success("已发送");
  await loadMessages();
  await scrollChatToBottom("smooth");
}

async function labelMessage(message: Message, label: "business" | "other" | null) {
  await store.labelMessage(message, label);
  ElMessage.success(label ? "训练标注已保存" : "训练标注已清除");
  await loadMessages();
}

async function reprocessOne(message: Message) {
  const result = await store.reprocessOne(message);
  ElMessage.success(`重算完成：处理 ${result.processed} 条`);
  await loadMessages();
}

async function reprocessFiltered() {
  const result = await store.reprocessFiltered(buildParams());
  ElMessage.success(`批量重算完成：处理 ${result.processed} 条`);
  await loadMessages();
}

onMounted(() => {
  if (typeof route.query.q === "string") filters.q = route.query.q;
  loadMessages().catch((error) => ElMessage.error(error.message));
});

watch(
  () => selectedConversation.value?.key,
  () => {
    scrollChatToBottom();
  },
);

watch(
  () => selectedConversation.value?.messages.at(-1)?.id,
  () => {
    scrollChatToBottom();
  },
);
</script>

<template>
  <section class="page-section message-page">
    <div class="message-hero">
      <div>
        <p class="eyebrow">WeCom Messages</p>
        <h3>消息管理</h3>
        <p>处理企微消息、训练标注、附件识别和客户回复，是客服日常工作的主入口。</p>
      </div>
      <div class="section-actions">
        <el-button tag="a" :href="`/api/admin/export/messages?${buildParams().toString()}`" :icon="Download">导出</el-button>
        <el-button :icon="RefreshRight" :loading="store.working" @click="reprocessFiltered">重算当前筛选</el-button>
        <el-button :icon="Refresh" :loading="store.loadingMessages" @click="loadMessages">刷新</el-button>
      </div>
    </div>

    <div class="message-stats">
      <div class="message-stat">
        <span>消息总量</span>
        <strong>{{ messageStats.total }}</strong>
      </div>
      <div class="message-stat">
        <span>会话数</span>
        <strong>{{ messageStats.conversations }}</strong>
      </div>
      <div class="message-stat danger">
        <span>待回复</span>
        <strong>{{ messageStats.pending }}</strong>
      </div>
      <div class="message-stat">
        <span>附件队列</span>
        <strong>{{ messageStats.attachments }}</strong>
      </div>
      <div class="message-training-strip">
        <strong>训练集 {{ store.trainingStatus?.labeled_total ?? 0 }}</strong>
        <span>业务 {{ store.trainingStatus?.business_total ?? 0 }}</span>
        <span>闲聊 {{ store.trainingStatus?.other_total ?? 0 }}</span>
        <span>待复核 {{ store.trainingStatus?.auto_review_total ?? 0 }}</span>
        <span>未标注 {{ store.trainingStatus?.unlabeled_customer_messages ?? 0 }}</span>
      </div>
    </div>

    <div class="message-workbench">
      <section class="conversation-card">
        <div class="message-panel-head">
          <div>
            <strong>会话收件箱</strong>
            <p>{{ conversations.length }} 个会话，{{ messageStats.pending }} 个需要回复</p>
          </div>
          <el-tag type="info">{{ store.messages.items.length }} 条</el-tag>
        </div>

        <div class="message-filters">
          <el-input v-model="filters.q" clearable placeholder="搜索客户或消息" @keyup.enter="loadMessages" />
          <el-select v-model="filters.classification" clearable placeholder="分类" @change="loadMessages">
            <el-option v-for="[value, label] in classificationOptions" :key="value" :value="value" :label="label" />
          </el-select>
          <el-select v-model="filters.training_label" clearable placeholder="训练标注" @change="loadMessages">
            <el-option v-for="[value, label] in trainingOptions" :key="value" :value="value" :label="label" />
          </el-select>
          <el-checkbox v-model="filters.reply_only" @change="loadMessages">待回复</el-checkbox>
          <el-button type="primary" @click="loadMessages">筛选</el-button>
        </div>

        <div class="conversation-list-vue" v-loading="store.loadingMessages">
          <button
            v-for="conversation in conversations"
            :key="conversation.key"
            :class="['conversation-row-vue', {active: conversation.key === selectedConversation?.key}]"
            type="button"
            @click="selectedKey = conversation.key"
          >
            <div class="conversation-row-main">
              <span class="conversation-avatar">
                <img v-if="conversation.avatarUrl" :src="conversation.avatarUrl" :alt="conversation.title" />
                <span v-else>{{ conversationAvatarText(conversation) }}</span>
              </span>
              <div>
                <strong>{{ conversation.title }}</strong>
                <span>{{ conversation.latestText }}</span>
              </div>
            </div>
            <div class="conversation-row-meta">
              <small>{{ fmtDate(conversation.latestAt) }}</small>
              <el-tag v-if="conversation.needsReply" size="small" type="danger">待回复</el-tag>
            </div>
          </button>
          <el-empty v-if="!store.loadingMessages && !conversations.length" description="暂无消息" />
        </div>
      </section>

      <section class="chat-card">
        <div class="chat-title-line">
          <div>
            <strong>{{ selectedConversation?.title || "请选择会话" }}</strong>
            <p>{{ selectedConversation?.subtitle || "等待客户消息" }}</p>
          </div>
          <el-tag>{{ selectedConversation?.messages.length || 0 }} 条</el-tag>
        </div>

        <div ref="chatListRef" class="chat-list-vue">
          <article
            v-for="message in selectedConversation?.messages || []"
            :key="message.id"
            :class="['message-row-vue', message.sender_type === 'customer' ? 'from-customer' : 'from-staff']"
          >
            <span class="message-avatar" :class="message.sender_type === 'customer' ? 'customer' : 'staff'">
              <img v-if="hasCustomerAvatar(message)" :src="message.customer_avatar_url || ''" :alt="message.customer_name || '客户头像'" />
              <span v-else>{{ messageAvatarText(message) }}</span>
            </span>
            <div class="message-stack">
              <div class="message-meta">
                <strong>{{ message.sender_type === "customer" ? "客户" : "客服" }}</strong>
                <span>{{ fmtDate(message.created_at) }}</span>
                <span class="message-status-tag cargo">{{ classificationLabel(message.classification) }}</span>
                <span v-if="parseReviewLabel(message)" class="message-status-tag ai-review">
                  {{ parseReviewLabel(message) }}
                </span>
                <span :class="['message-status-tag', message.training_label ? 'done' : 'pending']">
                  {{ trainingLabel(message.training_label) }}
                </span>
              </div>
              <div class="message-bubble-vue">
                <p class="message-body-text">{{ messageText(message) }}</p>
              </div>
              <div v-if="businessRecords(message).length" class="message-business-records">
                <div
                  v-for="(record, index) in businessRecords(message)"
                  :key="`${message.id}-${index}`"
                  :class="['message-business-record', record.accentClass]"
                >
                  <div class="business-head">
                    <span class="business-type">
                      <span class="business-icon">
                        <Van v-if="record.accentClass === 'driver'" />
                        <Tickets v-else-if="record.accentClass === 'update' || record.accentClass === 'status'" />
                        <Box v-else />
                      </span>
                      {{ record.typeLabel }}信息
                    </span>
                    <RouterLink class="business-link" :to="record.to">
                      {{ record.actionLabel }}<span>›</span>
                    </RouterLink>
                  </div>
                  <div class="business-content">
                    <div class="business-info">
                      <div v-if="record.from && record.toName" class="business-route">
                        <strong>{{ record.from }}</strong>
                        <span>→</span>
                        <strong>{{ record.toName }}</strong>
                      </div>
                      <div v-else class="business-primary">{{ record.primary }}</div>
                      <div class="business-details">
                        <span v-for="detail in record.details" :key="detail">
                          <Tickets />
                          {{ detail }}
                        </span>
                      </div>
                    </div>
                    <div class="business-art" aria-hidden="true">
                      <Box v-if="record.accentClass === 'cargo'" class="business-cargo-box" />
                      <Van v-else-if="record.accentClass === 'driver'" class="business-truck" />
                      <Tickets v-else class="business-truck" />
                      <span class="business-pin"></span>
                      <span class="business-road"></span>
                    </div>
                  </div>
                </div>
              </div>
              <div class="message-actions">
                <el-button size="small" @click="labelMessage(message, 'business')"><Tickets />标业务</el-button>
                <el-button size="small" @click="labelMessage(message, 'other')"><ChatDotRound />标闲聊</el-button>
                <el-button size="small" @click="labelMessage(message, null)"><Delete />清除</el-button>
                <el-button size="small" @click="reprocessOne(message)"><RefreshRight />重算</el-button>
              </div>
            </div>
          </article>
          <el-empty v-if="!selectedConversation" description="请选择左侧会话" />
        </div>

        <div class="reply-composer-vue">
          <el-input
            v-model="replyContent"
            type="textarea"
            :rows="3"
            :disabled="!selectedConversation?.customerId"
            placeholder="输入回复内容"
            @keydown.enter.exact.prevent="sendReply"
          />
          <el-button type="primary" :icon="Promotion" :loading="store.working" :disabled="!selectedConversation?.customerId" @click="sendReply">
            发送
          </el-button>
        </div>
      </section>
    </div>

  </section>
</template>
