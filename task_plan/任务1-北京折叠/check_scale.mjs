/**
 * 挑高度倍数与默认缩放：在 620×380 的单块画布上，
 * 算出「最高那根柱子」和「中位街道」在屏幕上分别升起多少像素。
 * 目标：最高 90–140px（占面板 1/4 ~ 1/3），中位 20–35px，肉眼能分辨三张图。
 */
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const WEB = path.resolve(HERE, '../../web')
const imp = (p) => import('file://' + path.join(WEB, p).replace(/\\/g, '/'))

const { buildCityGeo, matchPolysToData, DISTRICTS } = await imp('src/utils/foldGeo.js')
const { buildMetric, METRICS } = await imp('src/utils/foldAgg.js')
const { makeView, basisOf, projectToNdc } = await imp('src/utils/foldScene.js')

const pj = JSON.parse(fs.readFileSync(path.join(WEB, 'public/data/projects.json'), 'utf8'))
const geos = {}
for (const d of DISTRICTS) geos[d] = JSON.parse(fs.readFileSync(path.join(WEB, 'public/data/streets', d + '.json'), 'utf8'))
const { polys, bbox } = buildCityGeo(geos)

const PW = 620, PH = 380

for (const scale of [45, 80, 120, 160]) {
  for (const zoom of [1, 1.4]) {
    const view = makeView(bbox)
    view.zoom = zoom
    const b = basisOf(view, PH / PW)
    const pxPerMetre = (0.5 * PH) / b.halfH
    const rows = []
    for (const metric of METRICS) {
      const m = buildMetric(pj.projects, metric.key, 'weighted')
      const heights = [...m.values.values()].map((v) => v.height * scale * pxPerMetre)
      heights.sort((a, b2) => a - b2)
      rows.push(`${metric.label} 最高 ${heights.at(-1).toFixed(0)}px 中位 ${heights[Math.floor(heights.length / 2)].toFixed(0)}px`)
    }
    console.log(`倍数 ${String(scale).padStart(3)}m/格 · 缩放 ${zoom}  →  ${rows.join(' | ')}`)
  }
}

// 城市轮廓（贴地）在每个缩放下的占屏情况，确认放大后不会只剩一角
for (const zoom of [1, 1.2, 1.4, 1.8]) {
  const view = makeView(bbox)
  view.zoom = zoom
  const b = basisOf(view, PH / PW)
  let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity
  for (const p of polys) for (const [x, y] of p.ring) {
    const [nx, ny] = projectToNdc([x, y, 0], b)
    minX = Math.min(minX, nx); maxX = Math.max(maxX, nx)
    minY = Math.min(minY, ny); maxY = Math.max(maxY, ny)
  }
  console.log(`缩放 ${zoom}: 城市轮廓 NDC x[${minX.toFixed(2)}, ${maxX.toFixed(2)}] y[${minY.toFixed(2)}, ${maxY.toFixed(2)}]（±1 之外即出画）`)
}
