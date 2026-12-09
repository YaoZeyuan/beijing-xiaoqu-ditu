<template>
  <canvas ref="canvas" class="one-price-map" role="img" :aria-label="description" />
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import beijing from '../data/beijing.json'

const props = defineProps({
  points: { type: Array, required: true },
  pair: { type: Object, default: null },
  year: { type: Number, default: null },
  mode: { type: String, default: 'year' },
})

const MAP_BACKGROUND = '#0d332e'
const NORTH_LATITUDE = 40.2
const CENTRAL_LONGITUDE = 116.4
// Use the same local distance scale on both axes near Beijing.
const LONGITUDE_SCALE = Math.cos(NORTH_LATITUDE * Math.PI / 180)
const YEAR_MIN = 1980
const YEAR_MAX = 2020
const PRICE_MIN = 10_000
const PRICE_MAX = 160_000
const UNKNOWN_COLOR = '#89a89c'
const COLORS = ['#fff3cf', '#ffdfb4', '#ffc99a', '#ffb480', '#ffa068', '#ff8956', '#ff7448']

const districts = beijing.features.map(({ geometry, properties }) => {
  const polygons = geometry.type === 'Polygon' ? [geometry.coordinates] : geometry.coordinates
  return {
    name: properties.name.replace(/区$/, ''),
    center: project(...(properties.centroid || properties.center)),
    polygons: polygons.map(polygon => polygon.map(ring => ring.map(([lng, lat]) => project(lng, lat)))),
  }
})

const bounds = { left: Infinity, right: -Infinity, top: Infinity, bottom: -Infinity }
const outline = new Path2D()

for (const district of districts) {
  for (const polygon of district.polygons) {
    for (const ring of polygon) {
      if (!ring.length) continue
      outline.moveTo(...ring[0])
      for (const [x, y] of ring) {
        outline.lineTo(x, y)
        bounds.left = Math.min(bounds.left, x)
        bounds.right = Math.max(bounds.right, x)
        bounds.top = Math.min(bounds.top, y)
        bounds.bottom = Math.max(bounds.bottom, y)
      }
      outline.closePath()
    }
  }
}

const canvas = ref(null)
const description = computed(() => {
  const time = props.year === null ? '所有年代' : `截至 ${props.year} 年`
  const measure = props.mode === 'price' ? '房价' : '建成年代'
  return `${time}北京市小区地图，按${measure}着色。同价对照的小区以圆环标记。`
})
let observer
let frame = 0

function project(lng, lat) {
  return [(lng - CENTRAL_LONGITUDE) * LONGITUDE_SCALE, NORTH_LATITUDE - lat]
}

function drawGrid(ctx, width, height, scale, originX, originY) {
  ctx.strokeStyle = 'rgba(185, 217, 188, 0.15)'
  ctx.fillStyle = '#99b6a5'
  ctx.lineWidth = 0.5
  ctx.font = '9px ui-monospace, monospace'
  ctx.textAlign = 'start'
  ctx.textBaseline = 'alphabetic'
  const inset = 14

  for (const lng of [115.5, 116, 116.5, 117, 117.5]) {
    const [geoX] = project(lng, NORTH_LATITUDE)
    const x = originX + geoX * scale
    if (x < 32 || x > width - 35) continue
    ctx.beginPath()
    ctx.moveTo(x, inset + 10)
    ctx.lineTo(x, height - inset)
    ctx.stroke()
    ctx.fillText(`${lng}°`, x + 3, inset + 2)
  }
  for (const lat of [39.5, 40, 40.5, 41]) {
    const [, geoY] = project(CENTRAL_LONGITUDE, lat)
    const y = originY + geoY * scale
    if (y < 30 || y > height - 14) continue
    ctx.beginPath()
    ctx.moveTo(inset + 12, y)
    ctx.lineTo(width - inset, y)
    ctx.stroke()
    ctx.fillText(`${lat}°`, inset, y - 3)
  }

  const northX = width - 22
  ctx.textAlign = 'center'
  ctx.fillStyle = '#d7e6ce'
  ctx.fillText('N', northX, 31)
  ctx.beginPath()
  ctx.moveTo(northX, 36)
  ctx.lineTo(northX - 3, 45)
  ctx.lineTo(northX, 43)
  ctx.lineTo(northX + 3, 45)
  ctx.closePath()
  ctx.fill()
  ctx.textAlign = 'start'
}

function drawDistricts(ctx, scale, originX, originY) {
  ctx.save()
  ctx.fillStyle = '#164138'
  ctx.strokeStyle = 'rgba(183, 211, 177, 0.5)'
  ctx.translate(originX, originY)
  ctx.scale(scale, scale)
  ctx.lineWidth = 0.75 / scale
  ctx.fill(outline, 'evenodd')
  ctx.stroke(outline)
  ctx.restore()
}

function visibleInYear(year) {
  return props.year === null || (Number.isFinite(year) && year > 0 && year <= props.year)
}

function pointColor(price, year) {
  const value = props.mode === 'price' ? price : year
  if (!Number.isFinite(value) || value <= 0) return UNKNOWN_COLOR
  const position = props.mode === 'price'
    ? Math.log(value / PRICE_MIN) / Math.log(PRICE_MAX / PRICE_MIN)
    : (value - YEAR_MIN) / (YEAR_MAX - YEAR_MIN)
  const index = Math.round(Math.min(1, Math.max(0, position)) * (COLORS.length - 1))
  return COLORS[index]
}

function locate(lng, lat, scale, originX, originY) {
  if (!Number.isFinite(lng) || !Number.isFinite(lat)) return null
  const [x, y] = project(lng, lat)
  if (x < bounds.left || x > bounds.right || y < bounds.top || y > bounds.bottom) return null
  return [originX + x * scale, originY + y * scale]
}

function drawPoints(ctx, width, scale, originX, originY) {
  const radius = width < 480 ? 1 : 1.45
  const buckets = new Map()
  for (const [, price, year, lng, lat] of props.points) {
    if (!visibleInYear(year)) continue
    const location = locate(lng, lat, scale, originX, originY)
    if (!location) continue
    const color = pointColor(price, year)
    if (!buckets.has(color)) buckets.set(color, [])
    buckets.get(color).push(location)
  }
  ctx.globalAlpha = 0.75
  for (const [color, points] of buckets) {
    ctx.beginPath()
    for (const [x, y] of points) {
      ctx.moveTo(x + radius, y)
      ctx.arc(x, y, radius, 0, Math.PI * 2)
    }
    ctx.fillStyle = color
    ctx.fill()
  }
  ctx.globalAlpha = 1
}

function drawDistrictNames(ctx, width, scale, originX, originY) {
  ctx.font = `${width < 480 ? 10 : 12}px system-ui, sans-serif`
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.strokeStyle = MAP_BACKGROUND
  ctx.lineWidth = 2.5
  ctx.lineJoin = 'round'
  ctx.fillStyle = '#c0d4b8'
  const labelCenters = []
  for (const { name, center: [x, y] } of districts) {
    if (width < 480 && ['东城', '西城', '石景山'].includes(name)) continue
    const left = originX + x * scale
    const top = originY + y * scale
    if (labelCenters.some(([cx, cy]) => Math.abs(left - cx) < 32 && Math.abs(top - cy) < 12)) continue
    ctx.strokeText(name, left, top)
    ctx.fillText(name, left, top)
    labelCenters.push([left, top])
  }
  ctx.textAlign = 'start'
  ctx.textBaseline = 'alphabetic'
}

function drawPair(ctx, scale, originX, originY) {
  if (!props.pair) return
  const markers = [
    { site: props.pair.a, color: COLORS.at(-1), label: 'A' },
    { site: props.pair.b, color: COLORS[0], label: 'B' },
  ]
    .map(marker => ({
      ...marker,
      point: marker.site && visibleInYear(marker.site.year)
        ? locate(marker.site.lng, marker.site.lat, scale, originX, originY)
        : null,
    }))
    .filter(marker => marker.point)

  if (markers.length === 2) {
    ctx.beginPath()
    ctx.moveTo(...markers[0].point)
    ctx.lineTo(...markers[1].point)
    ctx.strokeStyle = 'rgba(255, 235, 198, 0.75)'
    ctx.lineWidth = 1
    ctx.setLineDash([3, 4])
    ctx.stroke()
    ctx.setLineDash([])
  }

  ctx.font = 'bold 11px ui-monospace, monospace'
  ctx.textBaseline = 'middle'
  for (const { color, label, point: [x, y] } of markers) {
    ctx.beginPath()
    ctx.arc(x, y, 7, 0, Math.PI * 2)
    ctx.fillStyle = MAP_BACKGROUND
    ctx.fill()
    ctx.lineWidth = 1.25
    ctx.strokeStyle = color
    ctx.stroke()
    ctx.beginPath()
    ctx.arc(x, y, 2.6, 0, Math.PI * 2)
    ctx.fillStyle = color
    ctx.fill()
    const labelX = label === 'A' ? x + 10 : x - 10
    ctx.textAlign = label === 'A' ? 'start' : 'end'
    ctx.strokeStyle = MAP_BACKGROUND
    ctx.lineWidth = 3
    ctx.strokeText(label, labelX, y)
    ctx.fillText(label, labelX, y)
  }
}

function draw() {
  const element = canvas.value
  if (!element) return
  const { clientWidth: width, clientHeight: height } = element
  if (!width || !height) return
  const ratio = Math.min(window.devicePixelRatio || 1, 2)
  const pixelWidth = Math.round(width * ratio)
  const pixelHeight = Math.round(height * ratio)
  if (element.width !== pixelWidth) element.width = pixelWidth
  if (element.height !== pixelHeight) element.height = pixelHeight
  const ctx = element.getContext('2d')
  if (!ctx) return
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0)
  ctx.fillStyle = MAP_BACKGROUND
  ctx.fillRect(0, 0, width, height)

  const scale = Math.min((width - 40) / (bounds.right - bounds.left), (height - 40) / (bounds.bottom - bounds.top))
  const originX = width / 2 - (bounds.left + bounds.right) * scale / 2
  const originY = height / 2 - (bounds.top + bounds.bottom) * scale / 2
  drawGrid(ctx, width, height, scale, originX, originY)
  drawDistricts(ctx, scale, originX, originY)
  drawPoints(ctx, width, scale, originX, originY)
  drawDistrictNames(ctx, width, scale, originX, originY)
  drawPair(ctx, scale, originX, originY)
}

function requestDraw() {
  if (frame) return
  frame = window.requestAnimationFrame(() => {
    frame = 0
    draw()
  })
}

watch(() => [props.points, props.pair, props.year, props.mode], requestDraw)

onMounted(() => {
  observer = new ResizeObserver(requestDraw)
  observer.observe(canvas.value)
  requestDraw()
})

onUnmounted(() => {
  observer?.disconnect()
  if (frame) window.cancelAnimationFrame(frame)
})
</script>

<style scoped>
.one-price-map {
  display: block;
  width: 100%;
  height: 100%;
  background: #0d332e;
}
</style>
