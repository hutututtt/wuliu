<script setup lang="ts">
import {Download, Edit, Refresh, UserFilled} from "@element-plus/icons-vue";
import {ElMessage} from "element-plus";
import {computed, onMounted, reactive, ref} from "vue";
import {useRoute} from "vue-router";

import type {Customer, CustomerPayload} from "@/api/business";
import {useBusinessStore} from "@/stores/business";
import {emptyToNull, fmtDate, parseTags} from "@/utils/format";

const route = useRoute();
const store = useBusinessStore();
const editingId = ref<number | null>(null);
const filters = reactive({
  q: "",
  customer_type: "",
  source_channel: "",
  credit_level: "",
  tag: "",
  needs_reply: false,
});

const form = reactive({
  customer_type: "unknown",
  name: "",
  phone: "",
  credit_level: "",
  tags: "",
  remark: "",
  wecom_external_userid: "",
  wecom_open_kfid: "",
});

const customerTypeOptions = [
  ["unknown", "未知"],
  ["cargo_owner", "货主"],
  ["driver", "司机"],
  ["both", "货主+司机"],
  ["fleet", "车队"],
  ["broker", "信息部"],
];

const customerStats = computed(() => {
  const customers = store.customers;
  const needsReply = customers.filter((customer) => customer.needs_reply).length;
  const wecom = customers.filter((customer) => customer.source_channel === "wecom_kf").length;
  const manual = customers.filter((customer) => customer.source_channel === "manual").length;
  return {
    total: customers.length,
    needsReply,
    wecom,
    manual,
  };
});

const activeFilterCount = computed(() =>
  Object.entries(filters).filter(([key, value]) => (key === "needs_reply" ? value : Boolean(value))).length,
);

function typeLabel(value: string | null | undefined) {
  return customerTypeOptions.find(([key]) => key === value)?.[1] || value || "未知";
}

function sourceLabel(value: string | null | undefined) {
  if (value === "wecom_kf") return "企微客服";
  if (value === "manual") return "手工录入";
  return value || "未知来源";
}

function buildParams() {
  const params = new URLSearchParams({limit: "200"});
  Object.entries(filters).forEach(([key, value]) => {
    if (key === "needs_reply") {
      if (value) params.set(key, "true");
      return;
    }
    if (value) params.set(key, String(value));
  });
  return params;
}

async function loadCustomers() {
  await store.loadCustomers(buildParams());
}

function resetForm() {
  editingId.value = null;
  Object.assign(form, {
    customer_type: "unknown",
    name: "",
    phone: "",
    credit_level: "",
    tags: "",
    remark: "",
    wecom_external_userid: "",
    wecom_open_kfid: "",
  });
}

function editCustomer(customer: Customer) {
  editingId.value = customer.id;
  Object.assign(form, {
    customer_type: customer.customer_type || "unknown",
    name: customer.name || "",
    phone: customer.phone || "",
    credit_level: customer.credit_level || "",
    tags: parseTags(customer.tags).join(","),
    remark: customer.remark || "",
    wecom_external_userid: customer.wecom_external_userid || "",
    wecom_open_kfid: customer.wecom_open_kfid || "",
  });
}

async function saveCustomer() {
  const payload: CustomerPayload = {
    customer_type: form.customer_type,
    name: emptyToNull(form.name),
    phone: emptyToNull(form.phone),
    credit_level: emptyToNull(form.credit_level),
    tags: parseTags(form.tags),
    remark: emptyToNull(form.remark),
    wecom_external_userid: emptyToNull(form.wecom_external_userid),
    wecom_open_kfid: emptyToNull(form.wecom_open_kfid),
  };
  if (!editingId.value) payload.source_channel = "manual";
  await store.saveCustomer(payload, editingId.value);
  ElMessage.success(editingId.value ? "客户已保存" : "客户已创建");
  resetForm();
  await loadCustomers();
}

onMounted(() => {
  if (typeof route.query.q === "string") filters.q = route.query.q;
  loadCustomers().catch((error) => ElMessage.error(error.message));
});
</script>

<template>
  <section class="page-section customer-workbench">
    <div class="customer-hero">
      <div>
        <p class="eyebrow">客户池</p>
        <h3>客户管理</h3>
        <p>集中维护货主、司机、车队和信息部客户，优先处理需要回复的企微线索。</p>
      </div>
      <div class="section-actions">
        <el-button tag="a" href="/api/admin/export/customers" :icon="Download">导出</el-button>
        <el-button :icon="Refresh" :loading="store.loadingCustomers" @click="loadCustomers">刷新</el-button>
      </div>
    </div>

    <div class="customer-stats">
      <div class="customer-stat">
        <span>当前客户</span>
        <strong>{{ customerStats.total }}</strong>
      </div>
      <div class="customer-stat danger">
        <span>待回复</span>
        <strong>{{ customerStats.needsReply }}</strong>
      </div>
      <div class="customer-stat">
        <span>企微来源</span>
        <strong>{{ customerStats.wecom }}</strong>
      </div>
      <div class="customer-stat">
        <span>手工录入</span>
        <strong>{{ customerStats.manual }}</strong>
      </div>
    </div>

    <div class="split-layout customer-layout">
      <section class="customer-list-panel">
        <div class="customer-panel-head">
          <div>
            <strong>客户列表</strong>
            <p>{{ activeFilterCount ? `已启用 ${activeFilterCount} 个筛选条件` : "展示最近 200 个客户" }}</p>
          </div>
          <el-tag type="info">{{ store.customers.length }} 条</el-tag>
        </div>

        <div class="customer-filter-bar">
          <el-input v-model="filters.q" class="customer-search" clearable placeholder="姓名、手机号、企微ID" @keyup.enter="loadCustomers" />
          <el-select v-model="filters.customer_type" clearable placeholder="客户类型">
            <el-option v-for="[value, label] in customerTypeOptions" :key="value" :value="value" :label="label" />
          </el-select>
          <el-select v-model="filters.source_channel" clearable placeholder="来源">
            <el-option value="wecom_kf" label="企微客服" />
            <el-option value="manual" label="手工录入" />
          </el-select>
          <el-input v-model="filters.tag" clearable placeholder="标签" />
          <el-checkbox v-model="filters.needs_reply">待回复</el-checkbox>
          <el-button type="primary" @click="loadCustomers">筛选</el-button>
        </div>

        <el-table class="customer-table" :data="store.customers" v-loading="store.loadingCustomers" row-key="id" height="620">
          <el-table-column label="客户" min-width="210">
            <template #default="{row}">
              <div class="entity-cell">
                <el-avatar class="customer-avatar" :icon="UserFilled" :size="34" />
                <div>
                  <strong>{{ row.name || row.phone || `客户 #${row.id}` }}</strong>
                  <p>{{ sourceLabel(row.source_channel) }} · {{ row.phone || row.wecom_external_userid || "未绑定资料" }}</p>
                </div>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="类型" width="120">
            <template #default="{row}">
              <el-tag effect="plain">{{ typeLabel(row.customer_type) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="标签" min-width="160">
            <template #default="{row}">
              <el-tag v-if="row.credit_level" class="tag-gap" type="warning">{{ row.credit_level }}</el-tag>
              <el-tag v-for="tag in (row.tags || []).slice(0, 3)" :key="tag" class="tag-gap" type="info">
                {{ tag }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="最近消息" min-width="260">
            <template #default="{row}">
              <div class="muted-line">{{ row.latest_message_content || "-" }}</div>
              <small class="customer-time">{{ fmtDate(row.latest_message_at) || "暂无消息" }}</small>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="100">
            <template #default="{row}">
              <el-tag v-if="row.needs_reply" type="danger">待回复</el-tag>
              <span v-else>-</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="86" fixed="right">
            <template #default="{row}">
              <el-button text type="primary" :icon="Edit" @click="editCustomer(row)">编辑</el-button>
            </template>
          </el-table-column>
        </el-table>
      </section>

      <aside class="customer-form-panel">
        <div class="customer-panel-head">
          <div>
            <strong>{{ editingId ? "编辑客户" : "新增客户" }}</strong>
            <p>{{ editingId ? `客户 #${editingId}` : "手工补录或创建客户资料" }}</p>
          </div>
          <el-tag :type="editingId ? 'warning' : 'success'">{{ editingId ? "编辑中" : "新建" }}</el-tag>
        </div>
        <el-form label-position="top" @submit.prevent="saveCustomer">
          <el-form-item label="客户类型">
            <el-select v-model="form.customer_type">
              <el-option v-for="[value, label] in customerTypeOptions" :key="value" :value="value" :label="label" />
            </el-select>
          </el-form-item>
          <el-form-item label="姓名"><el-input v-model="form.name" /></el-form-item>
          <el-form-item label="手机号"><el-input v-model="form.phone" /></el-form-item>
          <el-form-item label="信用等级"><el-input v-model="form.credit_level" placeholder="A/B/C/风险" /></el-form-item>
          <el-form-item label="标签"><el-input v-model="form.tags" placeholder="熟车,长期合作,常跑北京" /></el-form-item>
          <el-form-item label="企微客户ID"><el-input v-model="form.wecom_external_userid" /></el-form-item>
          <el-form-item label="企微客服账号"><el-input v-model="form.wecom_open_kfid" /></el-form-item>
          <el-form-item label="备注"><el-input v-model="form.remark" type="textarea" :rows="3" /></el-form-item>
          <div class="form-actions">
            <el-button v-if="editingId" @click="resetForm">取消</el-button>
            <el-button type="primary" native-type="submit" :loading="store.savingCustomer">
              {{ editingId ? "保存修改" : "新增客户" }}
            </el-button>
          </div>
        </el-form>
      </aside>
    </div>
  </section>
</template>
