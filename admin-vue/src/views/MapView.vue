<script setup lang="ts">
import {Box, Close, Location, Van} from "@element-plus/icons-vue";
import {ElMessage} from "element-plus";
import {computed, createVNode, nextTick, onBeforeUnmount, onMounted, ref, render as renderVNode} from "vue";

import {fetchDispatchMap, type DispatchMapPoint, type DispatchMapRead} from "@/api/system";
import {fmtDate} from "@/utils/format";

interface PointGroup {
  longitude: number;
  latitude: number;
  cargoPoints: DispatchMapPoint[];
  driverPoints: DispatchMapPoint[];
  location: string;
}

const loading = ref(false);
const mapError = ref("");
const mapCanvas = ref<HTMLDivElement | null>(null);
const mapPayload = ref<DispatchMapRead | null>(null);
const points = ref<DispatchMapPoint[]>([]);
const amapInstance = ref<any>(null);

let amapPromise: Promise<any> | null = null;
let markers: any[] = [];
let markerIconRoots: HTMLElement[] = [];
let infoWindow: any = null;
let infoIconRoots: HTMLElement[] = [];

const cargoPoints = computed(() => points.value.filter((point) => point.role === "cargo_pickup"));
const driverPoints = computed(() => points.value.filter((point) => point.role === "driver_current"));

async function loadPoints() {
  loading.value = true;
  mapError.value = "";
  try {
    const [cargoMap, driverMap] = await Promise.all([fetchDispatchMap("cargo"), fetchDispatchMap("drivers")]);
    mapPayload.value = cargoMap.amap_js_key ? cargoMap : driverMap;

    const merged = new Map<string, DispatchMapPoint>();
    for (const point of cargoMap.points) {
      if (point.role === "cargo_pickup") merged.set(point.id, point);
    }
    for (const point of driverMap.points) {
      if (point.role === "driver_current") merged.set(point.id, point);
    }
    points.value = [...merged.values()];

    await nextTick();
    await renderMap();
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    mapError.value = message;
    ElMessage.error(message);
  } finally {
    loading.value = false;
  }
}

async function loadAmapSdk() {
  const payload = mapPayload.value;
  if (!payload?.amap_js_key_configured || !payload.amap_js_key) throw new Error("未配置高德 JS Key");
  if ((window as any).AMap) return (window as any).AMap;
  if (amapPromise) return amapPromise;

  if (payload.amap_security_js_code) {
    (window as any)._AMapSecurityConfig = {securityJsCode: payload.amap_security_js_code};
  }

  amapPromise = new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = `https://webapi.amap.com/maps?v=2.0&key=${encodeURIComponent(payload.amap_js_key || "")}`;
    script.async = true;
    script.onload = () =>
      (window as any).AMap ? resolve((window as any).AMap) : reject(new Error("高德地图服务加载异常"));
    script.onerror = () => reject(new Error("高德地图服务暂时无法连接"));
    document.head.appendChild(script);
  });
  return amapPromise;
}

function clearMapObjects() {
  closeInfoWindow();
  if (amapInstance.value && markers.length) amapInstance.value.remove(markers);
  markers = [];
  for (const root of markerIconRoots) renderVNode(null, root);
  markerIconRoots = [];
}

function createPin(kind: "cargo" | "driver", count: number) {
  const pin = document.createElement("span");
  pin.className = `smart-map-pin ${kind}`;
  const iconRoot = document.createElement("span");
  iconRoot.className = "smart-map-pin-icon";
  renderVNode(createVNode(kind === "driver" ? Van : Box), iconRoot);
  markerIconRoots.push(iconRoot);
  pin.appendChild(iconRoot);

  if (count > 1) {
    const countLabel = document.createElement("strong");
    countLabel.className = "smart-map-pin-count";
    countLabel.textContent = count.toLocaleString("zh-CN");
    pin.appendChild(countLabel);
  }
  return pin;
}

function groupPoints() {
  const groups = new Map<string, PointGroup>();
  for (const point of points.value) {
    const key = `${point.longitude.toFixed(6)},${point.latitude.toFixed(6)}`;
    const group = groups.get(key) || {
      longitude: point.longitude,
      latitude: point.latitude,
      cargoPoints: [],
      driverPoints: [],
      location: point.location,
    };
    if (point.role === "driver_current") group.driverPoints.push(point);
    if (point.role === "cargo_pickup") group.cargoPoints.push(point);
    groups.set(key, group);
  }
  return [...groups.values()];
}

function createMarkerContent(group: PointGroup) {
  const marker = document.createElement("div");
  marker.className = "smart-location-marker";
  const labels: string[] = [];
  if (group.cargoPoints.length) {
    marker.appendChild(createPin("cargo", group.cargoPoints.length));
    labels.push(`${group.cargoPoints.length} 个货源`);
  }
  if (group.driverPoints.length) {
    marker.appendChild(createPin("driver", group.driverPoints.length));
    labels.push(`${group.driverPoints.length} 个车源`);
  }
  marker.title = `${group.location}：${labels.join("，")}`;
  marker.setAttribute("aria-label", marker.title);
  return marker;
}

function clearInfoIcons() {
  for (const root of infoIconRoots) renderVNode(null, root);
  infoIconRoots = [];
}

function setMapInteractionEnabled(enabled: boolean) {
  amapInstance.value?.setStatus?.({
    scrollWheel: enabled,
    dragEnable: enabled,
  });
}

function closeInfoWindow() {
  setMapInteractionEnabled(true);
  infoWindow?.close?.();
  clearInfoIcons();
}

function createInfoIcon(component: typeof Box, className: string) {
  const root = document.createElement("span");
  root.className = className;
  renderVNode(createVNode(component), root);
  infoIconRoots.push(root);
  return root;
}

function statusLabel(status: string | null) {
  if (!status) return "状态未知";
  return (
    {
      available: "可接单",
      on_trip: "运输中",
      offline: "离线",
      collecting: "待补充",
      pending_match: "待匹配",
      matched: "已匹配",
      completed: "已完成",
      cancelled: "已取消",
    }[status] || status
  );
}

function sourceLabel(source: string) {
  return (
    {
      amap: "高德地图",
      amap_geocode: "高德解析",
      cache: "坐标缓存",
      cached: "坐标缓存",
      offline: "本地坐标",
      manual: "人工维护",
    }[source] || source || "来源未知"
  );
}

function createInfoItem(point: DispatchMapPoint) {
  const item = document.createElement("li");
  item.className = "coordinate-info-item";

  const heading = document.createElement("div");
  heading.className = "coordinate-info-item-head";
  const title = document.createElement("strong");
  title.textContent = point.title;
  const status = document.createElement("span");
  status.textContent = statusLabel(point.status);
  heading.append(title, status);
  item.appendChild(heading);

  const summaryText = [point.subtitle, point.customer_name].filter(Boolean);
  if (summaryText.length) {
    const summary = document.createElement("p");
    summary.textContent = [...new Set(summaryText)].join(" · ");
    item.appendChild(summary);
  }

  const meta = document.createElement("div");
  meta.className = "coordinate-info-item-meta";
  const identity = point.entity_type === "cargo" ? `货源 #${point.entity_id}` : `车辆 #${point.entity_id}`;
  const updated = point.updated_at ? `更新 ${fmtDate(point.updated_at)}` : "";
  for (const text of [identity, point.location, sourceLabel(point.source), updated].filter(Boolean)) {
    const value = document.createElement("span");
    value.textContent = text;
    meta.appendChild(value);
  }
  item.appendChild(meta);
  return item;
}

function createInfoSection(kind: "cargo" | "driver", items: DispatchMapPoint[]) {
  const section = document.createElement("section");
  section.className = `coordinate-info-section ${kind}`;

  const head = document.createElement("div");
  head.className = "coordinate-info-section-head";
  head.appendChild(createInfoIcon(kind === "cargo" ? Box : Van, "coordinate-info-section-icon"));
  const title = document.createElement("h5");
  title.textContent = kind === "cargo" ? "货源" : "车源";
  const count = document.createElement("strong");
  count.textContent = items.length.toLocaleString("zh-CN");
  head.append(title, count);
  section.appendChild(head);

  const list = document.createElement("ul");
  const sortedItems = [...items].sort((a, b) => a.title.localeCompare(b.title, "zh-CN"));
  for (const point of sortedItems) list.appendChild(createInfoItem(point));
  section.appendChild(list);
  return section;
}

function createInfoWindowContent(group: PointGroup) {
  const panel = document.createElement("div");
  panel.className = "coordinate-info-window";
  panel.addEventListener("click", (event) => event.stopPropagation());
  for (const eventName of [
    "wheel",
    "mousewheel",
    "touchstart",
    "touchmove",
    "pointerdown",
    "mousedown",
    "dblclick",
  ]) {
    panel.addEventListener(eventName, (event) => event.stopPropagation(), {passive: true});
  }
  panel.addEventListener("pointerenter", () => setMapInteractionEnabled(false));
  panel.addEventListener("mouseenter", () => setMapInteractionEnabled(false));
  panel.addEventListener("pointerleave", () => setMapInteractionEnabled(true));
  panel.addEventListener("mouseleave", () => setMapInteractionEnabled(true));

  const head = document.createElement("header");
  head.className = "coordinate-info-head";
  head.appendChild(createInfoIcon(Location, "coordinate-info-location-icon"));

  const heading = document.createElement("div");
  heading.className = "coordinate-info-heading";
  const eyebrow = document.createElement("span");
  eyebrow.textContent = "坐标点位";
  const title = document.createElement("h4");
  title.textContent = group.location;
  heading.append(eyebrow, title);
  head.appendChild(heading);

  const closeButton = document.createElement("button");
  closeButton.type = "button";
  closeButton.className = "coordinate-info-close";
  closeButton.title = "关闭";
  closeButton.setAttribute("aria-label", "关闭坐标信息");
  closeButton.appendChild(createInfoIcon(Close, "coordinate-info-close-icon"));
  closeButton.addEventListener("click", (event) => {
    event.stopPropagation();
    closeInfoWindow();
  });
  head.appendChild(closeButton);
  panel.appendChild(head);

  const coordinate = document.createElement("div");
  coordinate.className = "coordinate-info-coordinate";
  for (const [label, value] of [
    ["经度", group.longitude.toFixed(6)],
    ["纬度", group.latitude.toFixed(6)],
  ]) {
    const field = document.createElement("div");
    const fieldLabel = document.createElement("span");
    fieldLabel.textContent = label;
    const fieldValue = document.createElement("strong");
    fieldValue.textContent = value;
    field.append(fieldLabel, fieldValue);
    coordinate.appendChild(field);
  }
  panel.appendChild(coordinate);

  const summary = document.createElement("div");
  summary.className = "coordinate-info-summary";
  if (group.cargoPoints.length) {
    const cargo = document.createElement("span");
    cargo.className = "cargo";
    cargo.textContent = `货源 ${group.cargoPoints.length}`;
    summary.appendChild(cargo);
  }
  if (group.driverPoints.length) {
    const driver = document.createElement("span");
    driver.className = "driver";
    driver.textContent = `车源 ${group.driverPoints.length}`;
    summary.appendChild(driver);
  }
  panel.appendChild(summary);

  const body = document.createElement("div");
  body.className = "coordinate-info-body";
  if (group.cargoPoints.length) body.appendChild(createInfoSection("cargo", group.cargoPoints));
  if (group.driverPoints.length) body.appendChild(createInfoSection("driver", group.driverPoints));
  panel.appendChild(body);
  return panel;
}

function openInfoWindow(AMap: any, group: PointGroup) {
  closeInfoWindow();
  const content = createInfoWindowContent(group);
  if (!infoWindow) {
    infoWindow = new AMap.InfoWindow({
      isCustom: true,
      content,
      anchor: "bottom-center",
      offset: new AMap.Pixel(0, -46),
      autoMove: true,
      closeWhenClickMap: true,
    });
  } else {
    infoWindow.setContent(content);
  }
  infoWindow.open(amapInstance.value, [group.longitude, group.latitude]);
}

function renderPoints(AMap: any) {
  markers = groupPoints().map((group) => {
    const markerWidth = group.cargoPoints.length && group.driverPoints.length ? 72 : 34;
    const marker = new AMap.Marker({
      position: [group.longitude, group.latitude],
      content: createMarkerContent(group),
      offset: new AMap.Pixel(-Math.round(markerWidth / 2), -40),
      title: group.location,
      zIndex: 120,
      bubble: false,
    });
    marker.on("click", () => openInfoWindow(AMap, group));
    amapInstance.value.add(marker);
    return marker;
  });
}

function fitPoints(AMap: any) {
  if (!amapInstance.value || !points.value.length) return;
  if (points.value.length === 1) {
    const point = points.value[0];
    amapInstance.value.setZoomAndCenter(11, [point.longitude, point.latitude]);
    return;
  }

  const lngs = points.value.map((point) => point.longitude);
  const lats = points.value.map((point) => point.latitude);
  amapInstance.value.setBounds(
    new AMap.Bounds(
      new AMap.LngLat(Math.min(...lngs), Math.min(...lats)),
      new AMap.LngLat(Math.max(...lngs), Math.max(...lats)),
    ),
    false,
    [48, 48, 48, 48],
    12,
  );
}

async function renderMap() {
  if (!mapCanvas.value || !mapPayload.value) return;
  try {
    const AMap = await loadAmapSdk();

    if (!amapInstance.value) {
      amapInstance.value = new AMap.Map(mapCanvas.value, {
        zoom: 5,
        center: [104.1954, 35.8617],
        viewMode: "2D",
        mapStyle: "amap://styles/fresh",
        showLabel: true,
        resizeEnable: true,
      });
    }

    clearMapObjects();
    renderPoints(AMap);
    fitPoints(AMap);
  } catch (error) {
    mapError.value = error instanceof Error ? error.message : String(error);
  }
}

onMounted(loadPoints);

onBeforeUnmount(() => {
  clearMapObjects();
  infoWindow = null;
  amapInstance.value?.destroy?.();
  amapInstance.value = null;
});
</script>

<template>
  <section class="simple-map-page" data-testid="simple-map-page" v-loading="loading">
    <div ref="mapCanvas" class="simple-map-canvas"></div>

    <div v-if="!mapError" class="simple-map-legend" aria-label="地图图例">
      <span class="legend-item cargo">
        <i><Box /></i>
        <b>货源</b>
      </span>
      <em></em>
      <span class="legend-item driver">
        <i><Van /></i>
        <b>车源</b>
      </span>
    </div>

    <div v-if="mapError" class="simple-map-error">
      <strong>{{ mapError }}</strong>
    </div>
  </section>
</template>

<style scoped>
.simple-map-page {
  position: relative;
  width: 100%;
  height: calc(100vh - 72px);
  min-height: 520px;
  overflow: hidden;
  background: #edf1f4;
}

.simple-map-canvas {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
}

.simple-map-legend {
  position: absolute;
  top: 12px;
  left: 12px;
  z-index: 3;
  display: flex;
  min-height: 44px;
  align-items: center;
  gap: 7px;
  border: 1px solid rgba(211, 219, 226, 0.95);
  border-radius: 7px;
  background: rgba(255, 255, 255, 0.94);
  padding: 5px 7px;
  color: #344255;
  box-shadow: 0 8px 24px rgba(30, 43, 60, 0.12);
  backdrop-filter: blur(12px);
}

.legend-item {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 0 5px 0 1px;
}

.legend-item i {
  display: grid;
  width: 28px;
  height: 28px;
  place-items: center;
  border-radius: 7px;
}

.legend-item i svg {
  width: 15px;
  height: 15px;
}

.legend-item b {
  font-size: 11px;
  font-weight: 800;
}

.legend-item.cargo i {
  background: #eaf1ff;
  color: #2f6fed;
}

.legend-item.driver i {
  background: #e6f6f1;
  color: #0b8b6b;
}

.simple-map-legend > em {
  width: 1px;
  height: 22px;
  background: #e3e8ed;
  font-style: normal;
}

.simple-map-error {
  position: absolute;
  top: 50%;
  left: 50%;
  z-index: 3;
  border: 1px solid #dce3ea;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.96);
  padding: 18px 22px;
  color: #526173;
  box-shadow: 0 12px 30px rgba(30, 43, 60, 0.13);
  font-size: 13px;
  transform: translate(-50%, -50%);
}

:global(.content.content--map) {
  padding: 0;
}

:global(.smart-map-pin) {
  --pin-color: #2f6fed;
  position: relative;
  width: 34px;
  height: 40px;
  cursor: default;
  transition: transform 0.16s ease;
}

:global(.smart-location-marker) {
  display: flex;
  align-items: flex-start;
  gap: 4px;
}

:global(.smart-map-pin:hover) {
  transform: translateY(-2px);
}

:global(.smart-map-pin.driver) {
  --pin-color: #0b9774;
}

:global(.smart-map-pin::after) {
  position: absolute;
  top: 26px;
  left: 13px;
  width: 9px;
  height: 9px;
  border-right: 2px solid #ffffff;
  border-bottom: 2px solid #ffffff;
  background: var(--pin-color);
  content: "";
  transform: rotate(45deg);
}

:global(.smart-map-pin-icon) {
  position: relative;
  z-index: 1;
  display: grid;
  width: 34px;
  height: 34px;
  place-items: center;
  border: 2px solid #ffffff;
  border-radius: 10px;
  background: var(--pin-color);
  box-shadow: 0 7px 18px rgba(25, 38, 55, 0.24);
  color: #ffffff;
}

:global(.smart-map-pin-icon svg) {
  width: 17px;
  height: 17px;
}

.simple-map-error {
  max-width: min(320px, calc(100% - 32px));
}

:global(.smart-map-pin-count) {
  position: absolute;
  top: -6px;
  right: -8px;
  z-index: 3;
  display: grid;
  min-width: 20px;
  height: 20px;
  place-items: center;
  border: 2px solid #ffffff;
  border-radius: 10px;
  background: #27374a;
  padding: 0 4px;
  color: #ffffff;
  box-shadow: 0 4px 10px rgba(25, 38, 55, 0.22);
  font-size: 9px;
  font-weight: 900;
  font-variant-numeric: tabular-nums;
}

:global(.coordinate-info-window) {
  position: relative;
  display: grid;
  width: min(390px, calc(100vw - 28px));
  border: 1px solid rgba(211, 220, 228, 0.98);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.98);
  box-shadow: 0 18px 48px rgba(24, 38, 55, 0.22);
  color: #233143;
  backdrop-filter: blur(12px);
  font-family: Inter, "PingFang SC", "Microsoft YaHei", system-ui, sans-serif;
}

:global(.coordinate-info-window::after) {
  position: absolute;
  bottom: -8px;
  left: calc(50% - 8px);
  width: 14px;
  height: 14px;
  border-right: 1px solid #d3dce4;
  border-bottom: 1px solid #d3dce4;
  background: #ffffff;
  content: "";
  transform: rotate(45deg);
}

:global(.coordinate-info-head) {
  display: grid;
  grid-template-columns: 34px minmax(0, 1fr) 28px;
  gap: 10px;
  align-items: center;
  border-bottom: 1px solid #e8edf1;
  padding: 14px 14px 12px;
}

:global(.coordinate-info-location-icon) {
  display: grid;
  width: 34px;
  height: 34px;
  place-items: center;
  border-radius: 8px;
  background: #edf3fb;
  color: #346da9;
}

:global(.coordinate-info-location-icon svg) {
  width: 17px;
  height: 17px;
}

:global(.coordinate-info-heading) {
  display: grid;
  min-width: 0;
  gap: 2px;
}

:global(.coordinate-info-heading > span) {
  color: #8994a2;
  font-size: 9px;
  font-weight: 750;
}

:global(.coordinate-info-heading h4) {
  margin: 0;
  overflow: hidden;
  color: #1f2c3b;
  font-size: 15px;
  font-weight: 850;
  letter-spacing: 0;
  line-height: 1.35;
  text-overflow: ellipsis;
  white-space: nowrap;
}

:global(.coordinate-info-close) {
  display: grid;
  width: 28px;
  height: 28px;
  place-items: center;
  border: 0;
  border-radius: 6px;
  background: transparent;
  padding: 0;
  color: #7f8a98;
  cursor: pointer;
}

:global(.coordinate-info-close:hover) {
  background: #f0f3f6;
  color: #344255;
}

:global(.coordinate-info-close-icon),
:global(.coordinate-info-close-icon svg) {
  width: 14px;
  height: 14px;
}

:global(.coordinate-info-coordinate) {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1px;
  background: #e8edf1;
  border-bottom: 1px solid #e8edf1;
}

:global(.coordinate-info-coordinate > div) {
  display: grid;
  gap: 3px;
  background: #f8fafb;
  padding: 10px 14px;
}

:global(.coordinate-info-coordinate span) {
  color: #8a95a3;
  font-size: 9px;
}

:global(.coordinate-info-coordinate strong) {
  color: #344255;
  font-size: 12px;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}

:global(.coordinate-info-summary) {
  display: flex;
  gap: 7px;
  border-bottom: 1px solid #e8edf1;
  padding: 9px 14px;
}

:global(.coordinate-info-summary span) {
  display: inline-flex;
  min-height: 24px;
  align-items: center;
  border-radius: 6px;
  padding: 0 8px;
  font-size: 10px;
  font-weight: 800;
}

:global(.coordinate-info-summary .cargo) {
  background: #eaf1ff;
  color: #2f6fed;
}

:global(.coordinate-info-summary .driver) {
  background: #e6f6f1;
  color: #0b8b6b;
}

:global(.coordinate-info-body) {
  max-height: min(360px, calc(100vh - 300px));
  overflow-y: auto;
  overscroll-behavior: contain;
  touch-action: pan-y;
  -webkit-overflow-scrolling: touch;
  border-radius: 0 0 8px 8px;
  scrollbar-color: #c6ced7 transparent;
  scrollbar-width: thin;
}

:global(.coordinate-info-section + .coordinate-info-section) {
  border-top: 8px solid #f2f4f6;
}

:global(.coordinate-info-section-head) {
  position: sticky;
  top: 0;
  z-index: 2;
  display: grid;
  min-height: 38px;
  grid-template-columns: 24px minmax(0, 1fr) auto;
  gap: 8px;
  align-items: center;
  border-bottom: 1px solid #e8edf1;
  background: rgba(255, 255, 255, 0.98);
  padding: 0 14px;
}

:global(.coordinate-info-section-icon) {
  display: grid;
  width: 24px;
  height: 24px;
  place-items: center;
  border-radius: 6px;
}

:global(.coordinate-info-section-icon svg) {
  width: 13px;
  height: 13px;
}

:global(.coordinate-info-section.cargo .coordinate-info-section-icon) {
  background: #eaf1ff;
  color: #2f6fed;
}

:global(.coordinate-info-section.driver .coordinate-info-section-icon) {
  background: #e6f6f1;
  color: #0b8b6b;
}

:global(.coordinate-info-section-head h5) {
  margin: 0;
  color: #344255;
  font-size: 11px;
  font-weight: 850;
  letter-spacing: 0;
}

:global(.coordinate-info-section-head > strong) {
  display: inline-grid;
  min-width: 24px;
  height: 20px;
  place-items: center;
  border-radius: 5px;
  background: #eef1f4;
  padding: 0 5px;
  color: #526173;
  font-size: 9px;
  font-weight: 850;
  font-variant-numeric: tabular-nums;
}

:global(.coordinate-info-section ul) {
  margin: 0;
  padding: 0;
  list-style: none;
}

:global(.coordinate-info-item) {
  display: grid;
  gap: 4px;
  border-bottom: 1px solid #edf0f3;
  padding: 10px 14px;
}

:global(.coordinate-info-item:last-child) {
  border-bottom: 0;
}

:global(.coordinate-info-item-head) {
  display: flex;
  min-width: 0;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

:global(.coordinate-info-item-head strong) {
  overflow: hidden;
  color: #263445;
  font-size: 11px;
  font-weight: 800;
  line-height: 1.4;
  text-overflow: ellipsis;
  white-space: nowrap;
}

:global(.coordinate-info-item-head > span) {
  flex: 0 0 auto;
  border-radius: 5px;
  background: #f0f3f5;
  padding: 3px 5px;
  color: #617082;
  font-size: 8px;
  font-weight: 750;
}

:global(.coordinate-info-item p) {
  margin: 0;
  overflow-wrap: anywhere;
  color: #657386;
  font-size: 10px;
  line-height: 1.45;
}

:global(.coordinate-info-item-meta) {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 9px;
  color: #929ca9;
  font-size: 8px;
  line-height: 1.4;
}

@media (max-width: 640px) {
  .simple-map-page {
    height: 72vh;
    min-height: 520px;
  }

  :global(.coordinate-info-window) {
    width: min(360px, calc(100vw - 20px));
  }

  :global(.coordinate-info-body) {
    max-height: min(300px, calc(100vh - 330px));
  }
}
</style>
