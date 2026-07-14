import {createRouter, createWebHistory} from "vue-router";

import CargoView from "@/views/CargoView.vue";
import CustomersView from "@/views/CustomersView.vue";
import DictionariesView from "@/views/DictionariesView.vue";
import DriversView from "@/views/DriversView.vue";
import FollowUpsView from "@/views/FollowUpsView.vue";
import HeatmapView from "@/views/HeatmapView.vue";
import MapView from "@/views/MapView.vue";
import MatchesView from "@/views/MatchesView.vue";
import MessagesView from "@/views/MessagesView.vue";
import MigrationHome from "@/views/MigrationHome.vue";
import SessionsView from "@/views/SessionsView.vue";
import SystemView from "@/views/SystemView.vue";

export const routes = [
  {
    path: "/",
    name: "home",
    component: MigrationHome,
    meta: {title: "首页概览"},
  },
  {
    path: "/customers",
    name: "customers",
    component: CustomersView,
    meta: {title: "客户管理"},
  },
  {
    path: "/messages",
    name: "messages",
    component: MessagesView,
    meta: {title: "消息管理"},
  },
  {
    path: "/sessions",
    name: "sessions",
    component: SessionsView,
    meta: {title: "会话中心"},
  },
  {
    path: "/cargo",
    name: "cargo",
    component: CargoView,
    meta: {title: "货源管理"},
  },
  {
    path: "/drivers",
    name: "drivers",
    component: DriversView,
    meta: {title: "车源管理"},
  },
  {
    path: "/matches",
    name: "matches",
    component: MatchesView,
    meta: {title: "匹配调度"},
  },
  {
    path: "/followups",
    name: "followups",
    component: FollowUpsView,
    meta: {title: "跟进管理"},
  },
  {
    path: "/map",
    name: "map",
    component: MapView,
    meta: {title: "地图调度"},
  },
  {
    path: "/heatmap",
    name: "heatmap",
    component: HeatmapView,
    meta: {title: "热力图匹配"},
  },
  {
    path: "/system",
    name: "system",
    component: SystemView,
    meta: {title: "系统状态"},
  },
  {
    path: "/dictionaries",
    name: "dictionaries",
    component: DictionariesView,
    meta: {title: "词库管理"},
  },
];

const router = createRouter({
  history: createWebHistory("/admin-vue/"),
  routes,
});

export default router;
