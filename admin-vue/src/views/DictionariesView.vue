<script setup lang="ts">
import {MagicStick, Refresh, Search, Sort} from "@element-plus/icons-vue";
import {ElMessage} from "element-plus";
import {computed, onMounted, reactive, ref, watch} from "vue";

import type {DictionaryPayload} from "@/api/dictionaries";
import {useDictionariesStore} from "@/stores/dictionaries";

const dictionaryMeta: Record<string, {hint: string; tone: string}> = {
  city: {hint: "装卸城市、线路表达、常见简称", tone: "blue"},
  cities: {hint: "装卸城市、线路表达、常见简称", tone: "blue"},
  goods: {hint: "货物品类、材质、包装和行业叫法", tone: "green"},
  truck: {hint: "车型、车长、载重和车辆描述", tone: "amber"},
  trucks: {hint: "车型、车长、载重和车辆描述", tone: "amber"},
  site: {hint: "园区、仓库、市场等地点别名", tone: "violet"},
  sites: {hint: "园区、仓库、市场等地点别名", tone: "violet"},
};

const store = useDictionariesStore();
const drafts = reactive<Record<string, string>>({});
const parserText = ref("");
const parserCustomerId = ref<number | null>(null);
const searchDrafts = reactive<Record<string, string>>({});

const entries = computed(() =>
  store.entries.sort((a, b) => a.label.localeCompare(b.label, "zh-CN")),
);

watch(
  () => store.dictionaries,
  (next) => {
    Object.values(next).forEach((dictionary) => {
      drafts[dictionary.name] = dictionary.words.join("\n");
    });
  },
  {deep: true},
);

function wordsFromDraft(dictionary: DictionaryPayload) {
  return (drafts[dictionary.name] || "")
    .split("\n")
    .map((word) => word.trim())
    .filter(Boolean);
}

function draftCount(dictionary: DictionaryPayload) {
  return wordsFromDraft(dictionary).length;
}

function metaFor(dictionary: DictionaryPayload) {
  return dictionaryMeta[dictionary.name] || {hint: "业务识别词条", tone: "slate"};
}

async function saveDictionary(dictionary: DictionaryPayload) {
  const saved = await store.save(dictionary.name, wordsFromDraft(dictionary));
  drafts[dictionary.name] = saved.words.join("\n");
  ElMessage.success(`${saved.label}已保存，共 ${saved.count} 个词`);
}

function sortDictionary(dictionary: DictionaryPayload) {
  const words = [...new Set((drafts[dictionary.name] || "").split(/\s+/).map((word) => word.trim()).filter(Boolean))];
  drafts[dictionary.name] = words.sort((a, b) => a.localeCompare(b, "zh-CN")).join("\n");
}

async function runParserDebug() {
  const text = parserText.value.trim();
  if (!text) {
    ElMessage.warning("先输入一条客户消息");
    return;
  }
  await store.debugParser(text, parserCustomerId.value || null);
}

onMounted(() => {
  store.load().catch((error) => ElMessage.error(error.message));
});
</script>

<template>
  <section class="page-section dictionary-workbench">
    <div class="dictionary-hero">
      <div>
        <p class="eyebrow">规则识别</p>
        <h3>词库管理</h3>
        <p>维护分类器的核心业务词表，让客户原话能稳定落到城市、货物、车型和地点字段。</p>
      </div>
      <div class="dictionary-hero-actions">
        <span>{{ entries.length }} 组词库</span>
        <el-button :icon="Refresh" :loading="store.loading" @click="store.load()">刷新</el-button>
      </div>
    </div>

    <el-empty v-if="!store.loading && !entries.length" description="暂无词库" />
    <div v-else class="dictionary-layout">
      <div class="dictionary-grid">
        <section
          v-for="dictionary in entries"
          :key="dictionary.name"
          class="dictionary-card"
          :class="`tone-${metaFor(dictionary).tone}`"
        >
          <div class="dictionary-head">
            <div class="dictionary-mark">{{ dictionary.label.slice(0, 1) }}</div>
            <div>
              <strong>{{ dictionary.label }}</strong>
              <p>{{ metaFor(dictionary).hint }}</p>
            </div>
            <div class="dictionary-count">
              <strong>{{ draftCount(dictionary) }}</strong>
              <span>当前词数</span>
            </div>
          </div>

          <el-input
            v-model="searchDrafts[dictionary.name]"
            class="dictionary-search"
            clearable
            :prefix-icon="Search"
            :placeholder="`搜索${dictionary.label.replace('词库', '')}关键词`"
          />

          <el-input
            v-model="drafts[dictionary.name]"
            class="dictionary-editor"
            type="textarea"
            :autosize="{minRows: 11, maxRows: 18}"
            spellcheck="false"
          />

          <div class="dictionary-foot">
            <span>已保存 {{ dictionary.count }} 个词</span>
            <div>
              <el-button :icon="Sort" @click="sortDictionary(dictionary)">排序去重</el-button>
              <el-button
                type="primary"
                :loading="store.saving[dictionary.name]"
                @click="saveDictionary(dictionary)"
              >
                保存
              </el-button>
            </div>
          </div>
        </section>
      </div>

      <aside class="parser-panel">
        <div class="parser-head">
          <div>
            <strong>消息解析调试</strong>
            <p>输入客户原话，检查分类和结构化字段</p>
          </div>
          <el-tag type="info">Debug</el-tag>
        </div>

        <div class="parser-form">
          <el-input
            v-model="parserText"
            type="textarea"
            :rows="8"
            placeholder="例如：临汾到郑州 10吨钢卷 明天装车"
          />
          <div class="parser-actions">
            <el-input-number v-model="parserCustomerId" :min="1" placeholder="客户ID" controls-position="right" />
            <el-button type="primary" :icon="MagicStick" :loading="store.parserLoading" @click="runParserDebug">
              解析
            </el-button>
          </div>
        </div>

        <pre class="parser-result">{{ store.parserResult || "输入一句客户消息后查看分类和结构化字段。" }}</pre>
      </aside>
    </div>
  </section>
</template>
