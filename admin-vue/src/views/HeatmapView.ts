import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import L from 'leaflet'
import { fetchHeatmapData, fetchCargoMatches, confirmMatch, rejectAllMatches } from '@/api/heatmap'

export default {
  name: 'HeatmapView',
  setup() {
    const mapRef = ref<HTMLDivElement | null>(null)
    const map = ref<any>(null)
    const cargoList = ref<any[]>([])
    const selectedCargo = ref<any>(null)
    const matchList = ref<any[]>([])
    const statistics = ref({
      pending_cargo_count: 0,
      available_vehicle_count: 0,
      active_match_count: 0,
      confirmed_match_count: 0,
    })
    const loading = ref(false)
    const filterCity = ref<string | null>(null)
    const cities = ref<string[]>([])

    const cargoMarkers = ref<Map<number, any>>(new Map())
    const vehicleMarkers = ref<Map<number, any>>(new Map())

    const filteredCargos = computed(() => {
      if (!filterCity.value) return cargoList.value
      return cargoList.value.filter((c: any) => c.from_city === filterCity.value)
    })

    const loadHeatmapData = async () => {
      try {
        loading.value = true
        const data: any = await fetchHeatmapData(filterCity.value || undefined)
        cargoList.value = data.cargos || []
        statistics.value = {
          ...statistics.value,
          ...data.statistics,
        }
        updateMapMarkers(data.features || [])
        extractCities()
      } catch (error) {
        ElMessage.error('加载热力图数据失败')
        console.error(error)
      } finally {
        loading.value = false
      }
    }

    const updateMapMarkers = (features: any[]) => {
      if (!map.value) return

      cargoMarkers.value.forEach((marker: any) => map.value.removeLayer(marker))
      vehicleMarkers.value.forEach((marker: any) => map.value.removeLayer(marker))
      cargoMarkers.value.clear()
      vehicleMarkers.value.clear()

      features.forEach((feature: any) => {
        const { type, properties, geometry } = feature
        if (!geometry || geometry.type !== 'Point') return

        const [lng, lat] = geometry.coordinates
        const marker: any = L.marker([lat, lng])

        if (type === 'cargo') {
          marker.setIcon(
            L.icon({
              iconUrl: 'https://raw.githubusercontent.com/pointhi/leaflet-color-markers/master/img/marker-icon-2x-red.png',
              iconSize: [25, 41],
              iconAnchor: [12, 41],
            })
          )
          marker.bindPopup(`
            <strong>${properties.goods_name}</strong><br/>
            ${properties.from_city} → ${properties.to_city}<br/>
            ${properties.weight_ton}吨 ${properties.truck_type}
          `)
          marker.on('click', () => selectCargo(properties.cargo_id))
          cargoMarkers.value.set(properties.cargo_id, marker)
        } else if (type === 'vehicle') {
          marker.setIcon(
            L.icon({
              iconUrl: 'https://raw.githubusercontent.com/pointhi/leaflet-color-markers/master/img/marker-icon-2x-green.png',
              iconSize: [25, 41],
              iconAnchor: [12, 41],
            })
          )
          marker.bindPopup(`
            <strong>${properties.driver_name}</strong><br/>
            ${properties.plate_number} ${properties.truck_type}<br/>
            ${properties.current_city}
          `)
          vehicleMarkers.value.set(properties.vehicle_id, marker)
        }

        marker.addTo(map.value)
      })
    }

    const extractCities = () => {
      const citySet = new Set<string>()
      cargoList.value.forEach((cargo: any) => {
        if (cargo.from_city) citySet.add(cargo.from_city)
      })
      cities.value = Array.from(citySet).sort()
    }

    const selectCargo = async (cargoId: number) => {
      try {
        const cargo = cargoList.value.find((c: any) => c.id === cargoId)
        if (!cargo) return

        selectedCargo.value = cargo
        const data: any = await fetchCargoMatches(cargoId)
        matchList.value = data.matches || []

        if (cargoMarkers.value.has(cargoId)) {
          cargoMarkers.value.get(cargoId)?.openPopup()
        }
      } catch (error) {
        ElMessage.error('加载匹配信息失败')
        console.error(error)
      }
    }

    const getMatchStatusType = (status: string) => {
      const typeMap: Record<string, string> = {
        recommended: 'warning',
        notified: 'info',
        confirmed: 'success',
        closed_by_admin: 'danger',
        rejected: 'danger',
        completed: 'success',
      }
      return typeMap[status] || 'info'
    }

    const handleConfirmMatch = async (matchId: number, vehicleId: number) => {
      if (!selectedCargo.value) return

      try {
        loading.value = true
        await confirmMatch(selectedCargo.value.id, vehicleId)
        ElMessage.success('确认派单成功')
        await loadHeatmapData()
        selectedCargo.value = null
        matchList.value = []
      } catch (error) {
        ElMessage.error('确认派单失败')
        console.error(error)
      } finally {
        loading.value = false
      }
    }

    const handleRejectAll = async () => {
      if (!selectedCargo.value) return

      try {
        loading.value = true
        await rejectAllMatches(selectedCargo.value.id)
        ElMessage.success('已拒绝所有匹配')
        await loadHeatmapData()
        selectedCargo.value = null
        matchList.value = []
      } catch (error) {
        ElMessage.error('拒绝操作失败')
        console.error(error)
      } finally {
        loading.value = false
      }
    }

    const initMap = () => {
      if (!mapRef.value) return

      map.value = (L as any).map(mapRef.value).setView([39.9042, 116.4074], 4)
      ;(L as any).tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '© OpenStreetMap contributors',
        maxZoom: 19,
      }).addTo(map.value)

      loadHeatmapData()
    }

    const refreshData = () => {
      loadHeatmapData()
    }

    onMounted(() => {
      initMap()
      setInterval(refreshData, 30000)
    })

    return {
      mapRef,
      filteredCargos,
      selectedCargo,
      matchList,
      statistics,
      loading,
      filterCity,
      cities,
      selectCargo,
      getMatchStatusType,
      handleConfirmMatch,
      handleRejectAll,
      refreshData,
    }
  },
}
