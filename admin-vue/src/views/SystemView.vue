<script setup lang="ts">
import {Download, Refresh} from "@element-plus/icons-vue";
import {ElMessage} from "element-plus";
import {onMounted, reactive} from "vue";

import {useSystemStore} from "@/stores/system";
import {fmtDate} from "@/utils/format";

const store = useSystemStore();
const filters = reactive({
  q: "",
  entity_type: "",
  action: "",
});

function buildLogParams() {
  const params = new URLSearchParams({limit: "80"});
  if (filters.q) params.set("q", filters.q);
  if (filters.entity_type) params.set("entity_type", filters.entity_type);
  if (filters.action) params.set("action", filters.action);
  return params;
}

async function loadSystem() {
  await store.loadSystem(buildLogParams());
}

function toneType(tone?: string) {
  if (tone === "ok" || tone === "success") return "success";
  if (tone === "error" || tone === "danger" || tone === "down") return "danger";
  if (tone === "warn" || tone === "warning") return "warning";
  return "info";
}

onMounted(() => {
  loadSystem().catch((error) => ElMessage.error(error.message));
});
</script>

<template>
  <section class="page-section system-page">
    <div class="system-hero">
      <div>
        <p class="eyebrow">运行诊断</p>
        <h3>系统状态</h3>
        <p>集中查看告警、运行依赖、项目体检、地点解析和后台操作审计。</p>
      </div>
      <el-button :icon="Refresh" :loading="store.loadingSystem" @click="loadSystem">刷新</el-button>
    </div>

    <div class="system-stats">
      <div class="system-stat danger">
        <span>严重告警</span>
        <strong>{{ store.alerts?.critical_count ?? 0 }}</strong>
      </div>
      <div class="system-stat success">
        <span>运行正常</span>
        <strong>{{ store.runtimeHealth?.ready_count ?? 0 }}</strong>
      </div>
      <div class="system-stat">
        <span>项目体检分</span>
        <strong>{{ store.projectHealth?.completion_score ?? 0 }}</strong>
      </div>
      <div class="system-stat">
        <span>地点解析</span>
        <strong>{{ store.geoStatus?.resolved_locations ?? 0 }}/{{ store.geoStatus?.locations_seen ?? 0 }}</strong>
      </div>
    </div>

    <section class="system-panel">
      <div class="system-panel-head">
        <div>
          <strong>当前告警</strong>
          <p>{{ store.alerts?.items?.length || 0 }} 条告警项</p>
        </div>
      </div>
      <div class="diagnostic-list">
        <article v-for="item in store.alerts?.items || []" :key="item.key" class="diagnostic-item">
          <el-tag :type="toneType(item.tone)">{{ item.severity }}</el-tag>
          <div>
            <strong>{{ item.title }}</strong>
            <p>{{ item.summary }}</p>
            <small v-if="item.next_step">{{ item.next_step }}</small>
          </div>
          <em>{{ item.count }}</em>
        </article>
        <el-empty v-if="!(store.alerts?.items || []).length" description="暂无告警" />
      </div>
    </section>

    <div class="two-column-panels">
      <section class="system-panel">
        <div class="system-panel-head">
          <div>
            <strong>运行依赖</strong>
            <p>{{ store.runtimeHealth?.ready_count ?? 0 }} 正常，{{ store.runtimeHealth?.warning_count ?? 0 }} 警告</p>
          </div>
        </div>
        <div class="diagnostic-list">
          <article v-for="item in store.runtimeHealth?.items || []" :key="item.key" class="diagnostic-item">
            <el-tag :type="toneType(item.tone)">{{ item.status }}</el-tag>
            <div>
              <strong>{{ item.title }}</strong>
              <p>{{ item.summary }}</p>
              <small>{{ item.detail || item.next_step || "" }}</small>
            </div>
          </article>
        </div>
      </section>

      <section class="system-panel">
        <div class="system-panel-head">
          <div>
            <strong>项目体检</strong>
            <p>{{ store.projectHealth?.completion_score ?? 0 }} 分</p>
          </div>
        </div>
        <div class="diagnostic-list">
          <article v-for="item in store.projectHealth?.items || []" :key="item.key" class="diagnostic-item">
            <el-tag :type="toneType(item.tone)">{{ item.status }}</el-tag>
            <div>
              <strong>{{ item.title }}</strong>
              <p>{{ item.summary }}</p>
              <small>{{ item.next_step || "" }}</small>
            </div>
          </article>
        </div>
      </section>
    </div>

    <section class="system-panel">
      <div class="system-panel-head">
        <div>
          <strong>操作审计</strong>
          <p>{{ store.operationLogs.length }} 条最近操作</p>
        </div>
          <el-button tag="a" :href="`/api/admin/export/operation-logs?${buildLogParams().toString()}`" :icon="Download">
            导出
          </el-button>
      </div>
      <div class="operation-filter-bar">
        <el-input v-model="filters.q" clearable placeholder="搜索摘要/动作" @keyup.enter="loadSystem" />
        <el-select v-model="filters.entity_type" clearable placeholder="全部对象" @change="loadSystem">
          <el-option value="customer" label="客户" />
          <el-option value="cargo" label="货源" />
          <el-option value="driver" label="车源" />
          <el-option value="match" label="匹配" />
          <el-option value="message" label="消息" />
          <el-option value="follow_up" label="跟进" />
          <el-option value="session" label="会话" />
          <el-option value="geo_point" label="坐标" />
        </el-select>
        <el-select v-model="filters.action" clearable placeholder="全部动作" @change="loadSystem">
          <el-option value="create" label="新增" />
          <el-option value="update" label="修改" />
          <el-option value="reply" label="回复" />
          <el-option value="run" label="执行" />
          <el-option value="reprocess" label="重算" />
          <el-option value="draft_notice" label="草稿" />
        </el-select>
        <el-button type="primary" @click="loadSystem">筛选</el-button>
      </div>
      <el-table class="operation-log-table" :data="store.operationLogs" v-loading="store.loadingSystem" row-key="id" height="420">
        <el-table-column label="时间" width="130">
          <template #default="{row}">{{ fmtDate(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="对象" width="120">
          <template #default="{row}">{{ row.entity_type }} #{{ row.entity_id || "-" }}</template>
        </el-table-column>
        <el-table-column label="动作" width="110" prop="action" />
        <el-table-column label="摘要" min-width="260" prop="summary" />
      </el-table>
    </section>
  </section>
</template>
