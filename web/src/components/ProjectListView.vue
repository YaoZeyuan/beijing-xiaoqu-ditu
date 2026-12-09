<template>
  <section class="panel pv">
    <div class="pv-head">
      <h2 class="pv-title">
        小区明细
        <span class="sub">{{ rows.length.toLocaleString() }} 个小区</span>
      </h2>
      <div class="pv-tools">
        <div class="tabs pv-tabs" role="group" aria-label="小区明细排序">
          <button
            v-for="s in SORTS"
            :key="s.key"
            :class="{ active: sortKey === s.key }"
            :aria-pressed="sortKey === s.key"
            :aria-label="sortKey === s.key ? `${s.label}，${sortDir === 'asc' ? '升序' : '降序'}` : undefined"
            @click="setSort(s.key)"
          >{{ s.label }}<span v-if="sortKey === s.key" class="sm" aria-hidden="true">{{ sortDir === 'asc' ? '↑' : '↓' }}</span></button>
        </div>
        <button class="pv-copy" :class="{ done: copied }" title="复制全部筛选结果" @click="copyAll">
          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <path v-if="!copied" d="M10 13a5 5 0 007 0l2-2a5 5 0 00-7-7l-1 1" stroke-linecap="round"/>
            <path v-if="!copied" d="M14 11a5 5 0 00-7 0l-2 2a5 5 0 007 7l1-1" stroke-linecap="round"/>
            <path v-else d="M4 12.5l5 5L20 6.5" stroke-linecap="round" stroke-linejoin="round"/>
          </svg>
          {{ copied ? '已复制' : '复制表格' }}
        </button>
      </div>
    </div>

    <div class="pv-wrap" tabindex="0" role="region" aria-label="小区明细表">
      <table class="pv-tbl">
        <colgroup>
          <col style="width:62px" />
          <col style="width:132px" />
          <col />
          <col style="width:80px" />
          <col style="width:106px" />
          <col style="width:64px" />
          <col style="width:72px" />
          <col style="width:74px" />
          <col style="width:56px" />
          <col style="width:200px" />
          <col style="width:46px" />
        </colgroup>
        <thead>
          <tr>
            <th scope="col">城区</th>
            <th scope="col">街道</th>
            <th scope="col">小区名称</th>
            <th scope="col">治理状态</th>
            <th scope="col" class="r">物业费</th>
            <th scope="col" class="r">户数</th>
            <th scope="col" class="r">挂牌价</th>
            <th scope="col">计费方式</th>
            <th scope="col" class="r">建成</th>
            <th scope="col">物业服务企业</th>
            <th scope="col" class="r">官方</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="p in pageRows" :key="p.id || p.name + p.street">
            <td class="c-dist">{{ shortName(p.district) }}</td>
            <td class="c-street" :title="p.street">{{ p.street }}</td>
            <td class="c-name" @click="openDetail(p)">
              <button class="project-name" :title="`${p.name} — 点击查看详情与物业费构成`" @click.stop="openDetail(p)">{{ p.name }}</button>
            </td>
            <td>
              <span class="regime-tag" :style="{ '--tag-color': regimeColor(p.regime) }">{{ p.regime }}</span>
            </td>
            <td class="r"><FeeCell :project="p" /></td>
            <td class="r num" :title="p.hhScope === '整小区合计·分区未拆' ? HH_TIP : ''">
              {{ hhCell(p) }}
            </td>
            <td class="r num">{{ p.price ? p.price.toLocaleString() : '—' }}</td>
            <td class="c-mode">{{ p.feeMode || '—' }}</td>
            <td class="r">{{ p.year || '—' }}</td>
            <td class="c-company" :title="p.company">{{ p.company || '—' }}</td>
            <td class="r"><GovLink :id="p.id" :name="p.name" /></td>
          </tr>
          <tr v-if="!pageRows.length">
            <td colspan="11" class="no-data"><span>没有符合条件的小区</span></td>
          </tr>
        </tbody>
      </table>
    </div>

    <div class="pv-foot">
      <span class="pg-info" aria-live="polite">
        第 {{ page }} / {{ totalPages }} 页 · 共 {{ rows.length.toLocaleString() }} 条
      </span>
      <div class="pg-right">
        <label class="pg-size" title="每页条数，会写进链接便于保存">
          每页
          <select :value="size" @change="onSize">
            <option v-for="n in PAGE_SIZES" :key="n" :value="n">{{ n }}</option>
          </select>
          条
        </label>
        <div class="pg-btns" role="group" aria-label="小区明细分页">
          <button :disabled="page <= 1" aria-label="第一页" title="第一页" @click="goPage(1)">«</button>
          <button :disabled="page <= 1" aria-label="上一页" title="上一页" @click="goPage(page - 1)">‹</button>
          <button :disabled="page >= totalPages" aria-label="下一页" title="下一页" @click="goPage(page + 1)">›</button>
          <button :disabled="page >= totalPages" aria-label="最后一页" title="最后一页" @click="goPage(totalPages)">»</button>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
// 「分区未拆」的户数是整个小区的，加 * 并悬停说明，避免被当成该分区自己的数
function hhCell(p) {
  if (!p.hh) return '—'
  return p.hh.toLocaleString() + (p.hhScope === '整小区合计·分区未拆' ? '*' : '')
}
const HH_TIP = '所在小区合计（本备案仅是其中一个分区/楼栋，查不到分区独立户数）'
import { ref, computed, watch } from 'vue'
import { copyText, mdTable } from '../utils/clipboard'
import { openDetail } from '../utils/detailStore'
import { feeView, fmtPrice } from '../utils/fee'
import { PAGE_SIZES } from '../utils/urlState'
import FeeCell from './FeeCell.vue'
import GovLink from './GovLink.vue'

const props = defineProps({
  projects: { type: Array, required: true },
  // 分页状态由 App 持有并同步到 URL
  page: { type: Number, default: 1 },
  size: { type: Number, default: 10 },
})
const emit = defineEmits(['update:page', 'update:size'])

const SORTS = [
  { key: 'street', label: '按街道' },
  { key: 'name', label: '按小区名' },
  { key: 'fee', label: '按物业费' },
  { key: 'hh', label: '按户数' },
  { key: 'price', label: '按挂牌价' },
  { key: 'year', label: '按建成' },
  { key: 'regime', label: '按治理状态' },
]

const ORDER = { 未成立: 0, 物管会: 1, 未知: 2, 业委会: 3 }

const sortKey = ref('street')
const sortDir = ref('asc')
const copied = ref(false)
let copyTimer = null

function setSort(k) {
  if (sortKey.value === k) {
    sortDir.value = sortDir.value === 'asc' ? 'desc' : 'asc'
  } else {
    sortKey.value = k
    sortDir.value = k === 'fee' || k === 'year' || k === 'hh' || k === 'price' ? 'desc' : 'asc'
  }
  emit('update:page', 1)
}

const rows = computed(() => {
  const k = sortKey.value
  const d = sortDir.value === 'asc' ? 1 : -1
  const arr = [...props.projects]
  arr.sort((a, b) => {
    if (k === 'street') {
      return (a.district.localeCompare(b.district, 'zh-Hans-CN') ||
        a.street.localeCompare(b.street, 'zh-Hans-CN') ||
        (ORDER[a.regime] - ORDER[b.regime]) ||
        a.name.localeCompare(b.name, 'zh-Hans-CN')) * d
    }
    if (k === 'name') return a.name.localeCompare(b.name, 'zh-Hans-CN') * d
    if (k === 'regime') {
      return ((ORDER[a.regime] ?? 9) - (ORDER[b.regime] ?? 9)) * d ||
        a.name.localeCompare(b.name, 'zh-Hans-CN')
    }
    // fee / year：空值永远排最后
    const av = a[k]
    const bv = b[k]
    const an = av === null || av === undefined
    const bn = bv === null || bv === undefined
    if (an || bn) return an && bn ? 0 : an ? 1 : -1
    return (av - bv) * d
  })
  return arr
})

const totalPages = computed(() => Math.max(1, Math.ceil(rows.value.length / props.size)))
const pageRows = computed(() =>
  rows.value.slice((props.page - 1) * props.size, props.page * props.size))

function goPage(p) {
  const n = Math.min(Math.max(1, p), totalPages.value)
  if (n !== props.page) emit('update:page', n)
}

function onSize(e) {
  emit('update:size', Number(e.target.value))
  emit('update:page', 1)
}

watch(() => rows.value.length, () => {
  if (props.page > totalPages.value) emit('update:page', totalPages.value)
})

function shortName(d) {
  return (d || '').replace(/区$/, '').replace('北京经济技术开发', '经开')
}

const REGIME_COLOR = {
  业委会: 'var(--green)',
  物管会: 'var(--orange)',
  未成立: 'var(--red)',
}
function regimeColor(r) {
  return REGIME_COLOR[r] || 'var(--text-faint)'
}

async function copyAll() {
  const headers = ['城区', '街道', '小区名称', '治理状态', '物业费(元/㎡·月)', '户数', '挂牌价(元/㎡)', '计费方式', '建成年代', '物业服务企业']
  const aligns = ['left', 'left', 'left', 'left', 'right', 'right', 'right', 'left', 'right', 'left']
  // 物业费输出区间而非单一主值，避免复制出去后丢失「分档」这个关键信息
  function feeText(p) {
    const v = feeView(p)
    if (v.kind === 'range') return `${fmtPrice(v.lo)}–${fmtPrice(v.hi)}（${v.tiers}档）`
    if (v.kind === 'single') return v.tiers >= 2 ? `${fmtPrice(v.value)}（${v.tiers}档同价）` : fmtPrice(v.value)
    if (v.kind === 'high') return `${fmtPrice(v.value)}（超限）`
    if (v.kind === 'zero') return '未填'
    if (v.kind === 'mixed') return '综合类'
    if (v.kind === 'other') return '非住宅'
    return '—'
  }
  const data = rows.value.map((p) => [
    p.district,
    p.street,
    p.name,
    p.regime,
    feeText(p),
    hhCell(p),
    p.price ? p.price.toLocaleString() : '—',
    p.feeMode || '—',
    p.year || '—',
    p.company || '—',
  ])
  const ok = await copyText(mdTable(headers, data, aligns))
  if (!ok) return
  copied.value = true
  clearTimeout(copyTimer)
  copyTimer = setTimeout(() => { copied.value = false }, 1800)
}
</script>

<style scoped>
.pv { display: flex; min-width: 0; flex-direction: column; overflow: hidden; }
.pv-head, .pv-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 14px;
  padding: 12px 16px;
}
.pv-head { border-bottom: 1px solid var(--border-soft); }
.pv-title { display: flex; align-items: baseline; gap: 9px; color: var(--text); font-size: 16px; font-weight: 670; }
.pv-title .sub { color: var(--text-faint); font-size: 12px; font-weight: 450; }
.pv-tools, .pv-tabs { display: flex; flex-wrap: wrap; align-items: center; gap: 5px; }
.pv-tools { gap: 8px; }
.pv-tabs button { min-height: 33px; padding: 4px 9px; }
.sm { margin-left: 3px; font-size: 11px; }
.pv-copy {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 35px;
  padding: 4px 10px;
  color: var(--accent);
  background: var(--panel);
  border: 1px solid var(--border);
  border-radius: 8px;
  font: inherit;
  font-size: 12px;
  white-space: nowrap;
  cursor: pointer;
}
.pv-copy:hover { background: var(--panel-3); border-color: var(--accent); }
.pv-copy.done { border-color: var(--green); color: var(--green); }

.pv-wrap { min-width: 0; max-height: min(62vh, 640px); overflow: auto; }
.pv-tbl {
  width: 100%;
  min-width: 1060px;
  table-layout: fixed;
  border-collapse: separate;
  border-spacing: 0;
  font-size: 13px;
}
.pv-tbl thead th {
  position: sticky;
  top: 0;
  z-index: 1;
  padding: 9px 8px;
  color: var(--text-dim);
  background: var(--panel-2);
  border-bottom: 1px solid var(--border);
  font-size: 12px;
  font-weight: 650;
  text-align: left;
  white-space: nowrap;
}
.pv-tbl thead th.r, .pv-tbl td.r { text-align: right; font-variant-numeric: tabular-nums; }
.pv-tbl td {
  padding: 5px 8px;
  overflow: hidden;
  color: var(--text-dim);
  border-bottom: 1px solid var(--border-soft);
  text-overflow: ellipsis;
  white-space: nowrap;
}
.pv-tbl tbody tr:hover td { background: var(--panel-2); }
.pv-tbl tbody tr:last-child td { border-bottom: 0; }
.pv-tbl .c-dist, .pv-tbl .c-mode { color: var(--text-faint); }
.pv-tbl .c-name { cursor: pointer; }
.pv-tbl .no-data { padding: 34px 12px; color: var(--text-faint); text-align: center; }

.pv-foot {
  color: var(--text-dim);
  border-top: 1px solid var(--border-soft);
  font-size: 12px;
}

.pg-info { font-variant-numeric: tabular-nums; }
.pg-right, .pg-size, .pg-btns { display: flex; align-items: center; }
.pg-right { flex-wrap: wrap; gap: 8px 12px; }
.pg-size, .pg-btns { gap: 5px; }
.pg-size select, .pg-btns button {
  min-height: 34px;
  color: var(--text-dim);
  background: var(--panel);
  border: 1px solid var(--border);
  border-radius: 7px;
  font: inherit;
  font-variant-numeric: tabular-nums;
  cursor: pointer;
}
.pg-size select { padding: 3px 6px 3px 8px; }
.pg-btns button { width: 34px; font-size: 17px; line-height: 1; }
.pg-size select:hover, .pg-btns button:hover:not(:disabled) {
  color: var(--accent);
  background: var(--panel-3);
  border-color: var(--accent);
}
.pg-btns button:disabled { opacity: 0.42; cursor: default; }

.project-name {
  display: block;
  width: 100%;
  min-height: 30px;
  overflow: hidden;
  color: var(--text);
  background: transparent;
  border: 0;
  border-radius: 4px;
  font: inherit;
  font-weight: 630;
  text-align: left;
  text-overflow: ellipsis;
  white-space: nowrap;
  cursor: pointer;
}
.project-name:hover { color: var(--accent); text-decoration: underline; text-underline-offset: 3px; }
.regime-tag {
  display: inline-flex;
  align-items: center;
  padding: 1px 7px;
  color: var(--tag-color);
  background: var(--panel-2);
  background: color-mix(in srgb, var(--tag-color) 8%, var(--panel));
  border: 1px solid color-mix(in srgb, var(--tag-color) 22%, var(--panel));
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
}

:is(button, select, .pv-wrap):focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: -2px;
}
@media (max-width: 640px) {
  .pv-head, .pv-foot { padding: 10px; }
  .pv-tools { width: 100%; }
  .pv-tabs button, .pv-copy { min-height: 38px; }
  .pv-tbl .no-data { text-align: left; }
  .no-data span { position: sticky; left: 12px; display: inline-block; }
  .pg-size select, .pg-btns button { min-height: 40px; }
  .pg-btns button { width: 40px; }
}
</style>
