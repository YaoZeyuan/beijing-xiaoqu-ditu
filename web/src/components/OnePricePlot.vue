<template>
  <figure class="plot">
    <figcaption>
      <span>{{ isScatter ? '历史参考均价（万元/㎡）' : '小区数' }}</span>
      <span v-if="hovered" class="reading">{{ hovered }}</span>
      <span v-else class="reading">{{ isScatter ? '同价档 ' + fee.toFixed(2) + ' 元' : '中位数 ' + summary.feeMedian.toFixed(2) + ' 元' }}</span>
    </figcaption>
    <div class="plot-body">
      <div v-for="tick in 6" :key="tick" class="grid-line" :style="{ bottom: (tick - 1) * 20 + '%' }">
        <span>{{ (tick - 1) * yStep }}</span>
      </div>
      <canvas ref="surface" role="img" :aria-label="accessibleLabel"
        @pointermove="inspect" @pointerdown="inspect" @pointerleave="hovered = ''" />
      <div class="x-axis">
        <span v-for="tick in 5" :key="tick">{{ (tick - 1) * xMax / 4 }}</span>
      </div>
    </div>
    <div class="x-unit">物业费（元/㎡·月）</div>
  </figure>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = defineProps({
  data: { type: Object, required: true },
  fee: { type: Number, required: true },
  kind: { type: String, required: true },
})
const surface = ref(null)
const hovered = ref('')
const summary = props.data.summary
const bins = props.data.histogram
const xMax = bins[bins.length - 1].high
const isScatter = props.kind === 'scatter'
const yStep = isScatter
  ? Math.ceil(Math.max(...props.data.points.map(point => point[1])) / 50000)
  : Math.ceil(Math.max(...bins.map(bin => bin.count)) / 500) * 100
const accessibleLabel = computed(() => isScatter
  ? `${summary.priceSampleCount} 个小区的物业费与历史参考均价，相关系数 ${summary.correlation.toFixed(2)}，高亮 ${props.fee.toFixed(2)} 元同价档`
  : `${summary.feeSampleCount} 个小区的物业费直方图，中位数 ${summary.feeMedian} 元每平方米每月`)
let observer

function draw() {
  const canvas = surface.value
  const { width, height } = canvas.getBoundingClientRect()
  if (!width || !height) return
  const scale = Math.min(2, window.devicePixelRatio || 1)
  canvas.width = Math.round(width * scale)
  canvas.height = Math.round(height * scale)
  const ctx = canvas.getContext('2d')
  ctx.scale(scale, scale)
  const selected = isScatter ? props.fee : summary.feeMedian
  const x = cost => width * cost / xMax
  const y = price => height * (1 - price / (5 * yStep))

  if (isScatter) {
    for (const active of [false, true]) {
      ctx.fillStyle = active ? '#d64f2e' : '#134b404b'
      for (const [cost, price] of props.data.points) {
        if ((cost === selected) !== active) continue
        ctx.beginPath()
        ctx.arc(x(cost), y(price / 10000), active ? 2.6 : 1.65, 0, Math.PI * 2)
        ctx.fill()
      }
    }
  } else {
    for (const { low, high, count } of bins) {
      if (!count) continue
      ctx.fillStyle = low <= selected && selected < high ? '#e06842' : '#286251'
      ctx.fillRect(x(low) + 1, Math.min(height - 1, y(count)), x(high - low) - 2, Math.max(1, height - y(count)))
    }
  }
  ctx.strokeStyle = '#cc472d'
  ctx.setLineDash([3, 3])
  ctx.beginPath()
  ctx.moveTo(x(selected), 0)
  ctx.lineTo(x(selected), height)
  ctx.stroke()
}

function inspect(event) {
  const { left, top, width, height } = surface.value.getBoundingClientRect()
  const x = event.clientX - left
  const y = event.clientY - top
  if (!isScatter) {
    const bin = bins[Math.floor(x / width * bins.length)]
    hovered.value = bin ? `${bin.low}–${bin.high} 元 · ${bin.count} 个` : ''
    return
  }
  let distance = 14 ** 2
  let label = ''
  for (const [fee, price] of props.data.points) {
    const dx = x - width * fee / xMax
    const dy = y - height * (1 - price / (50000 * yStep))
    const squared = dx * dx + dy * dy
    if (squared < distance) {
      distance = squared
      label = `${fee.toFixed(2)} 元 · ${(price / 10000).toFixed(2)} 万`
    }
  }
  hovered.value = label
}

onMounted(() => {
  observer = new ResizeObserver(draw)
  observer.observe(surface.value)
})
watch(() => props.fee, draw)
onBeforeUnmount(() => observer.disconnect())
</script>

<style scoped>
.plot { font-size: 13px; min-width: 0; }
figcaption {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: baseline;
  gap: 8px;
  margin-bottom: 26px;
}
.reading { color: var(--rust); font-weight: 600; }
.plot-body { height: var(--chart-height, clamp(230px, 25vw, 360px)); margin: 0 9px 33px 34px; position: relative; }
canvas { position: absolute; width: 100%; height: 100%; inset: 0; }
.grid-line { position: absolute; width: 100%; height: 1px; background: var(--rule); }
.grid-line:first-child { background: var(--pine); }
.grid-line span { position: absolute; right: calc(100% + 8px); transform: translateY(-50%); }
.x-axis { position: absolute; top: calc(100% + 7px); width: 100%; display: flex; justify-content: space-between; }
.x-axis span { width: 0; display: flex; justify-content: center; }
.grid-line span, .x-axis { font: 12px var(--mono); color: var(--muted); }
.x-unit { text-align: right; }
@media (max-width: 680px) { .plot { font-size: 11px; } }
</style>
