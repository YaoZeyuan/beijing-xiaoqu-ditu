/**
 * 北京折叠页的可分享配置。
 *
 * 之所以单独抽一个 reactive 状态：/fold 的 URL 由 App.vue 统一生成（router 是唯一出口），
 * 如果只在 FoldView 里改 query，会立刻被 App.vue 的 urlTarget 覆盖掉。
 * 两边都读写这一份状态，URL 才能双向同步。
 *
 * URL 参数（只写非默认值，链接尽量短）：
 *   year=1985     年份（1949–2026）
 *   pitch=32      俯角，单位度（17–83）
 *   weight=avg    加权方法，avg=简单平均，默认 hh=户数加权
 *   scope=core6   查看范围，core6=仅城六区，默认 all
 *   time=single   时间轴，single=只看当年新建，默认 cum=该年及以前
 */
import { reactive } from 'vue'

export const FOLD_YEAR_MIN = 1949
export const FOLD_YEAR_MAX = 2026
export const FOLD_PITCH_MIN = 17
export const FOLD_PITCH_MAX = 83

export const FOLD_DEFAULTS = {
  year: FOLD_YEAR_MAX,
  pitch: 60,
  weight: 'hh', // hh | avg
  scope: 'all', // all | core6
  time: 'cum', // cum | single
}

export const foldState = reactive({ ...FOLD_DEFAULTS })

const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v))

/** 从 query string 读出配置，非法值一律退回默认 */
export function parseFoldQuery(search) {
  const p = new URLSearchParams(search || '')
  const out = { ...FOLD_DEFAULTS }

  const y = parseInt(p.get('year'), 10)
  if (Number.isFinite(y)) out.year = clamp(y, FOLD_YEAR_MIN, FOLD_YEAR_MAX)

  const pit = parseFloat(p.get('pitch'))
  if (Number.isFinite(pit)) out.pitch = clamp(pit, FOLD_PITCH_MIN, FOLD_PITCH_MAX)

  const w = p.get('weight')
  if (w === 'avg' || w === 'hh') out.weight = w

  const s = p.get('scope')
  if (s === 'core6' || s === 'all') out.scope = s

  const t = p.get('time')
  if (t === 'single' || t === 'cum') out.time = t

  return out
}

/** 只写和默认值不同的项 */
export function buildFoldQuery(state) {
  const parts = []
  if (state.year !== FOLD_DEFAULTS.year) parts.push('year=' + state.year)
  if (state.pitch !== FOLD_DEFAULTS.pitch) parts.push('pitch=' + state.pitch)
  if (state.weight !== FOLD_DEFAULTS.weight) parts.push('weight=' + state.weight)
  if (state.scope !== FOLD_DEFAULTS.scope) parts.push('scope=' + state.scope)
  if (state.time !== FOLD_DEFAULTS.time) parts.push('time=' + state.time)
  return parts.length ? '?' + parts.join('&') : ''
}
