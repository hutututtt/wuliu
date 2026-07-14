<script setup lang="ts">
import {
  Bell,
  Box,
  Document,
  Grid,
  House,
  Location,
  MapLocation,
  Message,
  Setting,
  Ship,
  User,
} from "@element-plus/icons-vue";
import {computed} from "vue";
import {useRoute} from "vue-router";

import MatchNotificationDock from "@/components/MatchNotificationDock.vue";

const route = useRoute();

const navGroups = [
  {
    label: "",
    items: [{path: "/", label: "首页概览", icon: House}],
  },
  {
    label: "业务管理",
    items: [
      {path: "/dictionaries", label: "词库管理", icon: Grid},
      {path: "/customers", label: "客户管理", icon: User},
      {path: "/messages", label: "消息管理", icon: Message},
      {path: "/sessions", label: "会话中心", icon: Document},
    ],
  },
  {
    label: "资源管理",
    items: [
      {path: "/cargo", label: "货源管理", icon: Box},
      {path: "/drivers", label: "车源管理", icon: Ship},
    ],
  },
  {
    label: "基础配置",
    items: [
      {path: "/matches", label: "匹配调度", icon: Location},
      {path: "/map", label: "地图调度", icon: MapLocation},
    ],
  },
  {
    label: "系统管理",
    items: [
      {path: "/followups", label: "跟进管理", icon: Bell},
      {path: "/system", label: "系统状态", icon: Setting},
    ],
  },
];

const pageTitle = computed(() => String(route.meta.title || "物流企微后台"));
</script>

<template>
  <el-container class="admin-shell">
    <el-aside class="sidebar" width="212px">
      <div class="brand">
        <div class="brand-mark"><Ship /></div>
        <div>
          <h1>物流企微后台</h1>
          <p>高效 · 智能 · 协同</p>
        </div>
      </div>

      <nav class="nav-list">
        <div v-for="group in navGroups" :key="group.label || 'root'" class="nav-group">
          <p v-if="group.label" class="nav-group-title">{{ group.label }}</p>
          <RouterLink
            v-for="item in group.items"
            :key="`${group.label}-${item.path}-${item.label}`"
            class="nav-item"
            :to="item.path"
          >
            <el-icon><component :is="item.icon" /></el-icon>
            <span>{{ item.label }}</span>
          </RouterLink>
        </div>
      </nav>

      <div class="sidebar-user">
        <span class="sidebar-user-avatar">管</span>
        <div>
          <strong>管理员</strong>
          <small>超级管理员</small>
        </div>
        <span class="sidebar-user-caret">⌄</span>
      </div>
    </el-aside>

    <el-container class="main-pane">
      <el-header class="topbar" height="72px">
        <div>
          <p>Logistics Desk</p>
          <h2>{{ pageTitle }}</h2>
        </div>
        <el-button tag="a" href="/admin" :icon="House" plain>后台首页</el-button>
      </el-header>

      <el-main class="content" :class="{'content--map': route.name === 'map'}">
        <RouterView />
      </el-main>
    </el-container>
    <MatchNotificationDock v-if="route.name !== 'map'" />
  </el-container>
</template>
