/**
 * 北京折叠 · 几何层
 *
 * 把 16 个区的街道边界拼成一张全市图，投影成米，抽稀，三角化，
 * 再和「区|街道」聚合结果对齐。全部是纯函数，不碰 DOM。
 */

/** 投影原点：北京城区西南角附近，结果单位是米 */
const ORIGIN = { lng: 116.2, lat: 39.8 }
const M_PER_DEG_LAT = 111320
const M_PER_DEG_LNG = 111320 * Math.cos((39.9 * Math.PI) / 180) // ≈ 85400

export const DISTRICTS = [
  '东城区', '西城区', '朝阳区', '丰台区', '石景山区', '海淀区',
  '门头沟区', '房山区', '通州区', '顺义区', '昌平区', '大兴区',
  '怀柔区', '平谷区', '密云区', '延庆区',
]

/** 边界数据集里的写法与小区数据的写法不一致时手工搭桥：数据写法 → 边界写法 */
const ALIAS = {
  '平谷区|平谷镇': '渔阳镇',
  '丰台区|宛平街道': '宛平城镇',
}

/** 反向索引：边界写法 → 数据写法 */
const ALIAS_REVERSE = {}
for (const [dataKey, boundaryName] of Object.entries(ALIAS)) {
  const district = dataKey.slice(0, dataKey.indexOf('|'))
  ALIAS_REVERSE[district + '|' + boundaryName] = dataKey
}

const SUFFIX = /(街道|地区|镇|乡)$/

export function coreOf(s) {
  return (s || '').trim().replace(SUFFIX, '')
}

export function project(lngLat) {
  return [
    (lngLat[0] - ORIGIN.lng) * M_PER_DEG_LNG,
    (lngLat[1] - ORIGIN.lat) * M_PER_DEG_LAT,
  ]
}

/** 环的面积，用来判断绕向（>0 逆时针） */
function signedArea(ring) {
  let a = 0
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    a += ring[j][0] * ring[i][1] - ring[i][0] * ring[j][1]
  }
  return a / 2
}

/** Douglas–Peucker 抽稀，tolerance 单位米 */
export function simplify(ring, tolerance) {
  if (ring.length <= 4) return ring
  const keep = new Uint8Array(ring.length)
  keep[0] = 1
  keep[ring.length - 1] = 1
  const stack = [[0, ring.length - 1]]
  const tol2 = tolerance * tolerance
  while (stack.length) {
    const [a, b] = stack.pop()
    if (b - a < 2) continue
    const [ax, ay] = ring[a]
    const [bx, by] = ring[b]
    const dx = bx - ax
    const dy = by - ay
    const len2 = dx * dx + dy * dy
    let far = -1
    let farD = tol2
    for (let i = a + 1; i < b; i++) {
      const [px, py] = ring[i]
      let d2
      if (len2 === 0) {
        const ex = px - ax
        const ey = py - ay
        d2 = ex * ex + ey * ey
      } else {
        const t = ((px - ax) * dx + (py - ay) * dy) / len2
        const cx = ax + t * dx
        const cy = ay + t * dy
        const ex = px - cx
        const ey = py - cy
        d2 = ex * ex + ey * ey
      }
      if (d2 > farD) { farD = d2; far = i }
    }
    if (far > 0) {
      keep[far] = 1
      stack.push([a, far], [far, b])
    }
  }
  const out = []
  for (let i = 0; i < ring.length; i++) if (keep[i]) out.push(ring[i])
  return out
}

/** 点在三角形内（含边界） */
function pointInTri(px, py, a, b, c) {
  const d1 = (px - b[0]) * (a[1] - b[1]) - (a[0] - b[0]) * (py - b[1])
  const d2 = (px - c[0]) * (b[1] - c[1]) - (b[0] - c[0]) * (py - c[1])
  const d3 = (px - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (py - a[1])
  const hasNeg = d1 < 0 || d2 < 0 || d3 < 0
  const hasPos = d1 > 0 || d2 > 0 || d3 > 0
  return !(hasNeg && hasPos)
}

/**
 * 耳切法三角化一个简单多边形（外环逆时针）。
 * 返回顶点下标三元组数组；失败时退回以质心为中心的扇形，保证一定有面。
 */
export function triangulate(ring) {
  const n = ring.length
  if (n < 3) return []
  const idx = []
  for (let i = 0; i < n; i++) idx.push(i)
  const tris = []
  let guard = 0
  while (idx.length > 3 && guard++ < n * 4) {
    let clipped = false
    for (let i = 0; i < idx.length; i++) {
      const i0 = idx[(i - 1 + idx.length) % idx.length]
      const i1 = idx[i]
      const i2 = idx[(i + 1) % idx.length]
      const a = ring[i0], b = ring[i1], c = ring[i2]
      const cross = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
      if (cross <= 0) continue // 凹点或共线
      let inside = false
      for (const j of idx) {
        if (j === i0 || j === i1 || j === i2) continue
        if (pointInTri(ring[j][0], ring[j][1], a, b, c)) { inside = true; break }
      }
      if (inside) continue
      tris.push(i0, i1, i2)
      idx.splice(i, 1)
      clipped = true
      break
    }
    if (!clipped) break
  }
  if (idx.length === 3) tris.push(idx[0], idx[1], idx[2])
  if (tris.length >= 3) return tris

  // 兜底：质心扇形
  let cx = 0, cy = 0
  for (const [x, y] of ring) { cx += x; cy += y }
  cx /= n; cy /= n
  ring.push([cx, cy])
  const ci = n
  const out = []
  for (let i = 0; i < n; i++) out.push(ci, i, (i + 1) % n)
  ring.pop()
  return out
}

/** 抽稀后单环的最大点数，控制三角形总量 */
const MAX_POINTS = 48

function decimate(ring) {
  let pts = simplify(ring, 260) // 260 米容差：街道级轮廓完全够用
  if (pts.length > MAX_POINTS) {
    const step = pts.length / MAX_POINTS
    const out = []
    for (let i = 0; i < MAX_POINTS; i++) out.push(pts[Math.floor(i * step)])
    pts = out
  }
  return pts
}

/**
 * 拼出全市街道面。
 * 返回 { polys, bbox }，polys[i] = { key, district, name, ring, cx, cy, area }, ring 为米坐标（逆时针）
 */
export function buildCityGeo(districtFeatures) {
  const polys = []
  for (const d of DISTRICTS) {
    const geo = districtFeatures[d]
    if (!geo) continue
    for (const f of geo.features) {
      const name = String(f.properties.name || '').trim()
      const geom = f.geometry
      if (!geom) continue
      const polygons = geom.type === 'Polygon' ? [geom.coordinates] : geom.coordinates
      for (const polyRings of polygons) {
        const outer = polyRings[0]
        if (!outer || outer.length < 3) continue
        let ring = decimate(outer.map(project))
        if (ring.length < 3) continue
        if (signedArea(ring) < 0) ring = ring.slice().reverse()
        // 去掉首尾重复点
        if (ring.length > 1) {
          const a = ring[0], b = ring[ring.length - 1]
          if (a[0] === b[0] && a[1] === b[1]) ring = ring.slice(0, -1)
        }
        let cx = 0, cy = 0
        for (const [x, y] of ring) { cx += x; cy += y }
        cx /= ring.length
        cy /= ring.length
        polys.push({
          // 一个街道可能由多块不相连的面组成（MultiPolygon），每块单独成柱、单独画
          key: `${d}|${name}#${polys.length}`,
          gkey: d + '|' + name,
          district: d,
          name,
          ring,
          cx,
          cy,
          area: Math.abs(signedArea(ring)),
        })
      }
    }
  }
  const bbox = { minX: Infinity, minY: Infinity, maxX: -Infinity, maxY: -Infinity }
  for (const p of polys) {
    for (const [x, y] of p.ring) {
      if (x < bbox.minX) bbox.minX = x
      if (y < bbox.minY) bbox.minY = y
      if (x > bbox.maxX) bbox.maxX = x
      if (y > bbox.maxY) bbox.maxY = y
    }
  }
  return { polys, bbox }
}

/**
 * 给每个街道（按「区|街道名」分组，多块面共用同一个结果）找到聚合数据键。
 * 顺序：精确 → 手工别名 → 去后缀且候选唯一。
 * 返回 Map<gkey, 数据键 或 null>
 */
export function matchPolysToData(polys, dataKeys) {
  const out = new Map()
  // 同名多块面只算一次
  const names = new Map() // district -> Set<name>
  for (const p of polys) {
    if (!names.has(p.district)) names.set(p.district, new Set())
    names.get(p.district).add(p.name)
  }

  const used = new Set()
  for (const [district, nameSet] of names) {
    const list = [...nameSet]
    for (const name of list) {
      const gkey = district + '|' + name
      if (dataKeys.has(gkey) && !used.has(gkey)) {
        out.set(gkey, gkey)
        used.add(gkey)
        continue
      }
      const alias = ALIAS[gkey] || ALIAS_REVERSE[gkey]
      if (alias) {
        const aliasKey = alias.includes('|') ? alias : district + '|' + alias
        if (dataKeys.has(aliasKey) && !used.has(aliasKey)) {
          out.set(gkey, aliasKey)
          used.add(aliasKey)
        }
      }
    }
    // 第二轮：去后缀后唯一匹配（边界侧与数据侧完全同名的不参与，已在第一轮处理）
    const byCore = new Map()
    for (const name of list) {
      const c = coreOf(name)
      if (!byCore.has(c)) byCore.set(c, [])
      byCore.get(c).push(name)
    }
    for (const name of list) {
      const gkey = district + '|' + name
      if (out.has(gkey)) continue
      const c = coreOf(name)
      if ((byCore.get(c) || []).length !== 1) continue // 同核心名有多个面，不猜
      const candidates = []
      for (const k of dataKeys) {
        if (!k.startsWith(district + '|')) continue
        if (coreOf(k.slice(district.length + 1)) === c) candidates.push(k)
      }
      if (candidates.length === 1 && !used.has(candidates[0])) {
        out.set(gkey, candidates[0])
        used.add(candidates[0])
      }
    }
  }

  for (const p of polys) if (!out.has(p.gkey)) out.set(p.gkey, null)
  return out
}
