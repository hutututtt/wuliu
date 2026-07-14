<script setup lang="ts">
import {ArrowRight, Clock, Download, Edit, Location, Phone, Refresh, Search, Tickets, User, Van} from "@element-plus/icons-vue";
import {ElMessage} from "element-plus";
import {computed, onMounted, reactive, ref, watch} from "vue";
import {useRoute} from "vue-router";

import type {Driver, DriverPayload} from "@/api/business";
import {useBusinessStore} from "@/stores/business";
import {emptyToNull, fmtDate, isoToLocalDatetime, localDatetimeToIso, numberOrNull} from "@/utils/format";

const store = useBusinessStore();
const route = useRoute();
const editingId = ref<number | null>(null);
const defaultFilters = {q: "", status: ""};
const filters = reactive({...defaultFilters});
const form = reactive({
  status: "available",
  driver_name: "",
  phone: "",
  plate_number: "",
  truck_length: "",
  truck_type: "",
  capacity_ton: "",
  current_city: "",
  current_address: "",
  target_city: "",
  target_address: "",
  available_time: "",
  remark: "",
});

const statusOptions = [
  ["", "活跃状态"],
  ["all", "全部状态"],
  ["available", "空车可用"],
  ["on_trip", "在途"],
  ["offline", "离线"],
];

const driverStats = computed(() => ({
  total: store.drivers.length,
  available: store.drivers.filter((item) => item.status === "available").length,
  onTrip: store.drivers.filter((item) => item.status === "on_trip").length,
  offline: store.drivers.filter((item) => item.status === "offline").length,
}));

const activeDriverCount = computed(() => store.drivers.filter((item) => item.status !== "offline").length);

function statusLabel(value: string) {
  return statusOptions.find(([key]) => key === value)?.[1] || value;
}

function statusType(value: string) {
  if (value === "available") return "success";
  if (value === "on_trip") return "warning";
  if (value === "offline") return "info";
  return "primary";
}

function vehicleTitle(item: Driver) {
  return item.driver_name || item.plate_number || item.phone || `车源 #${item.id}`;
}

function vehicleMeta(item: Driver) {
  return [item.plate_number, item.truck_length, item.truck_type, item.capacity_ton ? `${item.capacity_ton} 吨` : null]
    .filter(Boolean)
    .join(" ") || "-";
}

function locationText(item: Driver) {
  return [item.current_city, item.current_address].filter(Boolean).join(" ") || "-";
}

function targetText(item: Driver) {
  return [item.target_city, item.target_address].filter(Boolean).join(" ") || "-";
}

function locationPart(value: string | null | undefined) {
  return value || "-";
}

function capacityText(item: Driver) {
  return item.capacity_ton ? `${item.capacity_ton} 吨` : "-";
}

function buildParams() {
  const params = new URLSearchParams({limit: "300"});
  if (filters.q) params.set("q", filters.q);
  if (filters.status) params.set("status", filters.status);
  return params;
}

async function loadDrivers() {
  await store.loadDrivers(buildParams());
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
    status: "available",
    driver_name: "",
    phone: "",
    plate_number: "",
    truck_length: "",
    truck_type: "",
    capacity_ton: "",
    current_city: "",
    current_address: "",
    target_city: "",
    target_address: "",
    available_time: "",
    remark: "",
  });
}

function editDriver(item: Driver) {
  editingId.value = item.id;
  Object.assign(form, {
    status: item.status || "available",
    driver_name: item.driver_name || "",
    phone: item.phone || "",
    plate_number: item.plate_number || "",
    truck_length: item.truck_length || "",
    truck_type: item.truck_type || "",
    capacity_ton: item.capacity_ton ?? "",
    current_city: item.current_city || "",
    current_address: item.current_address || "",
    target_city: item.target_city || "",
    target_address: item.target_address || "",
    available_time: isoToLocalDatetime(item.available_time),
    remark: item.remark || "",
  });
}

async function saveDriver() {
  const payload: DriverPayload = {
    status: form.status,
    driver_name: emptyToNull(form.driver_name),
    phone: emptyToNull(form.phone),
    plate_number: emptyToNull(form.plate_number),
    truck_length: emptyToNull(form.truck_length),
    truck_type: emptyToNull(form.truck_type),
    capacity_ton: numberOrNull(form.capacity_ton),
    current_city: emptyToNull(form.current_city),
    current_address: emptyToNull(form.current_address),
    target_city: emptyToNull(form.target_city),
    target_address: emptyToNull(form.target_address),
    available_time: localDatetimeToIso(form.available_time),
    remark: emptyToNull(form.remark),
  };
  await store.saveDriver(payload, editingId.value);
  ElMessage.success(editingId.value ? "车源已更新" : "车源已保存");
  resetForm();
  await loadDrivers();
}

onMounted(() => {
  applyRouteQuery();
  loadDrivers().catch((error) => ElMessage.error(error.message));
});

watch(
  () => route.query,
  () => {
    applyRouteQuery();
    loadDrivers().catch((error) => ElMessage.error(error.message));
  },
);
</script>

<template>
  <section class="page-section drivers-page">
    <div class="drivers-hero">
      <div>
        <p class="eyebrow">车源池</p>
        <h3>车源管理</h3>
        <p>把车辆按“是否可派、在哪里、想去哪、能拉多少”组织起来，让调度快速找车、改状态、补信息。</p>
      </div>
      <div class="section-actions">
        <el-button tag="a" :href="`/api/admin/export/drivers?${buildParams().toString()}`" :icon="Download">导出</el-button>
        <el-button :icon="Refresh" :loading="store.loadingDrivers" @click="loadDrivers">刷新</el-button>
      </div>
    </div>

    <div class="drivers-stats">
      <div class="drivers-stat">
        <span>当前车源</span>
        <strong>{{ driverStats.total }}</strong>
        <small>{{ activeDriverCount }} 条可参与调度</small>
      </div>
      <div class="drivers-stat success">
        <span>空车可用</span>
        <strong>{{ driverStats.available }}</strong>
        <small>优先匹配</small>
      </div>
      <div class="drivers-stat warning">
        <span>在途</span>
        <strong>{{ driverStats.onTrip }}</strong>
        <small>关注返程</small>
      </div>
      <div class="drivers-stat">
        <span>离线</span>
        <strong>{{ driverStats.offline }}</strong>
        <small>暂不派单</small>
      </div>
    </div>

    <div class="drivers-layout">
      <section class="drivers-list-panel">
        <div class="drivers-panel-head">
          <div>
            <strong>车源列表</strong>
            <p>{{ filters.status ? statusLabel(filters.status) : "展示活跃状态车源" }}</p>
          </div>
          <span class="count-text">{{ store.drivers.length }} 条</span>
        </div>

        <div class="drivers-filter-bar">
          <el-select v-model="filters.status" placeholder="活跃状态" @change="loadDrivers">
            <el-option v-for="[value, label] in statusOptions" :key="value || 'active'" :value="value" :label="label" />
          </el-select>
          <el-input v-model="filters.q" clearable placeholder="司机、电话、车牌、地区" :prefix-icon="Search" @keyup.enter="loadDrivers" />
          <el-button type="primary" :icon="Search" @click="loadDrivers">筛选</el-button>
        </div>

        <el-table class="drivers-table" :data="store.drivers" v-loading="store.loadingDrivers" row-key="id" height="620">
          <el-table-column label="车源摘要" min-width="320">
            <template #default="{row}">
              <div class="business-summary driver-summary">
                <span class="business-summary-mark"><Van /></span>
                <div class="business-summary-body">
                  <strong>{{ vehicleTitle(row) }}</strong>
                  <p>{{ vehicleMeta(row) }}</p>
                  <div class="business-summary-tags">
                    <span><Phone /> {{ row.phone || "未填电话" }}</span>
                    <span><Tickets /> {{ capacityText(row) }}</span>
                    <span><Clock /> {{ fmtDate(row.available_time) }}</span>
                  </div>
                </div>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="110">
            <template #default="{row}"><el-tag :type="statusType(row.status)">{{ statusLabel(row.status) }}</el-tag></template>
          </el-table-column>
          <el-table-column label="位置/方向" min-width="260">
            <template #default="{row}">
              <div class="route-stack">
                <span><Location /> {{ locationPart(row.current_city || row.current_address) }}</span>
                <ArrowRight />
                <span>{{ locationPart(row.target_city || row.target_address) }}</span>
              </div>
              <p class="muted-line">{{ locationText(row) }} / {{ targetText(row) }}</p>
            </template>
          </el-table-column>
          <el-table-column label="可装时间" width="130">
            <template #default="{row}">{{ fmtDate(row.available_time) }}</template>
          </el-table-column>
          <el-table-column label="客户" min-width="140">
            <template #default="{row}">{{ row.customer_name || row.customer_phone || "-" }}</template>
          </el-table-column>
          <el-table-column label="操作" width="100" fixed="right">
            <template #default="{row}">
              <el-button text type="primary" :icon="Edit" @click="editDriver(row)">编辑</el-button>
            </template>
          </el-table-column>
        </el-table>
      </section>

      <aside class="drivers-form-panel">
        <div class="drivers-panel-head">
          <div>
            <strong>{{ editingId ? "编辑车源" : "新增车源" }}</strong>
            <p>{{ editingId ? `车源 #${editingId}` : "按派车必填信息快速补录" }}</p>
          </div>
          <el-tag :type="editingId ? 'warning' : 'success'">{{ editingId ? "编辑中" : "新建" }}</el-tag>
        </div>
        <el-form label-position="top" @submit.prevent="saveDriver">
          <div class="form-block">
            <p><User /> 司机与车辆</p>
            <el-form-item label="状态">
              <el-select v-model="form.status">
                <el-option value="available" label="空车可用" />
                <el-option value="on_trip" label="在途" />
                <el-option value="offline" label="离线" />
              </el-select>
            </el-form-item>
            <div class="form-grid-two">
              <el-form-item label="司机姓名"><el-input v-model="form.driver_name" /></el-form-item>
              <el-form-item label="手机号"><el-input v-model="form.phone" /></el-form-item>
            </div>
            <el-form-item label="车牌号"><el-input v-model="form.plate_number" /></el-form-item>
            <div class="form-grid-two">
              <el-form-item label="车长"><el-input v-model="form.truck_length" /></el-form-item>
              <el-form-item label="车型"><el-input v-model="form.truck_type" /></el-form-item>
            </div>
            <el-form-item label="载重/吨"><el-input v-model="form.capacity_ton" type="number" /></el-form-item>
          </div>

          <div class="form-block">
            <p><Location /> 位置与方向</p>
            <div class="form-grid-two">
              <el-form-item label="当前位置"><el-input v-model="form.current_city" /></el-form-item>
              <el-form-item label="期望方向"><el-input v-model="form.target_city" /></el-form-item>
            </div>
            <el-form-item label="当前位置详细地址"><el-input v-model="form.current_address" /></el-form-item>
            <el-form-item label="期望方向详细地址"><el-input v-model="form.target_address" /></el-form-item>
          </div>

          <div class="form-block">
            <p><Clock /> 可用时间</p>
            <el-form-item label="可装时间"><el-input v-model="form.available_time" type="datetime-local" /></el-form-item>
            <el-form-item label="备注" class="drivers-remark-field"><el-input v-model="form.remark" type="textarea" :rows="3" /></el-form-item>
          </div>
          <div class="form-actions">
            <el-button v-if="editingId" @click="resetForm">取消</el-button>
            <el-button type="primary" native-type="submit" :loading="store.savingDriver">
              {{ editingId ? "保存修改" : "新增车源" }}
            </el-button>
          </div>
        </el-form>
      </aside>
    </div>
  </section>
</template>
