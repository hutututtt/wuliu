import {defineStore} from "pinia";

import {
  fetchAlerts,
  fetchDashboard,
  fetchDispatchMap,
  fetchGeoStatus,
  fetchOperationLogs,
  fetchProjectHealth,
  fetchRuntimeHealth,
  type AlertsRead,
  type DashboardRead,
  type DispatchMapRead,
  type GeoStatus,
  type OperationLog,
  type ProjectHealth,
  type RuntimeHealth,
} from "@/api/system";

export const useSystemStore = defineStore("system", {
  state: () => ({
    dashboard: null as DashboardRead | null,
    geoStatus: null as GeoStatus | null,
    runtimeHealth: null as RuntimeHealth | null,
    alerts: null as AlertsRead | null,
    projectHealth: null as ProjectHealth | null,
    operationLogs: [] as OperationLog[],
    dispatchMap: null as DispatchMapRead | null,
    loadingSystem: false,
    loadingMap: false,
  }),
  actions: {
    async loadSystem(params: URLSearchParams) {
      this.loadingSystem = true;
      try {
        const results = await Promise.allSettled([
          fetchDashboard(),
          fetchGeoStatus(),
          fetchRuntimeHealth(),
          fetchAlerts(),
          fetchProjectHealth(),
          fetchOperationLogs(params),
        ]);
        if (results[0].status === "fulfilled") this.dashboard = results[0].value as DashboardRead;
        if (results[1].status === "fulfilled") this.geoStatus = results[1].value as GeoStatus;
        if (results[2].status === "fulfilled") this.runtimeHealth = results[2].value as RuntimeHealth;
        if (results[3].status === "fulfilled") this.alerts = results[3].value as AlertsRead;
        if (results[4].status === "fulfilled") this.projectHealth = results[4].value as ProjectHealth;
        if (results[5].status === "fulfilled") this.operationLogs = results[5].value as OperationLog[];
      } finally {
        this.loadingSystem = false;
      }
    },
    async loadDispatchMap(mode: string) {
      this.loadingMap = true;
      try {
        this.dispatchMap = await fetchDispatchMap(mode);
      } finally {
        this.loadingMap = false;
      }
    },
  },
});
