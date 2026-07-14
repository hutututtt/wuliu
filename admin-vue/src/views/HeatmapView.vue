<template>
  <div class="heatmap-container">
    <!-- 顶部统计卡片 -->
    <div class="statistics-row">
      <el-card class="stat-card">
        <template #header>
          <div class="card-header">
            <span>待匹配货源</span>
          </div>
        </template>
        <div class="stat-value">{{ statistics.pending_cargo_count }}</div>
        <div class="stat-label">个</div>
      </el-card>
      <el-card class="stat-card">
        <template #header>
          <div class="card-header">
            <span>可用车辆</span>
          </div>
        </template>
        <div class="stat-value">{{ statistics.available_vehicle_count }}</div>
        <div class="stat-label">辆</div>
      </el-card>
      <el-card class="stat-card">
        <template #header>
          <div class="card-header">
            <span>活跃匹配</span>
          </div>
        </template>
        <div class="stat-value">{{ statistics.active_match_count }}</div>
        <div class="stat-label">个</div>
      </el-card>
      <el-card class="stat-card">
        <template #header>
          <div class="card-header">
            <span>已确认匹配</span>
          </div>
        </template>
        <div class="stat-value">{{ statistics.confirmed_match_count }}</div>
        <div class="stat-label">个</div>
      </el-card>
    </div>

    <!-- 主体布局：地图 + 列表 + 详情 -->
    <div class="main-layout">
      <!-- 左侧：货源列表 + 过滤 -->
      <div class="left-panel">
        <el-card>
          <template #header>
            <div class="card-header">
              <span>待匹配货源列表</span>
              <el-button type="primary" size="small" @click="refreshData" :loading="loading">
                刷新
              </el-button>
            </div>
          </template>

          <el-select v-model="filterCity" placeholder="按城市筛选" clearable class="filter-select">
            <el-option v-for="city in cities" :key="city" :label="city" :value="city" />
          </el-select>

          <el-empty v-if="filteredCargos.length === 0" description="暂无货源" />
          <div v-else class="cargo-list">
            <div
              v-for="cargo in filteredCargos"
              :key="cargo.id"
              class="cargo-item"
              :class="{ active: selectedCargo?.id === cargo.id }"
              @click="selectCargo(cargo.id)"
            >
              <div class="cargo-header">
                <strong>{{ cargo.goods_name }}</strong>
                <el-tag :type="cargo.status === 'pending_match' ? 'warning' : 'info'">
                  {{ cargo.status }}
                </el-tag>
              </div>
              <div class="cargo-route">
                {{ cargo.from_city }} → {{ cargo.to_city }}
              </div>
              <div class="cargo-detail">
                <span v-if="cargo.weight_ton">{{ cargo.weight_ton }}吨</span>
                <span v-if="cargo.truck_type">{{ cargo.truck_type }}</span>
              </div>
            </div>
          </div>
        </el-card>
      </div>

      <!-- 中心：地图 -->
      <div class="center-panel">
        <div ref="mapRef" class="map-container"></div>
      </div>

      <!-- 右侧：货源详情 + 匹配司机 -->
      <div class="right-panel">
        <el-card v-if="selectedCargo">
          <template #header>
            <div class="card-header">
              <span>货源详情</span>
            </div>
          </template>

          <div class="cargo-details">
            <div class="detail-row">
              <span class="label">货物名称：</span>
              <span>{{ selectedCargo.goods_name }}</span>
            </div>
            <div class="detail-row">
              <span class="label">装货地：</span>
              <span>{{ selectedCargo.from_city }} {{ selectedCargo.from_address }}</span>
            </div>
            <div class="detail-row">
              <span class="label">卸货地：</span>
              <span>{{ selectedCargo.to_city }} {{ selectedCargo.to_address }}</span>
            </div>
            <div class="detail-row">
              <span class="label">重量：</span>
              <span>{{ selectedCargo.weight_ton }}吨</span>
            </div>
            <div class="detail-row">
              <span class="label">车型：</span>
              <span>{{ selectedCargo.truck_type }}</span>
            </div>
          </div>

          <el-divider />

          <div class="matches-section">
            <div class="section-header">
              <span>推荐司机 ({{ matchList.length }})</span>
              <el-button type="danger" size="small" @click="handleRejectAll" :loading="loading">
                拒绝所有
              </el-button>
            </div>

            <el-empty v-if="matchList.length === 0" description="暂无推荐" />
            <div v-else class="matches-list">
              <div v-for="match in matchList" :key="match.match_id" class="match-card">
                <div class="match-header">
                  <strong>{{ match.driver_name }} ({{ match.plate_number }})</strong>
                  <el-tag :type="getMatchStatusType(match.status)">
                    {{ match.status }}
                  </el-tag>
                </div>
                <div class="match-info">
                  <span>评分: {{ match.score }}</span>
                  <span>{{ match.truck_type }}</span>
                  <span>{{ match.phone }}</span>
                </div>
                <div class="match-reason">
                  {{ match.reason }}
                </div>
                <el-button
                  v-if="match.status === 'recommended'"
                  type="success"
                  size="small"
                  @click="handleConfirmMatch(match.match_id, match.vehicle_id)"
                  :loading="loading"
                >
                  确认此派单
                </el-button>
              </div>
            </div>
          </div>
        </el-card>
        <el-empty v-else description="选择货源查看详情" />
      </div>
    </div>
  </div>
</template>

<script lang="ts">
import HeatmapViewScript from './HeatmapView'
export default HeatmapViewScript
</script>

<style scoped lang="scss">
.heatmap-container {
  padding: 20px;
  background: #f5f7fa;
  min-height: 100vh;
}

.statistics-row {
  display: flex;
  gap: 20px;
  margin-bottom: 20px;

  .stat-card {
    flex: 1;
    min-width: 150px;

    .stat-value {
      font-size: 32px;
      font-weight: bold;
      color: #409eff;
      margin: 10px 0;
    }

    .stat-label {
      font-size: 12px;
      color: #909399;
    }
  }
}

.main-layout {
  display: flex;
  gap: 20px;
  height: calc(100vh - 250px);

  .left-panel,
  .right-panel {
    width: 25%;
    overflow-y: auto;

    :deep(.el-card) {
      height: 100%;
    }
  }

  .center-panel {
    flex: 1;

    .map-container {
      height: 100%;
      border-radius: 4px;
      overflow: hidden;
    }
  }
}

.filter-select {
  width: 100%;
  margin-bottom: 15px;
}

.cargo-list {
  max-height: calc(100vh - 350px);
  overflow-y: auto;
}

.cargo-item {
  padding: 12px;
  margin-bottom: 10px;
  border: 1px solid #dcdfe6;
  border-radius: 4px;
  cursor: pointer;
  transition: all 0.3s;

  &:hover {
    background: #f5f7fa;
  }

  &.active {
    background: #e6f7ff;
    border-color: #409eff;
  }

  .cargo-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 8px;

    strong {
      flex: 1;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
  }

  .cargo-route {
    font-size: 12px;
    color: #606266;
    margin-bottom: 4px;
  }

  .cargo-detail {
    font-size: 12px;
    color: #909399;
    display: flex;
    gap: 8px;
  }
}

.cargo-details {
  .detail-row {
    display: flex;
    margin-bottom: 10px;
    font-size: 14px;

    .label {
      width: 80px;
      color: #606266;
      font-weight: 500;
    }
  }
}

.matches-section {
  .section-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 12px;
    font-weight: 500;
  }

  .matches-list {
    max-height: calc(100vh - 500px);
    overflow-y: auto;
  }
}

.match-card {
  padding: 12px;
  margin-bottom: 12px;
  border: 1px solid #dcdfe6;
  border-radius: 4px;
  background: #fafafa;

  .match-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 8px;

    strong {
      flex: 1;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
  }

  .match-info {
    display: flex;
    gap: 12px;
    font-size: 12px;
    color: #606266;
    margin-bottom: 8px;

    span {
      flex-shrink: 0;
    }
  }

  .match-reason {
    font-size: 12px;
    color: #909399;
    margin-bottom: 10px;
    line-height: 1.5;
  }
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
</style>
