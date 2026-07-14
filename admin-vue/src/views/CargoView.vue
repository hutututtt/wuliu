<script setup lang="ts">
import {ArrowRight, Box, Clock, Download, Edit, Location, Refresh, Search, Tickets} from "@element-plus/icons-vue";
import {ElMessage} from "element-plus";
import {computed, onMounted, reactive, ref, watch} from "vue";
import {useRoute} from "vue-router";

import type {Cargo, CargoPayload} from "@/api/business";
import {useBusinessStore} from "@/stores/business";
import {emptyToNull, fmtDate, isoToLocalDatetime, localDatetimeToIso, numberOrNull} from "@/utils/format";

const store = useBusinessStore();
const route = useRoute();
const editingId = ref<number | null>(null);
const defaultFilters = {q: "", status: "active"};
const filters = reactive({...defaultFilters});
const form = reactive({
  status: "collecting",
  from_city: "",
  from_address: "",
  to_city: "",
  to_address: "",
  goods_name: "",
  weight_ton: "",
  volume_cbm: "",
  truck_length_required: "",
  truck_type_required: "",
  load_time: "",
  remark: "",
});

const statusOptions = [
  ["active", "有效状态"],
  ["all", "全部状态"],
  ["collecting", "收集中"],
  ["pending_match", "待匹配"],
  ["matched", "已匹配"],
  ["completed", "已完成"],
  ["cancelled", "已取消"],
  ["closed", "已关闭"],
];

const cargoStats = computed(() => ({
  total: store.cargo.length,
  pending: store.cargo.filter((item) => item.status === "pending_match").length,
  matched: store.cargo.filter((item) => item.status === "matched").length,
  collecting: store.cargo.filter((item) => item.status === "collecting").length,
}));

const activeCargoCount = computed(
  () => store.cargo.filter((item) => !["completed", "cancelled", "closed"].includes(item.status)).length,
);

function statusLabel(value: string) {
  return statusOptions.find(([key]) => key === value)?.[1] || value;
}

function statusType(value: string) {
  if (value === "matched" || value === "completed") return "success";
  if (value === "pending_match") return "warning";
  if (value === "cancelled" || value === "closed") return "info";
  return "primary";
}

function routePart(value: string | null | undefined) {
  return value || "-";
}

function cargoAddress(item: Cargo) {
  return [item.from_address, item.to_address].filter(Boolean).join(" / ");
}

function truckRequirement(item: Cargo) {
  return [item.truck_length_required, item.truck_type_required].filter(Boolean).join(" ") || "-";
}

function cargoWeight(item: Cargo) {
  return item.weight_ton ? `${item.weight_ton} 吨` : "-";
}

function buildParams() {
  const params = new URLSearchParams({limit: "300"});
  if (filters.q) params.set("q", filters.q);
  if (filters.status) params.set("status", filters.status);
  return params;
}

async function loadCargo() {
  await store.loadCargo(buildParams());
}

function applyRouteQuery() {
  const queryKeys = ["q", "status"] as const;
  queryKeys.forEach((key) => {
    const value = route.query[key];
    filters[key] = typeof value === "string" ? value : defaultFilters[key];
  });
}

function resetForm() {
  editingId.value = null;
  Object.assign(form, {
    status: "collecting",
    from_city: "",
    from_address: "",
    to_city: "",
    to_address: "",
    goods_name: "",
    weight_ton: "",
    volume_cbm: "",
    truck_length_required: "",
    truck_type_required: "",
    load_time: "",
    remark: "",
  });
}

function editCargo(item: Cargo) {
  editingId.value = item.id;
  Object.assign(form, {
    status: item.status || "collecting",
    from_city: item.from_city || "",
    from_address: item.from_address || "",
    to_city: item.to_city || "",
    to_address: item.to_address || "",
    goods_name: item.goods_name || "",
    weight_ton: item.weight_ton ?? "",
    volume_cbm: item.volume_cbm ?? "",
    truck_length_required: item.truck_length_required || "",
    truck_type_required: item.truck_type_required || "",
    load_time: isoToLocalDatetime(item.load_time),
    remark: item.remark || "",
  });
}

async function saveCargo() {
  const payload: CargoPayload = {
    status: form.status,
    from_city: emptyToNull(form.from_city),
    from_address: emptyToNull(form.from_address),
    to_city: emptyToNull(form.to_city),
    to_address: emptyToNull(form.to_address),
    goods_name: emptyToNull(form.goods_name),
    weight_ton: numberOrNull(form.weight_ton),
    volume_cbm: numberOrNull(form.volume_cbm),
    truck_length_required: emptyToNull(form.truck_length_required),
    truck_type_required: emptyToNull(form.truck_type_required),
    load_time: localDatetimeToIso(form.load_time),
    remark: emptyToNull(form.remark),
  };
  await store.saveCargo(payload, editingId.value);
  ElMessage.success(editingId.value ? "货源已更新" : "货源已保存");
  resetForm();
  await loadCargo();
}

onMounted(() => {
  applyRouteQuery();
  loadCargo().catch((error) => ElMessage.error(error.message));
});

watch(
  () => route.query,
  () => {
    applyRouteQuery();
    loadCargo().catch((error) => ElMessage.error(error.message));
  },
);
</script>

<template>
  <section class="page-section cargo-page">
    <div class="cargo-hero">
      <div>
        <p class="eyebrow">货源池</p>
        <h3>货源管理</h3>
        <p>把货源按“能不能匹配、缺什么条件、什么时候装”组织起来，调度看一眼就能决定下一步。</p>
      </div>
      <div class="section-actions">
        <el-button tag="a" :href="`/api/admin/export/cargo?${buildParams().toString()}`" :icon="Download">导出</el-button>
        <el-button :icon="Refresh" :loading="store.loadingCargo" @click="loadCargo">刷新</el-button>
      </div>
    </div>

    <div class="cargo-stats">
      <div class="cargo-stat">
        <span>当前货源</span>
        <strong>{{ cargoStats.total }}</strong>
        <small>{{ activeCargoCount }} 条仍可调度</small>
      </div>
      <div class="cargo-stat warning">
        <span>待匹配</span>
        <strong>{{ cargoStats.pending }}</strong>
        <small>优先派车</small>
      </div>
      <div class="cargo-stat success">
        <span>已匹配</span>
        <strong>{{ cargoStats.matched }}</strong>
        <small>跟进履约</small>
      </div>
      <div class="cargo-stat">
        <span>收集中</span>
        <strong>{{ cargoStats.collecting }}</strong>
        <small>补齐关键字段</small>
      </div>
    </div>

    <div class="cargo-layout">
      <section class="cargo-list-panel">
        <div class="cargo-panel-head">
          <div>
            <strong>货源列表</strong>
            <p>{{ filters.status === "active" ? "展示有效状态货源" : statusLabel(filters.status) }}</p>
          </div>
          <span class="count-text">{{ store.cargo.length }} 条</span>
        </div>

        <div class="cargo-filter-bar">
          <el-select v-model="filters.status" @change="loadCargo">
            <el-option v-for="[value, label] in statusOptions" :key="value" :value="value" :label="label" />
          </el-select>
          <el-input v-model="filters.q" clearable placeholder="地区、地址、货物、车型" :prefix-icon="Search" @keyup.enter="loadCargo" />
          <el-button type="primary" :icon="Search" @click="loadCargo">筛选</el-button>
        </div>

        <el-table class="cargo-table" :data="store.cargo" v-loading="store.loadingCargo" row-key="id" height="620">
          <el-table-column label="货源摘要" min-width="300">
            <template #default="{row}">
              <div class="business-summary cargo-summary">
                <span class="business-summary-mark"><Box /></span>
                <div class="business-summary-body">
                  <strong>
                    <span>{{ routePart(row.from_city || row.from_address) }}</span>
                    <ArrowRight />
                    <span>{{ routePart(row.to_city || row.to_address) }}</span>
                  </strong>
                  <p>{{ cargoAddress(row) || "暂无详细地址" }}</p>
                  <div class="business-summary-tags">
                    <span><Tickets /> {{ row.goods_name || "未填货物" }}</span>
                    <span><Box /> {{ cargoWeight(row) }}</span>
                  </div>
                </div>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="110">
            <template #default="{row}"><el-tag :type="statusType(row.status)">{{ statusLabel(row.status) }}</el-tag></template>
          </el-table-column>
          <el-table-column label="车长车型" min-width="140">
            <template #default="{row}">{{ truckRequirement(row) }}</template>
          </el-table-column>
          <el-table-column label="客户" min-width="140">
            <template #default="{row}">{{ row.customer_name || row.customer_phone || "-" }}</template>
          </el-table-column>
          <el-table-column label="装货时间" width="130">
            <template #default="{row}">{{ fmtDate(row.load_time) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="100" fixed="right">
            <template #default="{row}">
              <el-button text type="primary" :icon="Edit" @click="editCargo(row)">编辑</el-button>
            </template>
          </el-table-column>
        </el-table>
      </section>

      <aside class="cargo-form-panel">
        <div class="cargo-panel-head">
          <div>
            <strong>{{ editingId ? "编辑货源" : "新增货源" }}</strong>
            <p>{{ editingId ? `货源 #${editingId}` : "按调度必填信息快速补录" }}</p>
          </div>
          <el-tag :type="editingId ? 'warning' : 'success'">{{ editingId ? "编辑中" : "新建" }}</el-tag>
        </div>
        <el-form label-position="top" @submit.prevent="saveCargo">
          <div class="form-block">
            <p><Location /> 路线</p>
            <el-form-item label="状态">
              <el-select v-model="form.status">
                <el-option value="collecting" label="收集中" />
                <el-option value="pending_match" label="待匹配" />
                <el-option value="matched" label="已匹配" />
                <el-option value="closed" label="已关闭" />
              </el-select>
            </el-form-item>
            <div class="form-grid-two">
              <el-form-item label="装货城市"><el-input v-model="form.from_city" /></el-form-item>
              <el-form-item label="卸货城市"><el-input v-model="form.to_city" /></el-form-item>
            </div>
            <el-form-item label="装货详细地址"><el-input v-model="form.from_address" /></el-form-item>
            <el-form-item label="卸货详细地址"><el-input v-model="form.to_address" /></el-form-item>
          </div>

          <div class="form-block">
            <p><Tickets /> 货物与车辆要求</p>
            <el-form-item label="货物名称"><el-input v-model="form.goods_name" /></el-form-item>
            <div class="form-grid-two">
              <el-form-item label="重量/吨"><el-input v-model="form.weight_ton" type="number" /></el-form-item>
              <el-form-item label="体积/方"><el-input v-model="form.volume_cbm" type="number" /></el-form-item>
            </div>
            <div class="form-grid-two">
              <el-form-item label="车长要求"><el-input v-model="form.truck_length_required" /></el-form-item>
              <el-form-item label="车型要求"><el-input v-model="form.truck_type_required" /></el-form-item>
            </div>
          </div>

          <div class="form-block">
            <p><Clock /> 装货安排</p>
            <el-form-item label="装货时间"><el-input v-model="form.load_time" type="datetime-local" /></el-form-item>
            <el-form-item label="备注" class="cargo-remark-field"><el-input v-model="form.remark" type="textarea" :rows="3" /></el-form-item>
          </div>
          <div class="form-actions">
            <el-button v-if="editingId" @click="resetForm">取消</el-button>
            <el-button type="primary" native-type="submit" :loading="store.savingCargo">
              {{ editingId ? "保存修改" : "新增货源" }}
            </el-button>
          </div>
        </el-form>
      </aside>
    </div>
  </section>
</template>
