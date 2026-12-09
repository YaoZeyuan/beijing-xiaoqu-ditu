/**
 * 离线校验「北京折叠」的数据层：不启动浏览器，直接跑聚合 + 匹配 + 高度归一化。
 * 用法：node task_plan/任务1-北京折叠/check_fold.mjs
 */
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const ROOT = path.resolve(HERE, '../..')
const WEB = path.join(ROOT, 'web')

const { buildCityGeo, matchPolysToData, DISTRICTS } = await import(
  'file://' + path.join(WEB, 'src/utils/foldGeo.js').replace(/\\/g, '/')
)
const { buildMetric, METRICS, aggregateStreets, cityAverage } = await import(
  'file://' + path.join(WEB, 'src/utils/foldAgg.js').replace(/\\/g, '/')
)

const pj = JSON.parse(fs.readFileSync(path.join(WEB, 'public/data/projects.json'), 'utf8'))
const projects = pj.projects

const districtFeatures = {}
for (const d of DISTRICTS) {
  const p = path.join(WEB, 'public/data/streets', d + '.json')
  districtFeatures[d] = JSON.parse(fs.readFileSync(p, 'utf8'))
}

const t0 = Date.now()
const { polys, bbox } = buildCityGeo(districtFeatures)
const buildMs = Date.now() - t0
console.log(`面数 ${polys.length}，抽稀后顶点 ${polys.reduce((a, p) => a + p.ring.length, 0)}，构建 ${buildMs}ms`)
console.log(`bbox 宽 ${((bbox.maxX - bbox.minX) / 1000).toFixed(1)}km 高 ${((bbox.maxY - bbox.minY) / 1000).toFixed(1)}km`)

for (const metric of METRICS) {
  const m = buildMetric(projects, metric.key, 'weighted')
  const match = matchPolysToData(polys, new Set(m.values.keys()))
  const matchedGroups = [...match.values()].filter(Boolean).length
  const matchedParts = polys.filter((p) => match.get(p.gkey)).length
  const heights = [...m.values.values()].map((v) => v.height)
  heights.sort((a, b) => a - b)
  const atCap = heights.filter((h) => h >= 319.9).length
  const atFloor = heights.filter((h) => h <= 4.1).length
  console.log(
    `\n[${metric.label}] 有值街道 ${m.count}，街道面匹配 ${matchedGroups}/${new Set(polys.map((p) => p.gkey)).size} 组（${matchedParts}/${polys.length} 块），` +
    `p25=${m.p25?.toFixed(2)} p75=${m.p75?.toFixed(2)}，` +
    `高度 min=${heights[0]?.toFixed(1)} med=${heights[Math.floor(heights.length / 2)]?.toFixed(1)} max=${heights.at(-1)?.toFixed(1)}，` +
    `触顶 ${atCap} / 触底 ${atFloor}`
  )
  console.log(`  全市户数加权均值 ${cityAverage(projects, metric.key)?.toFixed(2)}`)
  const top = [...m.values.values()].sort((a, b) => b.height - a.height).slice(0, 5)
  console.log('  最高的 5 个街道：' + top.map((x) => `${x.st.district}${x.st.street} ${x.value.toFixed(2)}(h=${x.height.toFixed(0)})`).join(' · '))
  const bot = [...m.values.values()].sort((a, b) => a.height - b.height).slice(0, 3)
  console.log('  最低的 3 个街道：' + bot.map((x) => `${x.st.district}${x.st.street} ${x.value.toFixed(2)}(h=${x.height.toFixed(0)})`).join(' · '))

  const simple = buildMetric(projects, metric.key, 'simple')
  let maxDiff = 0, maxName = ''
  for (const [k, v] of m.values) {
    const s = simple.values.get(k)
    if (!s) continue
    const d = Math.abs(v.value - s.value) / Math.max(1e-9, s.value)
    if (d > maxDiff) { maxDiff = d; maxName = v.st.street }
  }
  console.log(`  加权 vs 简单平均 最大差 ${(maxDiff * 100).toFixed(0)}%（${maxName}）`)
}

// 没有数据的街道
const m = buildMetric(projects, 'fee', 'weighted')
const match = matchPolysToData(polys, new Set(m.values.keys()))
const allG = new Set(polys.map((p) => p.gkey))
const noData = [...allG].filter((g) => !match.get(g))
console.log(`\n边界面里没有数据的街道 ${noData.length} 个：` + noData.slice(0, 12).join('、'))
const drawn = new Set([...match.values()].filter(Boolean))
console.log('数据里有但画不出面的街道 ' + [...m.values.keys()].filter((k) => !drawn.has(k)).length + ' 个：' + [...m.values.keys()].filter((k) => !drawn.has(k)).join('、'))
