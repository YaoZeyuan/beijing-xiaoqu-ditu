/**
 * 北京折叠 · 街道级聚合与高度归一化
 *
 * 口径（逐条对应任务描述与我方确认）：
 *   · 空间单位：街道，用「区|街道」复合键，避免八里庄 / 台湖跨区重名
 *   · 户数是必需的：没有户数的小区不进入任何一项的加权
 *   · 物业费：一个小区多档时取最高档（feeMax），不再二次过滤
 *   · 房价：链家挂牌参考均价，一个小区一个值
 *   · 建成年代：年份，越早越高 → 计算时转成 (YEAR_REF - 年份)，使「大 = 老」
 *   · 加权：Σ(值 × 户数) ÷ Σ户数；同一小区（hhKey 相同）只算一次权重
 *   · 「简单平均」开关用的是同一批小区，只把权重换成 1，这样两个数只差在加权方式
 *   · 高度：25% ~ 75% 分位映射到 25 ~ 125，区间外按同斜率线性延伸，兜底夹在 [2, 400]
 */

export const YEAR_REF = 2027

/**
 * 顺序即田字格的填充顺序（行优先）：
 *   户数   房价
 *   建成年代 物业费
 */
export const METRICS = [
  {
    key: 'hh',
    label: '户数',
    unit: '户',
    note: '街道内小区户数合计 · 不涉及加权',
    color: '#8b74e8',
    rgb: [0.545, 0.455, 0.91],
    // 6 级色阶，从浅到深：越高越深。浅端压到中等明度，太亮会在深色界面里糊成白斑
    ramp: ['#c0b3ee', '#a795e6', '#8b74e8', '#6f57cc', '#523fa6', '#372a78'],
  },
  {
    key: 'price',
    label: '房价',
    unit: '元/㎡',
    note: '挂牌参考价（2018/2019 快照）· 户数加权',
    color: '#4f8fe0',
    rgb: [0.31, 0.561, 0.878],
    ramp: ['#a9c8f2', '#84b0ea', '#5c95e0', '#3d78c8', '#275ea4', '#17467a'],
  },
  {
    key: 'year',
    label: '建成年代',
    unit: '年',
    note: '越早越高 · 户数加权',
    color: '#b07a48',
    rgb: [0.69, 0.478, 0.282],
    ramp: ['#e3c9a9', '#d3b08a', '#bd9364', '#a27644', '#7f5a2e', '#5c3e1d'],
  },
  {
    key: 'fee',
    label: '物业费',
    unit: '元/㎡·月',
    note: '小区内多档取最高 · 户数加权',
    color: '#3fbf7f',
    rgb: [0.247, 0.749, 0.498],
    ramp: ['#a2dcc0', '#78c9a0', '#4fb381', '#2f976a', '#1c7a53', '#0f5a3b'],
  },
]

export const RAMP_STEPS = 6

/** hex → [r,g,b]（0~1） */
export function hexToRgb(hex) {
  const v = parseInt(hex.slice(1), 16)
  return [((v >> 16) & 255) / 255, ((v >> 8) & 255) / 255, (v & 255) / 255]
}

/** 按排名比例（0=最低，1=最高）取色阶里的一档 */
export function rampColor(metric, ratio) {
  const idx = Math.min(RAMP_STEPS - 1, Math.max(0, Math.floor(ratio * RAMP_STEPS)))
  return hexToRgb(metric.ramp[idx])
}

/** 户数图把街道内的户数加起来，不做加权平均——拿户数给户数加权没有意义 */
export const IS_TOTAL_METRIC = { hh: true }

/** 取单个小区在某指标上的原始值；没有就返回 null */
export function valueOf(p, key) {
  if (!p) return null
  if (key === 'fee') {
    const v = p.feeMax != null ? p.feeMax : p.fee
    return v != null && v > 0 ? v : null
  }
  if (key === 'price') return p.price > 0 ? p.price : null
  if (key === 'year') return p.year > 0 ? p.year : null
  return null
}

/** 排序数组的分位数（线性插值） */
export function quantile(sorted, q) {
  if (!sorted.length) return null
  if (sorted.length === 1) return sorted[0]
  const pos = (sorted.length - 1) * q
  const lo = Math.floor(pos)
  const hi = Math.ceil(pos)
  if (lo === hi) return sorted[lo]
  return sorted[lo] + (sorted[hi] - sorted[lo]) * (pos - lo)
}

export function streetKey(district, street) {
  return district + '|' + street
}

/**
 * 按街道聚合一个指标。
 * 返回 Map<「区|街道」, 记录>，记录里带 n / nUsed / hh / weighted / simple。
 */
export function aggregateStreets(projects, key) {
  const isTotal = !!IS_TOTAL_METRIC[key]
  const out = new Map()
  for (const p of projects) {
    const d = p.district
    const s = p.street
    if (!d || !s || s === '未标注街道') continue

    const k = streetKey(d, s)
    let st = out.get(k)
    if (!st) {
      st = {
        key: k, district: d, street: s,
        n: 0, nUsed: 0, nNoHH: 0, nMiss: 0,
        hh: 0, sumW: 0, sumWV: 0, sumV: 0,
        _seen: new Set(),
      }
      out.set(k, st)
    }

    // 同一小区（hhKey 相同）被多条记录共用同一个总户数，只留第一条
    if (p.hhKey) {
      if (st._seen.has(p.hhKey)) continue
      st._seen.add(p.hhKey)
    }
    st.n++

    const hh = p.hh > 0 ? p.hh : 0
    if (!hh) { st.nNoHH++; continue }

    if (isTotal) {
      st.nUsed++
      st.hh += hh
      continue
    }

    const v = valueOf(p, key)
    if (v == null) { st.nMiss++; continue }

    st.nUsed++
    st.hh += hh
    st.sumW += hh
    st.sumWV += v * hh
    st.sumV += v
  }

  for (const st of out.values()) {
    st.weighted = isTotal
      ? (st.nUsed > 0 ? st.hh : null)
      : (st.sumW > 0 ? st.sumWV / st.sumW : null)
    st.simple = isTotal
      ? st.weighted
      : (st.nUsed > 0 ? st.sumV / st.nUsed : null)
    delete st._seen
  }
  return out
}

/** 把一个原始值换成「越大越高」的尺度（建成年代要反过来） */
export function toHeightScale(v, key) {
  return key === 'year' ? YEAR_REF - v : v
}

/**
 * 一次性算出某个指标在某个加权模式下的街道值、分位数与高度。
 * 返回 { key, mode, values: Map<街道键, {value, height, nUsed, n, hh}>, p25, p75, min, max, count }
 */
export function buildMetric(projects, key, mode = 'weighted') {
  const agg = aggregateStreets(projects, key)
  const isYear = key === 'year'
  const raw = []
  const values = new Map()

  for (const st of agg.values()) {
    const v = mode === 'simple' ? st.simple : st.weighted
    if (v == null) continue
    const scaled = toHeightScale(v, key)
    raw.push(scaled)
    values.set(st.key, { st, value: v, scaled })
  }

  raw.sort((a, b) => a - b)
  const p25 = quantile(raw, 0.25)
  const p75 = quantile(raw, 0.75)
  const anchors = {
    min: raw.length ? raw[0] : 0,
    p25: p25 == null ? 0 : p25,
    p75: p75 == null ? 1 : p75,
    max: raw.length ? raw[raw.length - 1] : 1,
  }
  // 中间一半挤在一起时退回全量极差，避免所有柱子等高
  if (!(anchors.p75 - anchors.p25 > 1e-9)) {
    anchors.p25 = anchors.min
    anchors.p75 = anchors.max
    if (!(anchors.p75 - anchors.p25 > 1e-9)) anchors.p75 = anchors.p25 + 1
  }

  for (const item of values.values()) {
    item.height = heightOf(item.scaled, anchors)
  }

  // 色阶用排名而不是数值：按数值分档的话，偏态的指标（房价、户数）会有一半街道挤在最低那一档
  const ordered = [...values.values()].sort((a, b) => a.scaled - b.scaled)
  ordered.forEach((item, i) => {
    item.rank = ordered.length > 1 ? i / (ordered.length - 1) : 1
  })

  return {
    key, mode,
    values,
    p25, p75,
    min: raw.length ? raw[0] : null,
    max: raw.length ? raw[raw.length - 1] : null,
    count: values.size,
    invert: isYear,
    anchors,
  }
}

/** 高度锚点：极值 → 4 / 320，25% → 25，75% → 125 */
export const H_LO = 4
export const H_MID_LO = 25
export const H_MID_HI = 125
export const H_HI = 320

/**
 * 分段线性映射。中间那 50% 严格按「p25 → 25、p75 → 125」，
 * 两端各自线性接到 4 和 320。
 * 不用「一条直线无限延伸」是因为低端会一路延伸成负数：实测有 43 个街道会被一起压平在地面上，
 * 分不出高低，等于把低物业费那一半的信息丢了。
 */
export function heightOf(scaled, a) {
  const { min, p25, p75, max } = a
  const mid = H_MID_HI - H_MID_LO // 100
  let h
  if (scaled >= p75) {
    h = max - p75 < 1e-9
      ? H_MID_HI
      : H_MID_HI + ((scaled - p75) / (max - p75)) * (H_HI - H_MID_HI)
  } else if (scaled <= p25) {
    h = p25 - min < 1e-9
      ? H_MID_LO
      : H_LO + ((scaled - min) / (p25 - min)) * (H_MID_LO - H_LO)
  } else {
    h = H_MID_LO + ((scaled - p25) / (p75 - p25)) * mid
  }
  // 时间轴换了年份以后，子集的极值可能超出全量口径，必须夹住，否则柱高失去可比性
  return Math.min(H_HI, Math.max(H_LO, h))
}

/** 反向：高度 → 原值，给 tooltip / 图例用 */
export function valueFromHeight(h, a, key) {
  const { min, p25, p75, max } = a
  let scaled
  if (h >= H_MID_HI) {
    scaled = max - p75 < 1e-9 ? max : p75 + ((h - H_MID_HI) / (H_HI - H_MID_HI)) * (max - p75)
  } else if (h <= H_MID_LO) {
    scaled = p25 - min < 1e-9 ? min : min + ((h - H_LO) / (H_MID_LO - H_LO)) * (p25 - min)
  } else {
    scaled = p25 + ((h - H_MID_LO) / (H_MID_HI - H_MID_LO)) * (p75 - p25)
  }
  return key === 'year' ? YEAR_REF - scaled : scaled
}

/** 全区 269 个街道的加权平均值（给标题栏的参考数字） */
export function cityAverage(projects, key) {
  let sw = 0
  let swv = 0
  const seen = new Set()
  for (const p of projects) {
    const v = valueOf(p, key)
    const hh = p.hh > 0 ? p.hh : 0
    if (v == null || !hh) continue
    if (p.hhKey) {
      if (seen.has(p.hhKey)) continue
      seen.add(p.hhKey)
    }
    sw += hh
    swv += v * hh
  }
  return sw > 0 ? swv / sw : null
}
