/**
 * 取景校验：用和渲染层完全相同的相机数学，离线算出所有柱体落在画面的什么位置。
 * 如果 NDC 超出 [-1,1]，说明默认视角是空的或偏出画面。
 * 用法：node task_plan/任务1-北京折叠/check_view.mjs
 */
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const WEB = path.resolve(HERE, '../../web')
const imp = (p) => import('file://' + path.join(WEB, p).replace(/\\/g, '/'))

const { buildCityGeo, matchPolysToData, DISTRICTS } = await imp('src/utils/foldGeo.js')
const { buildMetric, METRICS } = await imp('src/utils/foldAgg.js')
const { makeView, basisOf, projectToNdc, HEIGHT_M_PER_UNIT } = await imp('src/utils/foldScene.js')

const pj = JSON.parse(fs.readFileSync(path.join(WEB, 'public/data/projects.json'), 'utf8'))
const geos = {}
for (const d of DISTRICTS) geos[d] = JSON.parse(fs.readFileSync(path.join(WEB, 'public/data/streets', d + '.json'), 'utf8'))

const { polys, bbox } = buildCityGeo(geos)
const view = makeView(bbox)

// 田字格 2×2：1680 宽屏时单块约 800×420
const PANELS = [
  { name: '宽屏单块', w: 800, h: 420 },
  { name: '窄屏单块', w: 560, h: 400 },
]

for (const panel of PANELS) {
  const b = basisOf(view, panel.h / panel.w)
  console.log(`\n== ${panel.name} ${panel.w}×${panel.h}（aspect ${(panel.h / panel.w).toFixed(2)}）`)
  for (const metric of METRICS) {
    const m = buildMetric(pj.projects, metric.key, 'weighted')
    const match = matchPolysToData(polys, new Set(m.values.keys()))
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity
    let count = 0
    for (const p of polys) {
      const dk = match.get(p.gkey)
      if (!dk) continue
      const item = m.values.get(dk)
      if (!item) continue
      count++
      const top = item.height * HEIGHT_M_PER_UNIT
      for (const [x, y] of p.ring) {
        for (const z of [0, top]) {
          const [nx, ny] = projectToNdc([x, y, z], b)
          if (nx < minX) minX = nx
          if (nx > maxX) maxX = nx
          if (ny < minY) minY = ny
          if (ny > maxY) maxY = ny
        }
      }
    }
    const inside = minX >= -1 && maxX <= 1 && minY >= -1 && maxY <= 1
    console.log(
      `  ${metric.label}: ${count} 根柱 · NDC x[${minX.toFixed(2)}, ${maxX.toFixed(2)}] y[${minY.toFixed(2)}, ${maxY.toFixed(2)}] ` +
      `${inside ? '全部在画面内' : '有部分出界'} · 占据画面 ${(((Math.min(maxX, 1) - Math.max(minX, -1)) / 2) * 100).toFixed(0)}% 宽 / ${(((Math.min(maxY, 1) - Math.max(minY, -1)) / 2) * 100).toFixed(0)}% 高`
    )
  }
}

// 高度是否肉眼可分：取几个真实街道，报它在屏幕上的像素高度差
const b = basisOf(view, 380 / 620)
const m = buildMetric(pj.projects, 'fee', 'weighted')
const sample = [...m.values.values()].sort((a, b2) => b2.height - a.height)
for (const item of [...sample.slice(0, 2), ...sample.slice(Math.floor(sample.length / 2), Math.floor(sample.length / 2) + 1), ...sample.slice(-1)]) {
  const st = item.st
  const poly = polys.find((p) => matchPolysToData(polys, new Set(m.values.keys())).get(p.gkey) === st.district + '|' + st.street)
  if (!poly) continue
  const base = projectToNdc([poly.cx, poly.cy, 0], b)
  const top = projectToNdc([poly.cx, poly.cy, item.height * HEIGHT_M_PER_UNIT], b)
  const px = Math.abs(top[1] - base[1]) * 0.5 * 380
  console.log(`  ${st.street}: 值 ${item.value.toFixed(2)} 高度 ${item.height.toFixed(0)} 格 → 屏幕上约 ${px.toFixed(1)}px`)
}
