<template>
  <div class="fold">
    <!-- ── 标题 ── -->
    <div class="fold-hd">
      <div class="fold-title">
        <h2>ICT作业-北京折叠</h2>
        <p>将 10330 个住宅小区折回所属街道，用高度立起这座城市。颜色只分指标，高低才是数据。拖动下方时间轴，看城市长出来。</p>
      </div>
      <div class="fold-ctrl">
        <label class="fold-pitch" title="俯角：越小越接近平视（柱高最明显），越大越接近俯视（最像地图）。朝向始终正北，不会转动">
          <span>俯角</span>
          <input type="range" :min="FOLD_PITCH_MIN" :max="FOLD_PITCH_MAX" step="0.5" :value="pitch" @input="setPitch" />
          <b>{{ pitchDeg }}°</b>
        </label>
        <button class="fold-btn" :class="{ on: advOpen }" @click="advOpen = !advOpen">
          高级选项 <span class="caret">{{ advOpen ? '▴' : '▾' }}</span>
        </button>
        <button class="fold-btn" @click="resetView">重置视角</button>
      </div>
    </div>

    <!-- ── 高级选项（默认折叠） ── -->
    <section v-if="advOpen" class="fold-adv">
      <div class="adv-row">
        <span class="adv-label">加权方法</span>
        <div class="seg">
          <button :class="{ on: mode === 'weighted' }" @click="mode = 'weighted'">户数加权</button>
          <button :class="{ on: mode === 'simple' }" @click="mode = 'simple'">简单平均</button>
        </div>
      </div>
      <div class="adv-row">
        <span class="adv-label">查看范围</span>
        <div class="seg">
          <button :class="{ on: scope === 'all' }" @click="setScope('all')">全城</button>
          <button :class="{ on: scope === 'core6' }" @click="setScope('core6')">仅城六区</button>
        </div>
      </div>
      <div class="adv-row">
        <span class="adv-label">时间轴</span>
        <div class="seg">
          <button :class="{ on: timeMode === 'cumulative' }" @click="timeMode = 'cumulative'">该年及以前建成的都算</button>
          <button :class="{ on: timeMode === 'single' }" @click="timeMode = 'single'">只看当年新建</button>
        </div>
      </div>
      <p class="adv-hint">
        户数图是「合计」，不受加权方法影响。时间轴「只看当年新建」时，1949 那一列仍是 1949 年及以前建成的全部。
        柱高 = 25% 分位→25、75% 分位→125，两端各自线性接到 4 和 320（单位：格）。颜色按排名分 6 档，越深越高。
        没有数据 = 柱高归零，露出贴地暗灰薄板；柱子顶出画框是正常的，缩小即可看全。
      </p>
      <p class="adv-hint">
        口径：户数 = 街道内小区户数合计（链家登记 + 网络补查，不封顶）；物业费 = 小区登记的最高一档（住建委 2026 备案）；
        房价 = 链家 2018-11 / 2019-02 挂牌参考价，<b>不是成交价</b>；建成年代 = 链家 age，越早越高。
        后三项都以户数加权，没有户数的小区不参与。
      </p>
      <p class="adv-hint">
        20 个街道（六里桥、看丹、成寿寺、龙泽园等 2018 年后新设建制）在公开边界数据里没有多边形，画不出来，涉及 7% 的小区。
      </p>
    </section>

    <!-- ── 时间轴 ── -->
    <section class="fold-time"
             @pointerdown="onTimeDown"
             @pointermove="onTimeMove"
             @pointerup="onTimeUp"
             @pointerleave="onTimeUp">
      <div class="fold-time-hd">
        <span class="ft-year">{{ yearLabel }}</span>
        <span class="ft-new">当年新建成 <b>{{ newCount }}</b> 个小区<template v-if="year === minYear">（含 1949 年前）</template></span>
        <span class="ft-cum">
          <template v-if="timeMode === 'cumulative'">累计 <b>{{ cumCount.toLocaleString() }}</b> 个</template>
          <template v-else>当年合计 <b>{{ cumCount.toLocaleString() }}</b> 个</template>
          <template v-if="cumHh"> · {{ (cumHh / 10000).toFixed(0) }} 万户</template>
        </span>
        <div class="ft-play-group" @pointerdown.stop @click.stop @pointerup.stop>
          <button class="ft-play" @click.stop="togglePlay" :title="playing ? '暂停' : '播放'">
            <span v-if="playing">❚❚</span><span v-else>▶</span>
          </button>
          <div class="seg seg-sm">
            <button v-for="s in SPEEDS" :key="s" :class="{ on: speed === s }" @click.stop="setSpeed(s)">{{ s }}年/秒</button>
          </div>
        </div>
      </div>
      <div class="fold-time-canvas">
        <canvas ref="timeCanvas"></canvas>
        <div class="ft-cursor" :style="{ left: cursorPct + '%' }"><i></i></div>
      </div>
      <div class="fold-time-axis">
        <span v-for="t in ticks" :key="t" :style="{ left: ((t - minYear) / (maxYear - minYear)) * 100 + '%' }">{{ t }}</span>
      </div>
    </section>

    <div v-if="error" class="fold-err">{{ error }}</div>
    <div v-else-if="!ready" class="fold-loading">
      <span class="fold-spin"></span>正在读取 16 个区的街道边界…
    </div>

    <!-- ── 田字格：户数 / 房价 · 建成年代 / 物业费 ── -->
    <div class="fold-grid" :class="{ dim: !ready }">
      <section v-for="(m, i) in METRICS" :key="m.key" class="fold-cell">
        <div class="fold-cell-hd">
          <span class="fold-swatch" :style="{ background: m.color }"></span>
          <b>{{ m.label }}</b>
          <span class="fold-unit">{{ m.unit }}</span>
          <span class="fold-ramp" :title="`颜色越深 ${m.label} 越高`">
            <i v-for="(c, k) in m.ramp" :key="k" :style="{ background: c }"></i>
          </span>
          <span class="fold-note">有值街道 <b>{{ statOf(i).count }}</b>/{{ streetTotal }} · 中位 {{ statOf(i).median }}</span>
        </div>
        <div
          class="fold-canvas"
          @pointerdown="onDown($event, i)"
          @pointermove="onMove($event, i)"
          @pointerup="onUp"
          @pointercancel="onUp"
          @pointerleave="onLeave(i)"
          @wheel.prevent="onWheel"
        >
          <canvas :ref="(el) => setCanvas(el, i)"></canvas>
          <canvas class="fold-overlay" :ref="(el) => setOverlay(el, i)"></canvas>
        </div>
      </section>
    </div>

    <!-- ── 图例 ── -->
    <div class="fold-legend">
      <span class="fold-lg-title">高度</span>
      <span>{{ mode === 'weighted' ? '户数加权' : '简单平均' }}；户数图为合计</span>
      <span class="fold-lg-sep"></span>
      <span>颜色按排名 6 档，越深越高</span>
      <span class="fold-lg-sep"></span>
      <span class="fold-lg-dist">区界 蓝线 · 区名 蓝色标注</span>
      <span class="fold-lg-sep"></span>
      <span class="fold-lg-blank"><i></i>没有数据：留白</span>
      <span class="fold-lg-sep"></span>
      <span>滚轮缩放 · 拖动平移 · 俯角可调 · 朝向固定正北</span>
    </div>

    <!-- ── 悬停提示 ── -->
    <div v-if="hover" class="fold-tip" :style="{ left: hover.x + 'px', top: hover.y + 'px' }">
      <div class="ft-name">{{ hover.district }} · {{ hover.street }}</div>
      <div v-if="hover.hasData" class="ft-val">
        <b>{{ hover.text }}</b><span>{{ hover.unit }}</span>
      </div>
      <div v-else class="ft-val ft-empty">这一年还没有数据</div>
      <div v-if="hover.hasData" class="ft-meta">
        参与加权 {{ hover.nUsed }} 个小区<template v-if="hover.n > hover.nUsed">／共 {{ hover.n }} 个</template>
        · 合计 {{ hover.hh >= 10000 ? (hover.hh / 10000).toFixed(1) + ' 万户' : hover.hh + ' 户' }}
      </div>
      <div v-if="hover.hasData" class="ft-meta">高度 {{ hover.height.toFixed(0) }} 格</div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount, watch, nextTick } from 'vue'
import { METRICS, buildMetric, aggregateStreets, heightOf, toHeightScale, rampColor } from '../utils/foldAgg.js'
import { DISTRICTS, buildCityGeo, matchPolysToData, project } from '../utils/foldGeo.js'
import { FoldScene, makeView, panBy, basisOf, projectToNdc, DEFAULT_ZOOM, HEIGHT_M_PER_UNIT } from '../utils/foldScene.js'
import { foldState, FOLD_DEFAULTS, FOLD_YEAR_MIN, FOLD_YEAR_MAX, FOLD_PITCH_MIN, FOLD_PITCH_MAX } from '../utils/foldQuery.js'
import bjGeo from '../data/beijing.json'

const props = defineProps({
  projects: { type: Array, default: () => [] },
})

/** 城六区 = 建城区 */
const CORE6 = new Set(['东城区', '西城区', '朝阳区', '海淀区', '丰台区', '石景山区'])

/** 时间轴跨度：北京有几百年的老院子，太早的年份单独一列没有意义，统一并进 1949 */
const YEAR_MIN = FOLD_YEAR_MIN
const YEAR_MAX = FOLD_YEAR_MAX
const SPEEDS = [1, 5, 10]
const yearBucket = (y) => (y < YEAR_MIN ? YEAR_MIN : y > YEAR_MAX ? YEAR_MAX : y)
const deg2rad = (d) => (d * Math.PI) / 180

const ready = ref(false)
const error = ref('')
const advOpen = ref(false)
const speed = ref(5)
const playing = ref(false)
const streetTotal = ref(331)
const stats = ref({})
const hover = ref(null)

/* 配置项全部代理到共享状态 foldState：App.vue 的 URL 生成器读它，这里写它 */
const mode = computed({
  get: () => (foldState.weight === 'avg' ? 'simple' : 'weighted'),
  set: (v) => { foldState.weight = v === 'simple' ? 'avg' : 'hh' },
})
const scope = computed({
  get: () => foldState.scope,
  set: (v) => { foldState.scope = v },
})
const timeMode = computed({
  get: () => (foldState.time === 'single' ? 'single' : 'cumulative'),
  set: (v) => { foldState.time = v === 'single' ? 'single' : 'cum' },
})
const pitch = computed({
  get: () => foldState.pitch,
  set: (v) => { foldState.pitch = Math.round(Number(v) * 2) / 2 },
})
const pitchDeg = computed(() => Math.round(foldState.pitch))
const timeCanvas = ref(null)

const canvases = []
const overlays = []
const scenes = []

let allPolys = []
let polys = []
let view = null
let slotOf = new Map()
let slotCount = 0
let anchors = {}
let colorByGkey = {}
let matchCache = {}
let gkeysByDataKey = {}
let rafId = 0
let playTimer = null

// ── 区界（供 overlay 用，投影成米） ──
let districtsShapes = []

// ── 时间轴状态 ──
const minYear = YEAR_MIN
const maxYear = YEAR_MAX
const year = computed({
  get: () => foldState.year,
  set: (v) => {
    const lo = YEAR_MIN
    const hi = YEAR_MAX
    foldState.year = Math.min(hi, Math.max(lo, Math.round(v)))
  },
})

const yearCounts = computed(() => {
  const c = new Map()
  for (const p of props.projects) {
    if (!p.year) continue
    if (scope.value === 'core6' && !CORE6.has(p.district)) continue
    const b = yearBucket(p.year)
    c.set(b, (c.get(b) || 0) + 1)
  }
  return c
})

const yearList = computed(() => {
  const arr = []
  for (let y = minYear; y <= maxYear; y++) arr.push({ y, n: yearCounts.value.get(y) || 0 })
  return arr
})

const cursorPct = computed(() => ((year.value - minYear) / (maxYear - minYear)) * 100)

const yearLabel = computed(() => {
  if (timeMode.value === 'single') {
    return year.value === minYear ? '1949 年及以前建成' : `${year.value} 年建成`
  }
  return year.value >= maxYear ? '全部（含年代未知）' : `截至 ${year.value} 年`
})

const newCount = computed(() => yearCounts.value.get(yearBucket(year.value)) || 0)

const subset = computed(() => {
  const all = props.projects
  const inScope = (p) => scope.value === 'all' || CORE6.has(p.district)
  if (timeMode.value === 'single') {
    return all.filter((p) => p.year && inScope(p) && yearBucket(p.year) === year.value)
  }
  if (year.value >= maxYear) return all.filter(inScope)
  return all.filter((p) => p.year && inScope(p) && p.year <= year.value)
})

const yearAgg = computed(() => {
  const out = {}
  for (const m of METRICS) out[m.key] = aggregateStreets(subset.value, m.key)
  return out
})

const cumCount = computed(() => subset.value.length)

const cumHh = computed(() => {
  let t = 0
  const seen = new Set()
  for (const p of subset.value) {
    if (!(p.hh > 0)) continue
    if (p.hhKey) { if (seen.has(p.hhKey)) continue; seen.add(p.hhKey) }
    t += p.hh
  }
  return t
})

const ticks = computed(() => {
  const a = []
  for (let y = 1950; y <= maxYear; y += 10) a.push(y)
  return a
})

function statOf(i) {
  return stats.value[METRICS[i].key] || { count: 0, median: '—' }
}

function setCanvas(el, i) {
  if (el) canvases[i] = el
}
function setOverlay(el, i) {
  if (el) overlays[i] = el
}

// ── 渲染 ──
function schedule() {
  if (rafId) return
  rafId = requestAnimationFrame(() => {
    rafId = 0
    for (const s of scenes) if (s) s.render(view)
    drawOverlays()
  })
}

function fmtValue(key, v) {
  if (v == null) return '—'
  if (key === 'fee') return v.toFixed(2)
  if (key === 'hh' || key === 'price') return Math.round(v).toLocaleString()
  return String(Math.round(v))
}

function applyHeights() {
  if (!ready.value) return
  const agg = yearAgg.value
  const stat = {}
  METRICS.forEach((m, i) => {
    const scene = scenes[i]
    if (!scene) return
    const heights = new Float32Array(slotCount)
    const vals = []
    for (const [dataKey, st] of agg[m.key]) {
      const v = mode.value === 'simple' ? st.simple : st.weighted
      if (v == null) continue
      const h = heightOf(toHeightScale(v, m.key), anchors[m.key])
      const gs = gkeysByDataKey[m.key].get(dataKey)
      if (!gs) continue
      for (const g of gs) heights[slotOf.get(g)] = h
      vals.push(v)
    }
    scene.setHeights(heights)
    vals.sort((a, b) => a - b)
    stat[m.key] = {
      count: vals.length,
      median: vals.length ? fmtValue(m.key, vals[vals.length >> 1]) : '—',
    }
  })
  stats.value = stat
  schedule()
}

/** 区界 + 区名：叠在 WebGL 画布之上的一层 2D 画布 */
function drawOverlays() {
  if (!view) return
  for (let i = 0; i < scenes.length; i++) {
    const cv = overlays[i]
    if (!cv) continue
    const w = cv.clientWidth
    const h = cv.clientHeight
    if (!w || !h) continue
    const dpr = Math.min(window.devicePixelRatio || 1, 2)
    if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) {
      cv.width = Math.round(w * dpr)
      cv.height = Math.round(h * dpr)
    }
    const g = cv.getContext('2d')
    g.setTransform(dpr, 0, 0, dpr, 0, 0)
    g.clearRect(0, 0, w, h)
    const b = basisOf(view, h / w)

    g.lineWidth = 1
    g.strokeStyle = 'rgba(120, 170, 235, 0.42)'
    g.beginPath()
    for (const d of districtsShapes) {
      for (const ring of d.rings) {
        let started = false
        for (const [x, y] of ring) {
          const ndc = projectToNdc([x, y, 0], b)
          if (!Number.isFinite(ndc[0]) || !Number.isFinite(ndc[1])) continue
          const px = (ndc[0] * 0.5 + 0.5) * w
          const py = (0.5 - ndc[1] * 0.5) * h
          if (!started) { g.moveTo(px, py); started = true }
          else g.lineTo(px, py)
        }
      }
    }
    g.stroke()

    // 区名
    g.font = '10.5px -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif'
    g.textAlign = 'center'
    g.textBaseline = 'middle'
    for (const d of districtsShapes) {
      const ndc = projectToNdc([d.cx, d.cy, 0], b)
      if (Math.abs(ndc[0]) > 0.92 || Math.abs(ndc[1]) > 0.92) continue
      const px = (ndc[0] * 0.5 + 0.5) * w
      const py = (0.5 - ndc[1] * 0.5) * h
      g.strokeStyle = 'rgba(8, 12, 20, 0.85)'
      g.lineWidth = 3
      g.strokeText(d.name.replace(/区$/, ''), px, py)
      g.fillStyle = 'rgba(150, 190, 245, 0.75)'
      g.fillText(d.name.replace(/区$/, ''), px, py)
    }
  }
}

function resetView() {
  if (!view) return
  fitView(polys)
  pitch.value = FOLD_DEFAULTS.pitch
  schedule()
}

/** 俯角：只改仰角，不改朝向（yaw 恒为 -90°，正北朝上）。写入共享状态后由 watcher 落到相机上 */
function setPitch(e) {
  pitch.value = Number(e.target.value)
}

// ── 取景 ──
function bboxOf(list) {
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity
  for (const p of list) {
    for (const [x, y] of p.ring) {
      if (x < minX) minX = x
      if (y < minY) minY = y
      if (x > maxX) maxX = x
      if (y > maxY) maxY = y
    }
  }
  return Number.isFinite(minX) ? { minX, minY, maxX, maxY } : null
}

/** 默认取景：建城区（城六区），远郊靠缩小看 */
function fitView(list) {
  const target = scope.value === 'core6'
    ? list
    : allPolys.filter((p) => CORE6.has(p.district))
  const bb = bboxOf(target && target.length ? target : list)
  if (!bb) return
  view.cx = (bb.minX + bb.maxX) / 2
  view.cy = (bb.minY + bb.maxY) / 2
  view.radius = Math.max(bb.maxX - bb.minX, bb.maxY - bb.minY) / 2
  view.zoom = DEFAULT_ZOOM
  view.panX = 0
  view.panY = 0
}

function rebuild() {
  polys = scope.value === 'core6' ? allPolys.filter((p) => CORE6.has(p.district)) : allPolys
  streetTotal.value = new Set(polys.map((p) => p.gkey)).size
  fitView(polys)
  METRICS.forEach((m, i) => {
    if (scenes[i]) scenes[i].build(polys, slotOf, colorByGkey[m.key], slotCount)
  })
  applyHeights()
}

function setScope(s) {
  scope.value = s
}

// ── 播放 ──
function setSpeed(s) {
  speed.value = s
  if (playing.value) startPlay()
}

function togglePlay() {
  if (playing.value) stopPlay()
  else startPlay()
}

function startPlay() {
  stopPlay()
  playing.value = true
  if (year.value >= maxYear) year.value = minYear
  playTimer = setInterval(() => {
    if (year.value >= maxYear) { stopPlay(); return }
    year.value = Math.min(maxYear, year.value + 1)
  }, 1000 / speed.value)
}

function stopPlay() {
  playing.value = false
  if (playTimer) { clearInterval(playTimer); playTimer = null }
}

// ── 时间轴交互 ──
function yearAt(clientX, el) {
  const rect = el.getBoundingClientRect()
  const r = Math.min(1, Math.max(0, (clientX - rect.left) / rect.width))
  return Math.round(minYear + r * (maxYear - minYear))
}

let timeDragging = false
function onTimeDown(e) {
  // 播放/倍速按钮在时间轴容器里，不能让外层把指针捕获走：
  // 一旦 setPointerCapture，pointerup 会被重定向到容器，click 的目标也跟着变成容器，
  // 按钮上的 @click 就永远收不到。所以这里先排除控件区。
  if (e.target.closest('.ft-play-group')) return
  timeDragging = true
  stopPlay()
  year.value = yearAt(e.clientX, e.currentTarget)
  e.currentTarget.setPointerCapture?.(e.pointerId)
}
function onTimeMove(e) {
  if (!timeDragging) return
  year.value = yearAt(e.clientX, e.currentTarget)
}
function onTimeUp() {
  timeDragging = false
}

function drawTimeline() {
  const cv = timeCanvas.value
  if (!cv) return
  const dpr = Math.min(window.devicePixelRatio || 1, 2)
  const w = cv.clientWidth
  const h = cv.clientHeight
  if (!w || !h) return
  cv.width = Math.round(w * dpr)
  cv.height = Math.round(h * dpr)
  const g = cv.getContext('2d')
  g.setTransform(dpr, 0, 0, dpr, 0, 0)
  g.clearRect(0, 0, w, h)

  const list = yearList.value
  const bw = w / (list.length || 1)
  const maxN = list.reduce((a, b) => Math.max(a, b.n), 1)
  const pad = 2
  for (let i = 0; i < list.length; i++) {
    const it = list[i]
    if (!it.n) continue
    const bh = Math.max(1.5, (it.n / maxN) * (h - pad * 2))
    const active = timeMode.value === 'single' ? it.y === year.value : it.y <= year.value
    g.fillStyle = active ? 'rgba(76,154,255,0.92)' : 'rgba(76,154,255,0.22)'
    g.fillRect(i * bw, h - pad - bh, Math.max(1, bw - 0.5), bh)
  }
}

// ── 画布交互：拖动=平移，滚轮=缩放，不旋转 ──
let dragging = false
let last = { x: 0, y: 0 }

function onDown(e) {
  dragging = true
  last = { x: e.clientX, y: e.clientY }
  e.currentTarget.setPointerCapture?.(e.pointerId)
}

function onMove(e, i) {
  if (!view) return
  if (dragging) {
    const dx = e.clientX - last.x
    const dy = e.clientY - last.y
    last = { x: e.clientX, y: e.clientY }
    panBy(view, dx, dy, e.currentTarget.clientWidth, e.currentTarget.clientHeight)
    hover.value = null
    schedule()
    return
  }
  const scene = scenes[i]
  if (!scene) return
  const rect = e.currentTarget.getBoundingClientRect()
  const hit = scene.pick(view, e.clientX - rect.left, e.clientY - rect.top)
  if (!hit) { hover.value = null; return }
  const m = METRICS[i]
  const dataKey = matchCache[m.key].get(hit.poly.gkey)
  const st = dataKey ? yearAgg.value[m.key].get(dataKey) : null
  const v = st ? (mode.value === 'simple' ? st.simple : st.weighted) : null
  hover.value = {
    x: e.clientX + 16,
    y: e.clientY + 14,
    district: hit.poly.district,
    street: hit.poly.name,
    hasData: v != null,
    text: v == null ? '' : fmtValue(m.key, v),
    unit: m.unit,
    nUsed: st ? st.nUsed : 0,
    n: st ? st.n : 0,
    hh: st ? st.hh : 0,
    height: hit.slot >= 0 ? scene.heights[hit.slot] / HEIGHT_M_PER_UNIT : 0,
  }
}

function onUp() {
  dragging = false
}

function onLeave() {
  if (!dragging) hover.value = null
}

function onWheel(e) {
  if (!view) return
  view.zoom = Math.min(24, Math.max(0.35, view.zoom * Math.exp(-e.deltaY * 0.0015)))
  schedule()
}

function onResize() {
  schedule()
  drawTimeline()
}

// ── 装载 ──
async function loadGeo() {
  const out = {}
  await Promise.all(DISTRICTS.map(async (d) => {
    const url = new URL(`data/streets/${encodeURIComponent(d)}.json`, document.baseURI)
    const res = await fetch(url)
    if (!res.ok) throw new Error(`${d} 边界加载失败 HTTP ${res.status}`)
    out[d] = await res.json()
  }))
  return out
}

/** 把 16 个区的行政边界投影成米，供 overlay 画 */
function buildDistrictShapes() {
  const out = []
  for (const f of bjGeo.features) {
    const name = f.properties?.name || ''
    const geom = f.geometry
    if (!geom) continue
    const polys = geom.type === 'Polygon' ? [geom.coordinates] : geom.coordinates
    const rings = []
    for (const polyRings of polys) {
      const outer = polyRings[0]
      if (!outer || outer.length < 3) continue
      rings.push(outer.map(project))
    }
    if (!rings.length) continue
    const c = f.properties?.centroid || f.properties?.center
    const [cx, cy] = c ? project(c) : project(rings[0][0])
    out.push({ name, rings, cx, cy })
  }
  return out
}

onMounted(async () => {
  try {
    const geo = await loadGeo()
    const built = buildCityGeo(geo)
    allPolys = built.polys
    districtsShapes = buildDistrictShapes()

    // 槽位：按「区|街道」去重，多块面共用一个槽
    let i = 0
    for (const g of new Set(allPolys.map((p) => p.gkey))) { slotOf.set(g, i); i++ }
    slotCount = i

    view = makeView(built.bbox)
    view.pitch = deg2rad(foldState.pitch)
    // 首屏也要尊重 URL 里的 scope（分享链接可能直接是仅城六区）
    polys = scope.value === 'core6' ? allPolys.filter((p) => CORE6.has(p.district)) : allPolys
    streetTotal.value = new Set(polys.map((p) => p.gkey)).size
    fitView(polys)

    for (const m of METRICS) {
      const full = buildMetric(props.projects, m.key, 'weighted')
      anchors[m.key] = full.anchors
      matchCache[m.key] = matchPolysToData(allPolys, new Set(full.values.keys()))

      const g2d = new Map()
      for (const [g, dataKey] of matchCache[m.key]) {
        if (!dataKey) continue
        if (!g2d.has(dataKey)) g2d.set(dataKey, [])
        g2d.get(dataKey).push(g)
      }
      gkeysByDataKey[m.key] = g2d

      const colors = new Map()
      for (const [g, dataKey] of matchCache[m.key]) {
        if (!dataKey) continue
        const item = full.values.get(dataKey)
        if (item) colors.set(g, rampColor(m, item.rank))
      }
      colorByGkey[m.key] = colors
    }

    // 兼容旧的 /fold#1985 写法；带 query 时以 query 为准
    const h = parseInt(String(location.hash || '').replace('#', ''), 10)
    if (Number.isFinite(h) && foldState.year === FOLD_DEFAULTS.year) year.value = h

    await nextTick()
    METRICS.forEach((m, idx) => {
      const canvas = canvases[idx]
      if (!canvas) return
      try {
        const scene = new FoldScene(canvas)
        scene.build(polys, slotOf, colorByGkey[m.key], slotCount)
        scenes[idx] = scene
      } catch (err) {
        console.error('WebGL 初始化失败', err)
      }
    })
    if (!scenes.some(Boolean)) {
      error.value = '当前浏览器不支持 WebGL，四张图无法渲染。'
      return
    }
    ready.value = true
    applyHeights()
    drawTimeline()
    window.addEventListener('resize', onResize)
  } catch (err) {
    console.error(err)
    error.value = '加载失败：' + (err?.message || err)
  }
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', onResize)
  if (rafId) cancelAnimationFrame(rafId)
  stopPlay()
  for (const s of scenes) s?.dispose()
  scenes.length = 0
})

watch(year, () => {
  applyHeights()
  drawTimeline()
})
watch(mode, applyHeights)
watch(timeMode, () => {
  applyHeights()
  drawTimeline()
})
// 这两个也可能被 URL 直接改（分享链接），所以统一用 watcher 落到画面上
watch(scope, () => {
  if (ready.value) rebuild()
})
watch(pitch, (v) => {
  if (view) {
    view.pitch = deg2rad(v)
    schedule()
  }
})
watch(() => props.projects, () => {
  if (ready.value) applyHeights()
})
</script>

<style scoped>
/* 卡片高度 = 原来「一屏平分」的 1.5 倍，页面因此会略微滚动，换来每张图更大的可视面积 */
.fold {
  min-height: calc(100vh - 168px);
  display: flex;
  flex-direction: column;
  gap: 9px;
  width: 100%;
  max-width: 1920px;
  margin: 0 auto;
}

.fold-hd {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  flex: none;
}
.fold-title h2 {
  font-size: 20px;
  font-weight: 600;
  letter-spacing: 0.05em;
}
.fold-title p {
  font-size: 11.5px;
  color: var(--text-dim);
  line-height: 1.55;
  margin-top: 3px;
}
.fold-ctrl {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}
.fold-btn {
  font-family: inherit;
  font-size: 12px;
  color: var(--text-dim);
  background: var(--panel-2);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 5px 11px;
  cursor: pointer;
  white-space: nowrap;
}
.fold-btn:hover { color: var(--text); }
.fold-btn.on { color: var(--text); border-color: #35456a; background: var(--panel-3); }
.caret { font-size: 9px; opacity: 0.7; }

/* 俯角滑块 */
.fold-pitch {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-size: 11px;
  color: var(--text-faint);
  background: var(--panel-2);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 4px 10px;
  white-space: nowrap;
}
.fold-pitch b {
  color: var(--text);
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  min-width: 26px;
  text-align: right;
}
.fold-pitch input[type='range'] {
  -webkit-appearance: none;
  appearance: none;
  width: 92px;
  height: 3px;
  border-radius: 2px;
  background: linear-gradient(90deg, #3a4f78, #4c9aff);
  outline: none;
  cursor: pointer;
}
.fold-pitch input[type='range']::-webkit-slider-thumb {
  -webkit-appearance: none;
  appearance: none;
  width: 11px;
  height: 11px;
  border-radius: 50%;
  background: #cfe3ff;
  border: 1px solid #4c9aff;
  cursor: pointer;
}
.fold-pitch input[type='range']::-moz-range-thumb {
  width: 11px;
  height: 11px;
  border: 1px solid #4c9aff;
  border-radius: 50%;
  background: #cfe3ff;
  cursor: pointer;
}

/* ── 高级选项 ── */
.fold-adv {
  background: var(--panel);
  border: 1px solid var(--border-soft);
  border-radius: var(--radius);
  padding: 10px 13px;
  flex: none;
  max-height: 40vh;
  overflow: auto;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 24px;
}
.adv-row {
  display: flex;
  align-items: center;
  gap: 8px;
}
.adv-label {
  font-size: 11.5px;
  color: var(--text-faint);
}
.adv-hint {
  flex-basis: 100%;
  font-size: 11px;
  color: var(--text-faint);
  line-height: 1.6;
  margin: 0;
}
.adv-hint b { color: var(--text-dim); }

.seg {
  display: inline-flex;
  gap: 2px;
  background: var(--panel-2);
  border-radius: 8px;
  padding: 2px;
}
.seg button {
  font-family: inherit;
  font-size: 11.5px;
  color: var(--text-dim);
  background: transparent;
  border: 0;
  border-radius: 6px;
  padding: 4px 10px;
  cursor: pointer;
  white-space: nowrap;
  transition: all 0.15s;
}
.seg button:hover { color: var(--text); }
.seg button.on { background: var(--panel-3); color: var(--text); box-shadow: 0 1px 4px rgba(0,0,0,.3); }
.seg-sm button { padding: 3px 7px; font-size: 10.5px; }

/* ── 时间轴 ── */
.fold-time {
  background: var(--panel);
  border: 1px solid var(--border-soft);
  border-radius: var(--radius);
  padding: 7px 13px 4px;
  flex: none;
  cursor: ew-resize;
  user-select: none;
  touch-action: none;
}
.fold-time-hd {
  display: flex;
  align-items: baseline;
  gap: 13px;
  font-size: 11px;
  color: var(--text-faint);
  margin-bottom: 2px;
}
.ft-year {
  font-size: 14px;
  font-weight: 600;
  color: var(--text);
  letter-spacing: 0.04em;
  white-space: nowrap;
}
.fold-time-hd b { color: var(--text); font-weight: 600; }
.ft-play-group {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: default;
}
.ft-play {
  font-family: inherit;
  font-size: 10px;
  line-height: 1;
  color: var(--text);
  background: var(--panel-2);
  border: 1px solid var(--border);
  border-radius: 7px;
  padding: 5px 10px;
  cursor: pointer;
  min-width: 32px;
}
.ft-play:hover { border-color: #3a4a6b; }

.fold-time-canvas {
  position: relative;
  height: 46px;
}
.fold-time-canvas canvas {
  width: 100%;
  height: 100%;
  display: block;
}
.ft-cursor {
  position: absolute;
  top: 0;
  bottom: 0;
  width: 0;
  pointer-events: none;
}
.ft-cursor i {
  position: absolute;
  top: 0;
  bottom: 0;
  left: -0.5px;
  width: 1px;
  background: var(--accent);
  box-shadow: 0 0 8px rgba(76, 154, 255, 0.7);
}
.ft-cursor::after {
  content: '';
  position: absolute;
  top: -3px;
  left: -3.5px;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--accent);
}
.fold-time-axis {
  position: relative;
  height: 13px;
  font-size: 9.5px;
  color: var(--text-faint);
}
.fold-time-axis span {
  position: absolute;
  transform: translateX(-50%);
  top: 1px;
}

/* ── 四张图 ── */
.fold-grid {
  flex: none;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  /* 347px ≈ 页头 + 时间轴 + 图例 + 间距；0.75 是把「原平分高度的 1.5 倍」折算出来 */
  grid-auto-rows: clamp(320px, calc((100vh - 347px) * 0.75), 860px);
  gap: 9px;
  transition: opacity 0.3s;
}
.fold-grid.dim { opacity: 0; pointer-events: none; }

.fold-cell {
  background: var(--panel);
  border: 1px solid var(--border-soft);
  border-radius: var(--radius);
  overflow: hidden;
  display: flex;
  flex-direction: column;
  min-height: 0;
}
.fold-cell-hd {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 7px 12px 5px;
  font-size: 12.5px;
  flex: none;
}
.fold-swatch {
  width: 8px;
  height: 8px;
  border-radius: 2px;
  flex-shrink: 0;
  box-shadow: 0 0 10px currentColor;
}
.fold-unit {
  font-size: 10.5px;
  color: var(--text-faint);
}
.fold-note {
  margin-left: auto;
  font-size: 10.5px;
  color: var(--text-faint);
  white-space: nowrap;
}
.fold-note b { color: var(--text); font-weight: 600; }

.fold-canvas {
  flex: 1;
  min-height: 0;
  position: relative;
  cursor: grab;
  touch-action: none;
}
.fold-canvas:active { cursor: grabbing; }
.fold-canvas canvas {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  display: block;
}
.fold-overlay { pointer-events: none; }

.fold-ramp {
  display: inline-flex;
  gap: 1.5px;
  align-items: center;
}
.fold-ramp i {
  display: block;
  width: 7px;
  height: 7px;
  border-radius: 1px;
}

.fold-legend {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 9px;
  flex: none;
  font-size: 10.5px;
  color: var(--text-dim);
}
.fold-lg-title { color: var(--text); font-weight: 600; }
.fold-lg-sep { width: 1px; height: 10px; background: var(--border); }
.fold-lg-dist { color: #8fb6ee; }
.fold-lg-blank { display: inline-flex; align-items: center; gap: 5px; }
.fold-lg-blank i {
  width: 8px;
  height: 8px;
  border-radius: 2px;
  background: #2c3342;
  border: 1px solid #3a4356;
}

@media (max-width: 1100px) {
  .fold { height: auto; overflow: visible; }
  .fold-grid { grid-template-columns: minmax(0, 1fr); grid-auto-rows: 340px; }
  .fold-hd { flex-direction: column; align-items: flex-start; gap: 10px; }
}

.fold-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 9px;
  flex: 1;
  color: var(--text-dim);
  font-size: 13px;
}
.fold-spin {
  width: 15px;
  height: 15px;
  border: 2px solid #24314a;
  border-top-color: var(--accent);
  border-radius: 50%;
  animation: foldspin 0.8s linear infinite;
}
@keyframes foldspin { to { transform: rotate(360deg); } }

.fold-err {
  padding: 40px 0;
  color: var(--red);
  font-size: 13px;
}

.fold-tip {
  position: fixed;
  z-index: 50;
  pointer-events: none;
  min-width: 190px;
  background: rgba(10, 15, 25, 0.96);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 9px 12px;
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.5);
  backdrop-filter: blur(6px);
}
.ft-name {
  font-size: 12px;
  color: var(--text);
  font-weight: 600;
  margin-bottom: 3px;
}
.ft-val b {
  font-size: 19px;
  font-weight: 600;
  color: #cfe3ff;
}
.ft-val span {
  font-size: 10.5px;
  color: var(--text-faint);
  margin-left: 4px;
}
.ft-empty {
  font-size: 12px;
  color: var(--text-faint);
}
.ft-meta {
  font-size: 10.5px;
  color: var(--text-faint);
  margin-top: 2px;
}
</style>
