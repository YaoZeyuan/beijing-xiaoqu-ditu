<template>
  <div class="map-root">
    <div ref="el" class="map-canvas"></div>
    <div v-if="!geoLoading && !itemsForView().some(item => item.value != null)" class="map-empty">当前范围暂无该指标数据</div>

    <!-- 街道视图：返回按钮 + 边界缺失提示 -->
    <button v-if="selected" class="back-btn" type="button" @click="$emit('back')">
      <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2">
        <path d="M15 18l-6-6 6-6" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>
      返回全市
    </button>

    <div v-if="selected && !geoLoading && missing.length" class="geo-warn">
      {{ missing.length }} 个街道无边界数据（{{ missing.slice(0, 3).join('、') }}{{ missing.length > 3 ? ' 等' : '' }}），已在小区的街道明细中保留
    </div>

    <div v-if="geoLoading" class="geo-loading">
      <span class="gl-spin"></span>加载 {{ selected }} 街道边界…
    </div>

    <div class="map-controls" role="group" aria-label="地图缩放与视角">
      <button type="button" aria-label="放大地图" title="放大" :disabled="geoLoading" @click="zoomMap(1.25)">+</button>
      <button type="button" aria-label="缩小地图" title="缩小" :disabled="geoLoading" @click="zoomMap(0.8)">−</button>
      <button type="button" aria-label="重置地图视角" title="重置视角" :disabled="geoLoading" @click="resetView">
        <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.75" aria-hidden="true">
          <circle cx="12" cy="12" r="6"/>
          <path d="M12 2v4m0 12v4M2 12h4m12 0h4" stroke-linecap="round"/>
        </svg>
      </button>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, watch, computed } from 'vue'
import * as echarts from 'echarts'
import bjGeo from '../data/beijing.json'

echarts.registerMap('beijing', bjGeo)

const props = defineProps({
  districts: { type: Array, required: true },        // 区级聚合 [{name, value, count, feeAvg, selfGov, regime}]
  streets: { type: Array, default: () => [] },       // 当前区街道聚合
  metric: { type: String, default: 'count' },
  selected: { type: String, default: '' },           // 选中的区
  selectedStreet: { type: String, default: '' },     // 选中的街道
})
const emit = defineEmits(['select', 'selectStreet', 'back'])

const el = ref(null)
let chart = null
let sizeObserver
let compact = false
let geoRequest = 0

const geoCache = new Map()      // 已加载的区级街道边界
const activeGeo = ref(null)     // 当前显示的区街道边界
const geoLoading = ref(false)

const MAP_SERIES = 'beijing-regions'
const TEAL_RAMP = ['#d8eee8', '#a9d7cb', '#71b6a7', '#378d7e', '#17685d', '#0b4d46']
const NO_DATA = '#e3eae6'
const ACTIVE = '#dc653e'
const ACTIVE_FILL = '#f3aa85'
const METRIC_UNIT = {
  count: (v) => `${v.toLocaleString()} 个`,
  feeAvg: (v) => `${v.toFixed(2)} 元/㎡·月`,
  hh: (v) => (v >= 10000 ? `${(v / 10000).toFixed(1)} 万户` : `${v} 户`),
  price: (v) => `${v.toLocaleString()} 元/㎡`,
  rate: (v) => `${(v * 100).toFixed(1)}%`,
}

// ── 街道名归一化 ──
// 数据侧的街道名来自小区清单，边界侧来自行政区划图，二者的后缀不一定一致：
// 「沙河地区」与「沙河镇」是同一实体（北京的地区办事处与镇合署），
// 「良乡街道」与「良乡镇」同理。这里先精确匹配，再按去掉后缀后的核心词唯一匹配。
const SUFFIX = /(街道|地区|镇|乡)$/

function coreOf(s) {
  return (s || '').trim().replace(SUFFIX, '')
}

const streetItems = computed(() => {
  const geo = activeGeo.value
  if (!geo) return []
  const names = new Set(geo.features.map((f) => f.properties.name))
  // 核心词 -> 边界名（多候选时置 null，避免张冠李戴）
  const byCore = new Map()
  for (const n of names) {
    const c = coreOf(n)
    if (byCore.has(c)) {
      if (byCore.get(c) !== n) byCore.set(c, null)
    } else {
      byCore.set(c, n)
    }
  }
  const used = new Set()
  const out = []
  for (const s of props.streets) {
    if (!s.name || s.name === '-' || s.name === '未标注街道') continue
    let name = names.has(s.name) ? s.name : byCore.get(coreOf(s.name))
    if (!name || used.has(name)) continue
    used.add(name)
    // rawName 是数据侧的写法（如「沙河地区」），name 是边界侧的写法（如「沙河镇」），
    // 二者可能不同，点击回传与高亮都要用数据侧的写法才对得上筛选条件
    out.push({ ...s, rawName: s.name, name })
  }
  return out
})

const missing = computed(() => {
  if (!activeGeo.value) return []
  // 用数据侧的原始写法比对，streetItems 里的 name 已经换成边界侧写法了
  const shown = new Set(streetItems.value.map((s) => s.rawName))
  return props.streets
    .filter((s) => s.name && s.name !== '-' && s.name !== '未标注街道' && !shown.has(s.name))
    .map((s) => s.name)
})

async function loadDistrictGeo(d) {
  const request = ++geoRequest
  if (!d) {
    activeGeo.value = null
    geoLoading.value = false
    render()
    return
  }
  if (geoCache.has(d)) {
    activeGeo.value = geoCache.get(d)
    geoLoading.value = false
    render()
    return
  }
  geoLoading.value = true
  activeGeo.value = null
  try {
    const url = `${import.meta.env.BASE_URL}data/streets/${encodeURIComponent(d)}.json`
    const res = await fetch(url)
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    const geo = await res.json()
    geoCache.set(d, geo)
    echarts.registerMap('streets_' + d, geo)
    if (geoRequest === request) {
      activeGeo.value = geo
      render()
    }
  } catch (e) {
    console.error('街道边界加载失败', d, e)
  } finally {
    if (geoRequest === request) geoLoading.value = false
  }
}

function itemsForView() {
  return props.selected ? streetItems.value : props.districts
}

function mapNameForView() {
  return props.selected ? 'streets_' + props.selected : 'beijing'
}

function buildOption() {
  const formatUnit = METRIC_UNIT[props.metric] || METRIC_UNIT.count
  const items = itemsForView()
  const values = items.map((d) => d.value).filter((v) => v !== null && v !== undefined && v > 0)
  const max = values.length ? Math.max(...values) : 1
  const isStreet = !!props.selected

  const activeName = isStreet
    ? streetItems.value.find((s) => s.rawName === props.selectedStreet)?.name
    : null

  const data = items.map((d) => {
    const hasValue = d.value !== null && d.value !== undefined
    const active = d.name === activeName
    const dark = hasValue && d.value / max >= .71 && !active
    return {
      name: d.name,
      value: hasValue ? Number(d.value) : '-',
      // 单独着色的选区和缺失值保留自己的底色。
      visualMap: hasValue && !active,
      itemStyle: active ? { color: ACTIVE_FILL, areaColor: ACTIVE_FILL, borderColor: ACTIVE, borderWidth: 2 } : undefined,
      label: dark ? { color: '#fff', textBorderColor: '#0b4d46' } : undefined,
      raw: d,
    }
  })

  return {
    backgroundColor: 'transparent',
    animationDuration: 700,
    tooltip: {
      trigger: 'item',
      confine: true,
      backgroundColor: '#fffefa',
      borderColor: '#ccdad4',
      borderWidth: 1,
      padding: [10, 14],
      textStyle: { color: '#153d36', fontSize: 12 },
      extraCssText: 'border-radius:10px;box-shadow:0 7px 20px rgba(21,61,54,.13);',
      formatter: (p) => {
        const r = p.data && p.data.raw
        const name = echarts.format.encodeHTML(r?.rawName || r?.name || p.name)
        if (!r) return `<b>${name}</b><br/><span style="color:#49675f">暂无数据</span>`
        const fee = r.feeAvg ? `${r.feeAvg.toFixed(2)} 元/㎡·月` : '—'
        const rate = r.count ? `${((r.selfGov / r.count) * 100).toFixed(1)}%` : '—'
        const hh = r.hh ? (r.hh >= 10000 ? `${(r.hh / 10000).toFixed(1)} 万户` : `${r.hh} 户`) : '—'
        const price = r.priceAvg ? `${r.priceAvg.toLocaleString()} 元/㎡` : '—'
        return `
          <div style="font-weight:650;font-size:13px;margin-bottom:6px">${name}</div>
          <div style="display:grid;grid-template-columns:auto auto;gap:3px 18px;font-size:12px;color:#49675f">
            <span>小区数</span><span style="text-align:right;color:#153d36">${r.count.toLocaleString()}</span>
            <span>户数合计</span><span style="text-align:right;color:#153d36">${hh}</span>
            <span>平均物业费</span><span style="text-align:right;color:#153d36">${fee}</span>
            <span>平均挂牌价</span><span style="text-align:right;color:#153d36">${price}</span>
            <span>业委会</span><span style="text-align:right;color:#05755a">${r.regime['业委会'] || 0}</span>
            <span>物管会</span><span style="text-align:right;color:#a65320">${r.regime['物管会'] || 0}</span>
            <span>均未成立</span><span style="text-align:right;color:#b54736">${r.regime['未成立'] || 0}</span>
          </div>
          <div style="margin-top:6px;padding-top:6px;border-top:1px solid #dfe7e3;font-size:11px;color:#49675f">
            自治组织覆盖率 ${rate} · ${isStreet ? '点击只看该街道' : '点击查看街道'}
          </div>`
      },
    },
    visualMap: {
      show: items.some(item => item.value != null),
      type: 'continuous',
      min: 0,
      max,
      orient: 'horizontal',
      left: 16,
      bottom: 17,
      itemWidth: 9,
      itemHeight: compact ? 93 : 126,
      textGap: 9,
      calculable: true,
      inRange: { color: TEAL_RAMP },
      outOfRange: { color: NO_DATA },
      handleStyle: { color: '#fff', borderColor: '#0b7564', borderWidth: 1 },
      indicatorStyle: { color: ACTIVE },
      textStyle: { color: '#49675f', fontSize: compact ? 10 : 11 },
      formatter: v => v ? formatUnit(['feeAvg', 'rate'].includes(props.metric) ? v : Math.round(v)) : '0',
    },
    series: [
      {
        id: MAP_SERIES,
        type: 'map',
        map: mapNameForView(),
        roam: true,
        layoutCenter: ['50%', '48%'],
        layoutSize: '87%',
        zoom: 1,
        scaleLimit: { min: 0.75, max: 10 },
        selectedMode: false,
        data,
        labelLayout: { hideOverlap: true },
        itemStyle: {
          color: NO_DATA,
          areaColor: NO_DATA,
          borderColor: '#fff',
          borderWidth: isStreet ? 0.7 : 1.1,
        },
        label: {
          show: true,
          color: '#153d36',
          textBorderColor: '#f6fffb',
          textBorderWidth: 1.5,
          fontSize: isStreet ? 10 : compact ? 10 : 12,
          fontWeight: 600,
          lineHeight: isStreet ? 12 : 16,
          formatter: (p) => {
            const r = p.data && p.data.raw
            if (compact) return coreOf(p.name).replace(/区$/, '')
            if (!r || !r.count) return p.name
            if (isStreet) return p.name
            if (props.metric === 'rate') return `${p.name}\n${((r.selfGov / r.count) * 100).toFixed(0)}%`
            if (props.metric === 'feeAvg') return `${p.name}\n${r.feeAvg ? r.feeAvg.toFixed(1) : '—'}`
            if (props.metric === 'hh') return `${p.name}\n${r.hh ? (r.hh >= 10000 ? `${(r.hh / 10000).toFixed(1)}万` : r.hh) : '—'}`
            if (props.metric === 'price') return `${p.name}\n${r.priceAvg ? (r.priceAvg >= 10000 ? `${(r.priceAvg / 10000).toFixed(1)}万` : r.priceAvg) : '—'}`
            return `${p.name}\n${r.count}`
          },
        },
        emphasis: {
          label: { show: true, color: '#542818', textBorderColor: '#fff1e7', fontSize: isStreet ? 11 : 12, fontWeight: 700 },
          itemStyle: {
            areaColor: '#f7c4a9',
            borderColor: ACTIVE,
            borderWidth: 1.8,
          },
        },
      },
    ],
  }
}

function render() {
  if (!chart) return
  // 街道边界还没到位时先不画，避免 echarts 找不到 map 报警
  if (props.selected && !activeGeo.value) return
  chart.setOption(buildOption(), true)
}

function zoomMap(factor) {
  if (!chart) return
  chart.dispatchAction({
    type: 'geoRoam',
    componentType: 'series',
    seriesId: MAP_SERIES,
    zoom: factor,
    originX: chart.getWidth() / 2,
    originY: chart.getHeight() * .48,
  })
}

function resetView() {
  chart?.setOption({ series: [{ id: MAP_SERIES, center: null, zoom: 1 }] })
}

onMounted(() => {
  chart = echarts.init(el.value, null, { renderer: 'canvas' })
  compact = chart.getWidth() < 500
  render()
  chart.on('click', (p) => {
    if (p.componentType !== 'series' && p.componentType !== 'geo') return
    if (props.selected) {
      const hit = streetItems.value.find((x) => x.name === p.name)
      emit('selectStreet', hit ? hit.rawName : p.name)
    } else {
      emit('select', p.name)
    }
  })
  sizeObserver = new ResizeObserver(onResize)
  sizeObserver.observe(el.value)
  if (props.selected) loadDistrictGeo(props.selected)
})

function onResize() {
  if (!chart) return
  chart.resize()
  const nextCompact = chart.getWidth() < 500
  if (nextCompact === compact) return
  compact = nextCompact
  render()
}

onBeforeUnmount(() => {
  sizeObserver?.disconnect()
  chart && chart.dispose()
  chart = null
})

watch(() => props.selected, loadDistrictGeo)
watch(() => [props.districts, props.streets, props.metric, props.selectedStreet], render, { deep: true })
</script>

<style scoped>
.map-root {
  position: relative;
  width: 100%;
  height: 100%;
  min-height: 0;
}
.map-canvas {
  position: absolute;
  inset: 0;
}
.map-empty { position: absolute; left: 16px; bottom: 16px; color: var(--text-dim); font-size: 12px; pointer-events: none; }

.back-btn {
  position: absolute;
  top: 12px;
  left: 12px;
  z-index: 3;
  display: inline-flex;
  align-items: center;
  gap: 3px;
  background: var(--panel);
  border: 1px solid var(--border);
  color: var(--text);
  font-family: inherit;
  font-size: 11.5px;
  padding: 7px 11px 7px 8px;
  border-radius: 8px;
  cursor: pointer;
  transition: color .15s, border-color .15s, background .15s;
}

.map-controls {
  position: absolute;
  right: 14px;
  bottom: 14px;
  z-index: 3;
  display: grid;
  gap: 6px;
}

.map-controls button {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: var(--panel);
  color: var(--text);
  font: 21px/1 system-ui, sans-serif;
  box-shadow: 0 3px 8px #214e4012;
  cursor: pointer;
}

.map-controls button:disabled { opacity: .5; cursor: default; }
.back-btn:hover, .map-controls button:hover:not(:disabled) {
  color: #a54e2f;
  border-color: #dc986f;
  background: #fff5ee;
}
.back-btn:focus-visible, .map-controls button:focus-visible { outline: 2px solid var(--accent-2); outline-offset: 2px; }

.geo-warn {
  position: absolute;
  left: 12px;
  top: 50px;
  z-index: 3;
  max-width: 58%;
  background: #fff4e8;
  border: 1px solid #ebc7ac;
  color: #86502c;
  font-size: 10.5px;
  line-height: 1.5;
  padding: 5px 9px;
  border-radius: 7px;
  backdrop-filter: blur(6px);
}

.geo-loading {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  color: var(--text-dim);
  font-size: 12px;
  background: #f4f7f5dc;
  z-index: 2;
}
.gl-spin {
  width: 14px;
  height: 14px;
  border: 2px solid var(--border);
  border-top-color: var(--accent);
  border-radius: 50%;
  animation: glspin 0.8s linear infinite;
}
@keyframes glspin { to { transform: rotate(360deg); } }
</style>
