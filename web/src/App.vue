<template>
  <div class="app" :class="{ 'is-fold': view === 'fold' }">
    <SiteHeader :view="view" :meta="meta" :copied="copied" @navigate="setView" @copy="copyLink" />

    <div v-if="loading && view !== 'data'" class="loading" role="status">
      <div class="spinner"></div>
      <p>正在载入 {{ loadingMsg }}</p>
    </div>

    <div v-if="!loading || view === 'data'" class="workspace">
      <div v-if="view === 'map'" ref="metricList" class="metric-list" role="group" aria-label="选择地图着色指标">
        <button v-for="item in kpis" :key="item.key" class="metric-btn" :class="{ active: metric === item.key }"
          :aria-pressed="metric === item.key" :title="'按' + item.label + '查看地图和街道排行'" @click="metric = item.key">
          <span class="metric-name">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true">
              <path :d="item.icon" />
            </svg>{{ item.label }}
          </span>
          <span class="metric-value">{{ item.value }}<small>{{ item.unit }}</small></span>
          <span class="metric-foot">{{ item.foot }}</span>
          <svg v-if="metric === item.key" class="contours" viewBox="0 0 140 117" fill="none" aria-hidden="true">
            <path v-for="n in 14" :key="n" :transform="'translate(' + (n * 6) + ',' + (n * 3.6) + ')'"
              d="M 3 125 C 6 95 38 105 41 69 S 70 47 84 24 S 112 -12 142 -6" />
          </svg>
        </button>
      </div>

      <main v-if="view === 'map'" class="main">
        <section class="panel center" aria-labelledby="map-heading">
          <div class="map-head">
            <h2 id="map-heading">
              <svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true">
                <path d="m3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3zM9 3v15m6-12v15" />
              </svg>{{ selectedDistrict || '北京市' }}<span>·</span>{{ metricLabel }}分布
            </h2>
            <div class="map-actions">
              <label class="search">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" aria-hidden="true">
                  <circle cx="10.5" cy="10.5" r="6.8"/><path d="m16 16 5 5" stroke-linecap="round"/>
                </svg>
                <input type="search" enterkeyhint="search" v-model.trim="filters.keyword" placeholder="搜索小区、街道或物业公司"
                  aria-label="搜索小区、街道或物业公司" @keydown.enter.prevent="showResults" />
              </label>
              <button class="open-filters" :class="{ applied: filterCount }" @click="filterDialog.showModal()">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                  <path d="M3 7h9m5 0h4M3 17h4m5 0h9" stroke-linecap="round"/>
                  <circle cx="14.5" cy="7" r="2.5"/><circle cx="9.5" cy="17" r="2.5"/>
                </svg>筛选<span v-if="filterCount">{{ filterCount }}</span>
              </button>
            </div>
            <dialog ref="filterDialog" class="site-dialog" aria-labelledby="filters-title" @click.self="filterDialog.close()">
              <form method="dialog" class="dialog-inner">
                <div class="dialog-title">
                  <h2 id="filters-title">筛选小区</h2>
                  <button class="close" type="button" aria-label="关闭筛选" @click="filterDialog.close()">×</button>
                </div>
                <fieldset>
                  <legend>城区 <small>可多选</small></legend>
                  <div class="options districts">
                    <button v-for="d in districtNames" :key="d" type="button" class="f-chip"
                      :aria-pressed="filters.districts.includes(d)" @click="toggleDistrict(d)">{{ shortName(d) }}</button>
                  </div>
                </fieldset>
                <fieldset>
                  <legend>治理状态 <small>可多选</small></legend>
                  <div class="options">
                    <button v-for="r in REGIMES" :key="r.key" type="button" class="f-chip"
                      :aria-pressed="filters.regimes.includes(r.key)" @click="toggleRegime(r.key)">
                      <i class="dot" :style="{ background: r.color }"></i>{{ r.key }}
                    </button>
                  </div>
                </fieldset>
                <fieldset>
                  <legend>物业费区间 <small>元/㎡·月</small></legend>
                  <div class="fee-range">
                    <input v-model.number="filters.feeMin" type="number" step="any" min="0" aria-label="最低物业费" placeholder="最低" />
                    至
                    <input v-model.number="filters.feeMax" type="number" step="any" min="0" aria-label="最高物业费" placeholder="最高" />
                  </div>
                </fieldset>
                <div class="filter-footer">
                  <button type="button" class="reset" @click="resetFilters">清空筛选</button>
                  <button class="apply">显示 {{ filtered.length.toLocaleString() }} 个小区</button>
                </div>
              </form>
            </dialog>
          </div>
          <div class="map-wrap">
            <span v-if="!selectedDistrict" class="map-guide">点击城区查看街道</span>
            <BeijingMap
              :districts="mapData"
              :streets="streetData"
              :metric="metric"
              :selected="selectedDistrict"
              :selected-street="selectedStreet"
              @select="onMapSelect"
              @select-street="onSelectStreet"
              @back="clearSelection"
            />
            <div v-if="metric === 'feeAvg' && feeCoverage < 5" class="map-hint">
              物业费数据仍在补抓中，当前覆盖率 {{ feeCoverage.toFixed(1) }}%
            </div>
          </div>
        </section>

        <aside class="panel right">
          <DistrictDetail v-if="selectedDistrict"
            :district="selectedDistrict"
            :projects="districtProjects"
            :streets="streetData"
            :metric="metric"
            :selected-street="selectedStreet"
            @select-street="onSelectStreet"
            @close="clearSelection"
          />
          <template v-else>
            <div class="rank-heading">
              <h2>街道排行</h2>
              <span>{{ metricLabel }}{{ metricUnit ? '（' + metricUnit + '）' : '' }}</span>
            </div>
            <div class="rank-list">
              <button v-for="(s, i) in topStreets" :key="s.district + s.street" class="rank-item"
                :title="'查看' + s.district + s.street" @click="jumpToStreet(s)">
                <span class="rank-no">{{ String(i + 1).padStart(2, '0') }}</span>
                <span class="rank-mid">
                  <strong>{{ s.street }}</strong>
                  <span>{{ shortName(s.district) }}</span>
                </span>
                <span class="rank-bar"><i :style="{ width: s.value / (topStreets[0].value || 1) * 100 + '%' }"></i></span>
                <span class="rank-val">{{ fmtVal(s.value) }}</span>
              </button>
              <div v-if="!topStreets.length" class="empty">暂无符合条件的街道</div>
            </div>
            <section class="composition">
              <h2>治理状态构成</h2>
              <div class="stack" aria-hidden="true">
                <i v-for="r in regimeSummary" :key="r.key" :style="{ width: r.pct + '%', background: r.color }"></i>
              </div>
              <div class="regimes">
                <div v-for="r in regimeSummary" :key="r.key" class="regime">
                  <i class="dot" :style="{ background: r.color }"></i>
                  <span>{{ r.key }}</span>
                  <strong>{{ r.count.toLocaleString() }}</strong>
                  <span>{{ r.pct.toFixed(1) }}%</span>
                </div>
              </div>
            </section>
          </template>
        </aside>
      </main>

      <div v-if="view === 'map' && (hasFilter || selectedStreet)" class="result-summary">
        <span>{{ selectedStreet || '筛选结果' }} · {{ tableProjects.length.toLocaleString() }} 个小区</span>
        <button class="reset" @click="resetFilters(); clearSelection()">清除条件</button>
      </div>

      <!-- ── 名录 ── -->
      <ProjectTable ref="projectTable"
        v-if="view === 'map'"
        :projects="tableProjects"
        :page="pager.page"
        :size="pager.size"
        @update:page="pager.page = $event"
        @update:size="pager.size = $event"
      />

      <!-- ── 街道列表视图 ── -->
      <StreetListView
        v-else-if="view === 'list'"
        :projects="filtered"
        :districts="districtNames"
        :filters="filters"
        :list-state="listState"
        :page="pager.page"
        :size="pager.size"
        @update:page="pager.page = $event"
        @update:size="pager.size = $event"
        @open-map="onOpenMap"
      />

      <!-- ── 数据下载 ── -->
      <DataPage v-else-if="view === 'data'" />

      <!-- ── 北京折叠（任务1 验证页） ── -->
      <FoldView v-else-if="view === 'fold'" :projects="projects" />
    </div>

    <!-- ── 小区详情弹窗（三处表格共用） ── -->
    <ProjectModal />

    <!-- ── Vercel Web Analytics（仅生产构建注入，本地 dev 不发请求） ── -->
    <Analytics v-if="isProd" :before-send="beforeSend" />

    <footer v-if="!loading" class="foot">
      <span>数据来自北京市住建委公开页面，仅供社区治理研究参考 · 更新于 {{ meta.generated }}</span>
      <span v-if="meta.coverage">
        名称匹配 {{ meta.coverage.listMatched }} 条 · 详情匹配 {{ meta.coverage.detailMatched }} 条
      </span>
    </footer>
  </div>
</template>

<script setup>
import { ref, reactive, computed, watch, onMounted, provide } from 'vue'
import { Analytics } from '@vercel/analytics/vue'
import { useRoute, useRouter } from 'vue-router'
import './site.css'
import SiteHeader from './components/SiteHeader.vue'
import BeijingMap from './components/BeijingMap.vue'
import DistrictDetail from './components/DistrictDetail.vue'
import ProjectTable from './components/ProjectTable.vue'
import StreetListView from './components/StreetListView.vue'
import ProjectModal from './components/ProjectModal.vue'
import DataPage from './components/DataPage.vue'
import FoldView from './components/FoldView.vue'
import { readUrl, buildQuery, DEFAULT_PAGE_SIZE } from './utils/urlState'
import { foldState, parseFoldQuery, buildFoldQuery } from './utils/foldQuery.js'

const isProd = import.meta.env.PROD

// 筛选、下钻都会 replace 一次地址，但页面还是同一个页面。
// Analytics 组件会跟着 route 变化上报 pageview，这里把「路径没变」的重复上报丢掉，
// 只保留真正从 / 切到 /list（或反过来）的那一次，否则调一次筛选就多一条浏览记录。
let lastTrackedPath = ''
function beforeSend(event) {
  if (event.type !== 'pageview') return event
  const key = event.route || String(event.url || '').split('?')[0]
  if (key === lastTrackedPath) return null
  lastTrackedPath = key
  return event
}

const REGIMES = [
  { key: '业委会', color: '#137669' },
  { key: '物管会', color: '#6eb8a5' },
  { key: '未成立', color: '#e89d5b' },
  { key: '未知', color: '#c5d1ce' },
]

const filterDialog = ref(null)
const projectTable = ref(null)
function showResults() {
  projectTable.value?.$el.scrollIntoView({ block: 'start' })
}

const loading = ref(true)
const loadingMsg = ref('小区数据')
const meta = ref({})
// 政府详情页链接模板藏在 meta 里，供各处 GovLink 拼地址
provide('meta', meta)
const projects = ref([])

// ── 初始状态来自 URL，支持分享具体区域 ──
// 视图由路径决定（/ 地图，/list 列表），其余筛选条件仍在 query 里
const route = useRoute()
const router = useRouter()

// 只取 query 部分交给 readUrl，避免它再去读一次 location
function queryOf(r) {
  const i = r.fullPath.indexOf('?')
  return i >= 0 ? r.fullPath.slice(i) : ''
}

// 视图 = 路径。守卫已经把尾斜杠去掉，这里再兜一层，防止将来加子路径时判断失效
function viewOfPath(path) {
  if (path === '/data' || path.startsWith('/data/')) return 'data'
  if (path === '/fold' || path.startsWith('/fold/')) return 'fold'
  return path === '/list' || path.startsWith('/list/') ? 'list' : 'map'
}

const boot = readUrl({}, queryOf(route))
const bootView = viewOfPath(route.path)

const metric = ref(boot.metric)
const view = ref(bootView)
const selectedDistrict = ref(bootView === 'map' && boot.districts.length === 1 ? boot.districts[0] : '')
const selectedStreet = ref(boot.street)
const metricList = ref(null)
watch([metricList, metric], ([row]) => {
  if (!row || row.scrollWidth <= row.clientWidth) return
  const item = row.querySelector('.active')
  if (item) row.scrollLeft = item.offsetLeft - (row.clientWidth - item.offsetWidth) / 2
}, { flush: 'post' })

const filters = reactive({
  districts: bootView === 'map' ? boot.mapDistricts : [...boot.districts],
  regimes: [...boot.regimes],
  feeMin: boot.feeMin,
  feeMax: boot.feeMax,
  keyword: boot.keyword,
})

// 列表视图专属状态，同样参与 URL 同步
const listState = reactive({
  band: boot.band,
  level: boot.level,
  sortKey: boot.sortKey,
  sortDir: boot.sortDir,
  // 展开街道后那张小区表自己的排序
  psortKey: boot.psortKey,
  psortDir: boot.psortDir,
  street: bootView === 'list' ? boot.street : '',
})

// 分页：地图页的名录和列表页的小区明细共用一套 page/size，写进 URL 便于保存分享
const pager = reactive({ page: boot.page, size: boot.size })
// 街道汇总一次列完 298 行，不分页；只有这两个视图需要把 page/size 写进链接
const paginated = computed(() =>
  view.value === 'data' ? false
    : (view.value === 'map' || listState.level === 'project'))

const districtNames = computed(() => meta.value.districts || [])
const filterCount = computed(() =>
  filters.districts.length + filters.regimes.length +
  Number(filters.feeMin !== null && filters.feeMin !== '') +
  Number(filters.feeMax !== null && filters.feeMax !== ''))
const hasFilter = computed(() => filterCount.value > 0 || Boolean(filters.keyword))
const currentMetric = computed(() => kpis.value.find(item => item.key === metric.value))
const metricLabel = computed(() => currentMetric.value.label)
const metricUnit = computed(() => metric.value === 'hh' ? '户' : currentMetric.value.unit)

const feeCoverage = computed(() => {
  const t = meta.value.total || 0
  return t ? ((meta.value.withFee || 0) / t) * 100 : 0
})

function shortName(d) {
  return (d || '').replace(/区$/, '').replace('北京经济技术开发', '经开')
}

function toggleDistrict(d) {
  clearSelection()
  const i = filters.districts.indexOf(d)
  i >= 0 ? filters.districts.splice(i, 1) : filters.districts.push(d)
}

function toggleRegime(k) {
  const i = filters.regimes.indexOf(k)
  i >= 0 ? filters.regimes.splice(i, 1) : filters.regimes.push(k)
}

function resetFilters() {
  filters.districts = []
  filters.regimes = []
  filters.feeMin = null
  filters.feeMax = null
  filters.keyword = ''
}

// ── 筛选 ──
const filtered = computed(() => {
  const kw = filters.keyword.toLowerCase()
  const dSet = filters.districts
  const rSet = filters.regimes
  const fmin = filters.feeMin
  const fmax = filters.feeMax
  return projects.value.filter((p) => {
    if (dSet.length && !dSet.includes(p.district)) return false
    if (rSet.length && !rSet.includes(p.regime)) return false
    if (fmin !== null && fmin !== '' && (p.fee === null || p.fee < fmin)) return false
    if (fmax !== null && fmax !== '' && (p.fee === null || p.fee > fmax)) return false
    if (kw) {
      const hay = (p.name + p.street + p.company + p.district).toLowerCase()
      if (!hay.includes(kw)) return false
    }
    return true
  })
})

// ── 聚合（区级 / 街道级共用一套口径） ──
function aggregateBy(list, keyField) {
  const m = new Map()
  for (const p of list) {
    const k = p[keyField] || (keyField === 'street' ? '未标注街道' : '')
    if (!k) continue
    let s = m.get(k)
    if (!s) {
      s = {
        name: k, count: 0, fees: [], selfGov: 0,
        hh: 0, hhCount: 0, hhSeen: new Set(), prices: [],
        regime: { 业委会: 0, 物管会: 0, 未成立: 0, 未知: 0 },
        streets: new Set(),
      }
      m.set(k, s)
    }
    s.count++
    if (p.feeOk && p.fee !== undefined) s.fees.push(p.fee)
    if (p.regime === '业委会' || p.regime === '物管会') s.selfGov++
    // 户数：同一小区被多条备案共用的「分区未拆」值只算一次（hhKey = 链家id）
    if (p.hh && !(p.hhKey && s.hhSeen.has(p.hhKey))) {
      if (p.hhKey) s.hhSeen.add(p.hhKey)
      s.hh += p.hh
      s.hhCount++
    }
    if (p.price) s.prices.push(p.price)
    s.regime[p.regime] = (s.regime[p.regime] || 0) + 1
    if (keyField === 'district') s.streets.add(p.street)
  }
  const out = []
  for (const s of m.values()) {
    const feeAvg = s.fees.length
      ? s.fees.reduce((a, b) => a + b, 0) / s.fees.length
      : null
    const fee2 = feeAvg === null ? null : Math.round(feeAvg * 100) / 100
    const priceAvg = s.prices.length
      ? Math.round(s.prices.reduce((a, b) => a + b, 0) / s.prices.length)
      : null
    out.push({
      name: s.name,
      count: s.count,
      feeAvg: fee2,
      feeCount: s.fees.length,
      hh: s.hh,
      hhCount: s.hhCount,
      priceAvg,
      priceCount: s.prices.length,
      regime: s.regime,
      selfGov: s.selfGov,
      streetCount: s.streets.size,
      value: metric.value === 'count' ? s.count
        : metric.value === 'rate' ? (s.count ? s.selfGov / s.count : 0)
        : metric.value === 'hh' ? (s.hh || null)
        : metric.value === 'price' ? priceAvg
        : fee2,
    })
  }
  return out
}

const mapData = computed(() => {
  const agg = aggregateBy(filtered.value, 'district')
  // 补齐没有数据的区，避免地图空洞
  const have = new Set(agg.map((a) => a.name))
  for (const d of districtNames.value) {
    if (!have.has(d)) {
      agg.push({
        name: d, count: 0, feeAvg: null, feeCount: 0,
        hh: 0, hhCount: 0, priceAvg: null, priceCount: 0,
        regime: { 业委会: 0, 物管会: 0, 未成立: 0, 未知: 0 },
        selfGov: 0, streetCount: 0, value: null,
      })
    }
  }
  return agg
})

// 下钻到某个区时，该区的街道聚合
const streetData = computed(() => {
  if (!selectedDistrict.value) return []
  return aggregateBy(
    filtered.value.filter((p) => p.district === selectedDistrict.value),
    'street',
  )
})

const districtProjects = computed(() =>
  filtered.value.filter((p) => p.district === selectedDistrict.value))

// 下钻后，名录随当前城区或街道收窄。
const tableProjects = computed(() => {
  if (!selectedDistrict.value) return filtered.value
  if (!selectedStreet.value) return districtProjects.value
  return districtProjects.value.filter(p => (p.street || '未标注街道') === selectedStreet.value)
})

// ── KPI ──
const kpis = computed(() => {
  const list = filtered.value
  const total = list.length
  const fees = list.filter((p) => p.feeOk).map((p) => p.fee)
  const avgFee = fees.length ? fees.reduce((a, b) => a + b, 0) / fees.length : null
  // 共享口径（多条备案用同一个小区总数）按 hhKey 去重，避免放大
  const seenHH = new Set()
  let hhTotal = null
  let hhCount = 0
  for (const p of list) {
    if (!p.hh) continue
    if (p.hhKey) {
      if (seenHH.has(p.hhKey)) continue
      seenHH.add(p.hhKey)
    }
    hhTotal = (hhTotal || 0) + p.hh
    hhCount++
  }
  const prices = list.filter((p) => p.price).map((p) => p.price)
  const priceAvg = prices.length
    ? Math.round(prices.reduce((a, b) => a + b, 0) / prices.length)
    : null
  const ywh = list.filter((p) => p.regime === '业委会').length
  const wgh = list.filter((p) => p.regime === '物管会').length
  const streetSet = new Set(list.map(p => p.district + '|' + p.street))
  return [
    {
      key: 'count', label: '小区数量', value: total.toLocaleString(), unit: '个',
      foot: `覆盖 ${streetSet.size} 个街道`,
      icon: 'M3 21h18M5 21V5l9-2v18m0-13h5v13M9 8h1m-1 4h1m-1 4h1',
    },
    {
      key: 'rate', label: '自治组织覆盖率', value: total ? ((ywh + wgh) * 100 / total).toFixed(1) : '—',
      unit: total ? '%' : '', foot: `已成立 ${(ywh + wgh).toLocaleString()} 个`,
      icon: 'M12 2l8 3v6q0 7-8 11-8-4-8-11V5zM8 11l3 3 5-5',
    },
    {
      key: 'feeAvg', label: '平均物业费', value: avgFee === null ? '—' : avgFee.toFixed(2),
      unit: avgFee === null ? '' : '元/㎡·月', foot: `基于 ${fees.length.toLocaleString()} 个小区`,
      icon: 'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M9 8l3 4 3-4m-6 4h6m-6 3h6m-3-3v6',
    },
    {
      key: 'hh', label: '住宅户数', value: hhTotal === null ? '—' : (hhTotal / 10000).toFixed(1),
      unit: hhTotal === null ? '' : '万户', foot: `基于 ${hhCount.toLocaleString()} 个小区`,
      icon: 'M2 20v-2a5 5 0 0 1 5-5h4a5 5 0 0 1 5 5v2M12.5 7.2a3.5 3.5 0 1 1-7 0 3.5 3.5 0 0 1 7 0M16 4a3.5 3.5 0 0 1 0 7m2 3q4 1 4 6',
    },
    {
      key: 'price', label: '平均挂牌价', value: priceAvg === null ? '—' : priceAvg.toLocaleString(),
      unit: priceAvg === null ? '' : '元/㎡', foot: `历史参考 · ${prices.length.toLocaleString()} 个`,
      icon: 'M3 11 12 3l9 8m-16-1v11h14V10m-10 4h6m-6 3h6',
    },
  ]
})

const regimeSummary = computed(() => {
  const total = filtered.value.length || 1
  const cnt = { 业委会: 0, 物管会: 0, 未成立: 0, 未知: 0 }
  for (const p of filtered.value) cnt[p.regime] = (cnt[p.regime] || 0) + 1
  return REGIMES.map((r) => ({
    key: r.key, color: r.color, count: cnt[r.key] || 0,
    pct: ((cnt[r.key] || 0) / total) * 100,
  }))
})

// ── 街道排行 ──
// 按城区分别汇总，避免同名街道合并。排行和地图共用五个指标的统计口径。
const topStreets = computed(() => {
  const byDistrict = new Map()
  for (const p of filtered.value) {
    if (!byDistrict.has(p.district)) byDistrict.set(p.district, [])
    byDistrict.get(p.district).push(p)
  }
  const rows = []
  for (const [district, list] of byDistrict) {
    for (const { name, value } of aggregateBy(list, 'street')) {
      if (value != null) rows.push({ district, street: name, value })
    }
  }
  return rows.sort((a, b) => b.value - a.value).slice(0, 15)
})

function fmtVal(v) {
  if (metric.value === 'rate') return (v * 100).toFixed(1) + '%'
  if (metric.value === 'feeAvg') return v.toFixed(2)
  return v.toLocaleString()
}

function onMapSelect(name) {
  if (selectedDistrict.value === name) {
    clearSelection()
  } else {
    selectedDistrict.value = name
    selectedStreet.value = ''
  }
}

function onSelectStreet(name) {
  selectedStreet.value = selectedStreet.value === name ? '' : name
}

function clearSelection() {
  selectedDistrict.value = ''
  selectedStreet.value = ''
}

function jumpToStreet(s) {
  selectedDistrict.value = s.district
  selectedStreet.value = s.street
}

// ── 视图切换：两个数据视图共用 district / street 参数，切换时把值搬过去 ──
// 数据下载页不涉及筛选，进出它时原样保留地图/列表的选中状态
function setView(v) {
  if (v === view.value) return
  // 数据下载页和北京折叠页都不涉及筛选，进出它们时原样保留地图/列表的选中状态
  if (v === 'data' || v === 'fold' || view.value === 'data' || view.value === 'fold') {
    view.value = v
    pager.page = 1
    window.scrollTo({ top: 0 })
    return
  }
  if (v === 'list') {
    if (selectedDistrict.value) filters.districts = [selectedDistrict.value]
    listState.street = selectedStreet.value
  } else {
    // 一个区可以直接下钻。多个区仍作为地图的城区筛选。
    const ds = filters.districts
    selectedDistrict.value = ds.length === 1 ? ds[0] : ''
    if (ds.length === 1) filters.districts = []
    selectedStreet.value = listState.street
  }
  view.value = v
  // 两张表的内容完全不同，页码不通用，切视图回到第一页
  pager.page = 1
  window.scrollTo({ top: 0 })
}

// 列表页点「地图」：跳回地图并定位到该街道
function onOpenMap({ district, street }) {
  selectedDistrict.value = district
  const s = street === '（未标注）' ? '' : street
  selectedStreet.value = s
  view.value = 'map'
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

// ── 状态 → URL：router 是唯一出口，只 replace，不新增历史记录（否则后退键会被塞满） ──
const urlTarget = computed(() => {
  // 北京折叠页有自己的一套参数（年份 / 俯角 / 加权 / 范围 / 时间轴模式），
  // 和地图的筛选参数互不相干，所以单独拼，链接更短也更好读
  if (view.value === 'fold') return '/fold' + buildFoldQuery(foldState)
  const path = view.value === 'list' ? '/list'
    : view.value === 'data' ? '/data'
    : '/'
  return path + buildQuery({
    metric: metric.value,
    // 区域筛选可与下钻同时存在，分享时分开保存。
    districts: view.value === 'map' ? (selectedDistrict.value ? [selectedDistrict.value] : []) : filters.districts,
    mapDistricts: view.value === 'map' ? filters.districts : [],
    street: view.value === 'map' ? selectedStreet.value : listState.street,
    regimes: filters.regimes,
    feeMin: filters.feeMin,
    feeMax: filters.feeMax,
    keyword: filters.keyword,
    band: listState.band,
    level: listState.level,
    sortKey: listState.sortKey,
    sortDir: listState.sortDir,
    psortKey: listState.psortKey,
    psortDir: listState.psortDir,
    page: paginated.value ? pager.page : 1,
    size: paginated.value ? pager.size : DEFAULT_PAGE_SIZE,
  })
})

watch(urlTarget, (t) => {
  if (route.fullPath === t) return
  // 换视图（/ ↔ /list）记一条历史，后退键能回到上一个视图；
  // 只是调筛选就 replace，否则点几下筛选就得按十几次后退
  const path = t.split('?')[0]
  if (path !== route.path) router.push(t)
  else router.replace(t)
}, { flush: 'post' })

// 数据加载完成后再按词典规范化一次（把“东城”“东华门”这类简称补成全称）
function applyUrlState(dict, search, viewOverride) {
  const s = readUrl(dict, search)
  view.value = viewOverride || s.view
  metric.value = s.metric
  if (view.value === 'map') {
    selectedDistrict.value = s.districts.length === 1 ? s.districts[0] : ''
    filters.districts = s.mapDistricts
    selectedStreet.value = s.street
  } else {
    filters.districts = [...s.districts]
    listState.street = s.street
  }
  filters.regimes = [...s.regimes]
  filters.feeMin = s.feeMin
  filters.feeMax = s.feeMax
  filters.keyword = s.keyword
  listState.band = s.band
  listState.level = s.level
  listState.sortKey = s.sortKey
  listState.sortDir = s.sortDir
  listState.psortKey = s.psortKey
  listState.psortDir = s.psortDir
  pager.page = s.page
  pager.size = s.size
  // 折叠页的配置只在折叠页解析，免得从别的页面进来时把它改掉
  if (view.value === 'fold') Object.assign(foldState, parseFoldQuery(search))
}

// ── URL → 状态：浏览器前进 / 后退、手改地址栏、老链接重定向都走这里 ──
// 名称词典在数据到位后才有，先用空的，onMounted 里再补一次
const urlDict = ref({ districts: [], streets: [] })

watch(() => route.fullPath, () => {
  // 独立作品不使用主站视图和筛选状态。
  if (route.name === 'one-price') return
  // 和当前状态算出来的地址一致，说明是上面 watch 自己写进去的，不用回灌
  if (route.fullPath === urlTarget.value) return
  applyUrlState(urlDict.value, queryOf(route), viewOfPath(route.path))
})

// ── 复制分享链接 ──
const copied = ref(false)
let copyTimer = null
async function copyLink() {
  const url = location.href
  try {
    await navigator.clipboard.writeText(url)
  } catch (e) {
    const ta = document.createElement('textarea')
    ta.value = url
    ta.style.position = 'fixed'
    ta.style.opacity = '0'
    document.body.appendChild(ta)
    ta.select()
    try { document.execCommand('copy') } catch (_) { /* 忽略 */ }
    ta.remove()
  }
  copied.value = true
  clearTimeout(copyTimer)
  copyTimer = setTimeout(() => { copied.value = false }, 1800)
}

onMounted(async () => {
  try {
    // 用 BASE_URL 拼绝对路径：/list 下用 document.baseURI 拼相对路径时，
    // 一旦地址带尾斜杠（/list/）就会去请求 /list/data/projects.json
    const res = await fetch(`${import.meta.env.BASE_URL}data/projects.json`)
    const json = await res.json()
    meta.value = json.meta || {}
    projects.value = json.projects || []
    // 用真实数据的名称词典把 URL 里的简称补全（?district=东城 → 东城区，?street=东华门 → 东华门街道）
    urlDict.value = {
      districts: meta.value.districts || [],
      streets: [...new Set(projects.value.map((p) => p.street).filter((s) => s && s !== '未标注街道'))],
    }
    applyUrlState(urlDict.value, queryOf(route), viewOfPath(route.path))
  } catch (e) {
    console.error(e)
    loadingMsg.value = '数据加载失败'
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.workspace, .foot { max-width: var(--site-width); margin: auto; padding-inline: var(--gutter); }
.workspace { display: flex; flex-direction: column; gap: 18px; padding-top: 22px; }
.workspace > * { min-width: 0; }
.foot { display: flex; justify-content: space-between; flex-wrap: wrap; gap: 6px; color: var(--text-faint); font-size: 12px; padding-block: 22px 28px; }
.loading { min-height: 60vh; display: grid; place-content: center; justify-items: center; gap: 18px; color: var(--text-dim); }
.spinner { width: 32px; height: 32px; border: 3px solid var(--border); border-top-color: var(--accent); border-radius: 50%; animation: spin .9s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
.metric-list { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: clamp(10px, 1.1vw, 18px); }
.metric-btn, .rank-item, .reset, .open-filters, .f-chip, .apply { border: 0; font: inherit; color: inherit; background: none; cursor: pointer; }
.metric-btn {
  position: relative; isolation: isolate; overflow: hidden; text-align: left;
  display: flex; flex-direction: column; align-items: flex-start;
  padding: 15px clamp(14px, 1.4vw, 25px) 14px;
  border: 1px solid var(--border-soft); border-radius: var(--radius); background: var(--panel);
  transition: border-color .18s, background .18s;
}
.metric-btn:hover { border-color: #73a99a; }
.metric-btn.active { color: #fff; background: #126457; border-color: #126457; }
.metric-name { display: flex; align-items: center; gap: 7px; font-size: 14px; color: var(--text-dim); font-weight: 550; }
.metric-name svg { width: 18px; height: 18px; color: var(--accent); }
.metric-value { font-size: clamp(28px, 2.3vw, 38px); font-weight: 650; line-height: 1.2; margin: 6px 0 3px; letter-spacing: -.025em; }
.metric-value small { font-size: 13px; font-weight: 400; margin-left: 5px; letter-spacing: 0; color: var(--text-dim); }
.metric-foot { font-size: 12px; color: var(--text-faint); }
.active .metric-name, .active .metric-name svg, .active small { color: #fff; }
.active .metric-foot { color: #d2eee4; }
.contours { position: absolute; z-index: -1; height: 100%; top: 0; right: 0; stroke: #9cead442; stroke-width: 1.1px; }
.main {
  display: grid; grid-template-columns: minmax(0, 1fr) clamp(340px, 26vw, 410px);
  gap: 18px; --map-height: clamp(410px, calc(100svh - 327px), 795px);
}
.center, .right { min-width: 0; overflow: hidden; }
.map-head, .map-actions, .open-filters, .search, .rank-heading, .filter-footer, .fee-range, .result-summary {
  display: flex; align-items: center;
}
.map-head, .rank-heading, .filter-footer, .result-summary { justify-content: space-between; gap: 12px; }
.map-head { min-height: 69px; padding: 14px 18px; border-bottom: 1px solid var(--border-soft); }
.map-head h2, .rank-heading h2, .composition h2 { font-size: 17px; font-weight: 650; line-height: 1.4; }
.map-head h2 { display: flex; gap: 7px; align-items: center; }
.map-head h2 svg { color: var(--accent); margin-right: 1px; }
.map-head h2 span { color: #87a198; }
.map-actions { gap: 9px; }
.search { background: var(--panel-2); border-radius: 8px; color: var(--text-faint); padding: 0 12px; width: clamp(216px, 21vw, 352px); gap: 8px; }
.search, .open-filters, .fee-range input { height: 39px; border: 1px solid var(--border-soft); }
.search:focus-within { border-color: var(--accent); box-shadow: 0 0 0 3px #0b756411; }
.search input { flex: 1; min-width: 0; color: var(--text); font: inherit; font-size: 13px; border: 0; background: transparent; height: 100%; }
.search input:focus-visible { outline: none; }
.search input::placeholder { color: var(--text-faint); }
.search svg, .open-filters svg { width: 17px; height: 17px; flex-shrink: 0; }
.open-filters { gap: 6px; padding-inline: 13px; font-size: 13px; border-color: var(--border); border-radius: 8px; }
.open-filters:hover, .open-filters.applied { background: var(--panel-3); color: #065e51; border-color: #a4cabe; }
.open-filters span { font-weight: 700; }
.map-wrap { position: relative; height: var(--map-height); background-color: #f2f6f2; background-image: radial-gradient(#93ada839 .8px, transparent 1px); background-size: 17px 17px; }
.map-guide, .map-hint { position: absolute; left: 18px; top: 14px; z-index: 1; font-size: 12px; color: var(--text-faint); pointer-events: none; }
.map-hint { top: 38px; color: var(--orange); }
fieldset { border: 0; margin-block: 22px; min-width: 0; }
legend { font-weight: 600; margin-bottom: 9px; }
legend small { margin-left: 5px; font-weight: 400; color: var(--text-faint); }
.options { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; }
.f-chip { display: inline-flex; align-items: center; gap: 6px; justify-content: center; padding: 8px 2px; font-size: 14px; border: 1px solid var(--border); border-radius: 8px; }
.f-chip[aria-pressed=true], .f-chip:hover { border-color: var(--accent); background: var(--panel-3); color: var(--accent); }
.fee-range { gap: 12px; color: var(--text-faint); }
.fee-range input { flex: 1; min-width: 0; padding-inline: 12px; color: var(--text); font: inherit; border-radius: 7px; }
.filter-footer { margin-top: 26px; border-top: 1px solid var(--border-soft); padding-top: 20px; }
.apply { border-radius: 9px; padding: 10px 20px; color: white; background: var(--accent); }
.reset { color: var(--accent); font-size: 14px; }
.reset:hover { text-decoration: underline; }
.right { display: flex; flex-direction: column; --inset: clamp(16px, 1.5vw, 24px); }
.rank-heading { margin: 0 var(--inset); padding-block: 20px 15px; border-bottom: 1px solid var(--border-soft); }
.rank-heading span { color: var(--text-faint); font-size: 12px; }
.rank-list { flex: 1; height: 0; padding: 6px 0; overflow: auto; scrollbar-width: thin; scrollbar-color: #d6e3dd transparent; }
.rank-item {
  display: grid; align-items: center; width: 100%; padding: 0 var(--inset);
  grid-template-columns: 22px minmax(0, 1.52fr) minmax(42px, 1fr) auto;
  height: calc(100% / var(--rank-rows, 10)); gap: 9px; font-size: 13px; text-align: left;
}
.rank-item:hover { background: var(--panel-2); }
.rank-item:focus-visible { outline-offset: -3px; }
.rank-no { color: var(--text-faint); font-size: 12px; font-weight: 550; }
.rank-item:nth-child(-n + 3) .rank-no { color: #cb5927; font-weight: 700; }
.rank-mid { display: flex; gap: 7px; white-space: nowrap; align-items: baseline; }
.rank-mid strong { overflow: hidden; text-overflow: ellipsis; font-weight: 500; }
.rank-mid span { color: var(--text-faint); font-size: 11px; }
.rank-bar { height: 5px; background: #edf3f0; border-radius: 10px; }
.rank-bar i { display: block; height: 100%; background: #47a28d; border-radius: inherit; }
.rank-item:nth-child(-n + 3) .rank-bar i { background: var(--accent); }
.rank-val { font-weight: 650; min-width: 30px; text-align: right; }
.composition { border-top: 1px solid var(--border-soft); margin-inline: var(--inset); padding-block: 18px 21px; }
.stack { display: flex; gap: 2px; height: 9px; border-radius: 3px; margin: 14px 0; overflow: hidden; }
.regimes { display: grid; grid-template-columns: 1fr 1fr; gap: 8px 18px; }
.regime { display: flex; align-items: center; gap: 5px; white-space: nowrap; font-size: 12px; color: var(--text-dim); }
.regime strong { color: var(--text); font-weight: 600; margin-left: auto; }
.regime span:last-child { font-size: 11px; color: var(--text-faint); }
.result-summary { color: var(--text-dim); }
@media (min-width: 961px) {
  .right { contain: size; }
  .rank-list { --rank-rows: 8; }
}
@media (min-width: 961px) and (min-height: 845px) {
  .rank-list { --rank-rows: 10; }
}
@media (min-width: 961px) and (min-height: 965px) {
  .rank-list { --rank-rows: 12; }
}
@media (min-width: 961px) and (min-height: 1070px) {
  .rank-list { --rank-rows: 15; }
}
@media (min-width: 961px) and (max-height: 775px) {
  .workspace { padding-top: 15px; gap: 14px; }
  .metric-btn { padding-block: 10px; }
  .metric-value { font-size: 27px; margin-block: 3px; }
  .map-head { min-height: 60px; padding-block: 10px; }
  .main { --map-height: max(394px, calc(100svh - 283px)); }
  .rank-list { --rank-rows: 7; }
}
@media (max-width: 1150px) {
  .main { gap: 12px; grid-template-columns: minmax(0, 1fr) 335px; }
  .map-head { padding-inline: 14px; }
  .map-head h2 { gap: 4px; font-size: 15px; }
  .map-head h2 svg { display: none; }
  .map-actions { gap: 6px; }
  .metric-btn { padding: 12px; }
  .metric-name { font-size: 13px; }
  .metric-value { font-size: 26px; }
  .metric-value small { font-size: 11px; }
  .metric-foot { font-size: 11px; }
}
@media (max-width: 960px) {
  .main { grid-template-columns: 1fr; --map-height: clamp(440px, 61vw, 540px); }
  .right { max-height: 590px; }
  .rank-list { flex: none; height: 310px; --rank-rows: 7; }
  .regimes { grid-template-columns: repeat(4, 1fr); }
  .metric-name svg { display: none; }
  .metric-value { font-size: 23px; }
  .metric-btn { padding: 12px 9px; }
  .metric-foot { line-height: 1.4; }
  .metric-value small { margin-left: 3px; }
  .metric-list { gap: 6px; }
}
@media (max-width: 760px) {
  .workspace { gap: 13px; padding-top: 14px; }
  .metric-list { display: flex; position: relative; overflow-x: auto; scroll-snap-type: x proximity; scrollbar-width: none; margin-inline: calc(-1 * var(--gutter)); padding-inline: var(--gutter); scroll-padding-inline: var(--gutter); gap: 9px; }
  .map-guide { font-size: 11px; top: 9px; left: 12px; }
  .metric-btn { flex: 0 0 145px; scroll-snap-align: start; padding: 10px 12px; border-radius: 11px; }
  .metric-value { margin: 4px 0 2px; font-size: 23px; }
  .metric-name svg { display: block; width: 15px; height: 15px; }
  .metric-name { gap: 5px; }
  .regimes { grid-template-columns: 1fr 1fr; }
  .map-head { flex-direction: column-reverse; align-items: stretch; gap: 12px; padding: 12px; }
  .map-head h2 { font-size: 15px; gap: 6px; }
  .map-head h2 svg { display: block; width: 16px; }
  .search { flex: 1; min-width: 0; padding-inline: 9px; gap: 6px; }
  .open-filters { padding-inline: 10px; }
  .main { --map-height: clamp(375px, 99vw, 480px); }
  .rank-list { height: 270px; --rank-rows: 6; }
}
@media (max-width: 385px) {
  .regimes { grid-template-columns: 1fr; }
  .options:not(.districts) { grid-template-columns: repeat(2, 1fr); }
  .rank-item { gap: 5px; }
  .search input { font-size: 12px; }
  .search svg { display: none; }
}
@media (max-height: 720px) {
  .site-dialog .dialog-inner { padding-block: 16px 0; }
  .filter-footer { position: sticky; bottom: 0; background: var(--panel); margin-top: 12px; padding-block: 12px; }
  fieldset { margin-block: 16px; }
  .f-chip { padding-block: 6px; }
}
</style>
