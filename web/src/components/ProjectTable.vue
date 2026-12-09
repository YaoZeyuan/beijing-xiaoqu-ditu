<template>
  <section class="panel tbl-panel">
    <div class="tbl-head">
      <h2 class="panel-title tbl-title">
        小区名录
        <span class="sub">{{ projects.length.toLocaleString() }} 条</span>
      </h2>
      <div class="tbl-tools">
        <div class="tabs sort-tabs" role="group" aria-label="小区名录排序">
          <button
            v-for="s in SORTS"
            :key="s.key"
            :class="{ active: sortKey === s.key }"
            :aria-pressed="sortKey === s.key"
            @click="setSort(s.key)"
          >{{ s.label }}</button>
        </div>
        <input v-model.trim="localKw" class="text-input mini-input" type="search" aria-label="在小区名录内筛选" placeholder="在小区名录内筛选" />
      </div>
    </div>

    <div class="tbl-wrap" tabindex="0" role="region" aria-label="小区名录表">
      <table>
        <thead>
          <tr>
            <th scope="col" class="c-name">小区名称</th>
            <th scope="col" class="c-dist">城区</th>
            <th scope="col" class="c-street">街道</th>
            <th scope="col" class="c-regime">治理状态</th>
            <th scope="col" class="c-fee">物业费</th>
            <th scope="col" class="c-hh">户数</th>
            <th scope="col" class="c-price">挂牌价</th>
            <th scope="col" class="c-year">建成</th>
            <th scope="col" class="c-company">物业服务企业</th>
            <th scope="col" class="c-gov">官方</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="p in pageRows" :key="p.name + p.street">
            <td class="c-name" @click="openDetail(p)">
              <button class="project-name" :title="`${p.name} — 点击查看详情与物业费构成`" @click.stop="openDetail(p)">{{ p.name }}</button>
            </td>
            <td class="c-dist">{{ p.district.replace(/区$/, '') }}</td>
            <td class="c-street" :title="p.street">{{ p.street || '—' }}</td>
            <td class="c-regime">
              <span class="regime-tag" :style="{ '--tag-color': regimeColor(p.regime) }">{{ p.regime }}</span>
            </td>
            <td class="c-fee"><FeeCell :project="p" /></td>
            <td class="c-hh" :title="p.hhScope === '整小区合计·分区未拆' ? HH_TIP : ''">
              {{ hhCell(p) }}
            </td>
            <td class="c-price">{{ p.price ? p.price.toLocaleString() : '—' }}</td>
            <td class="c-year">{{ p.year || '—' }}</td>
            <td class="c-company" :title="p.company">{{ p.company || '—' }}</td>
            <td class="c-gov"><GovLink :id="p.id" :name="p.name" /></td>
          </tr>
          <tr v-if="!pageRows.length">
            <td colspan="10" class="no-data"><span>没有符合条件的小区</span></td>
          </tr>
        </tbody>
      </table>
    </div>

    <div class="pager">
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
        <div class="pg-btns" role="group" aria-label="小区名录分页">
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
import { openDetail } from '../utils/detailStore'
import { PAGE_SIZES } from '../utils/urlState'
import FeeCell from './FeeCell.vue'
import GovLink from './GovLink.vue'

const props = defineProps({
  projects: { type: Array, required: true },
  // 分页状态由 App 持有并同步到 URL，组件只负责渲染和上报
  page: { type: Number, default: 1 },
  size: { type: Number, default: 10 },
})
const emit = defineEmits(['update:page', 'update:size'])

const SORTS = [
  { key: 'default', label: '默认' },
  { key: 'feeDesc', label: '物业费↓' },
  { key: 'feeAsc', label: '物业费↑' },
  { key: 'hhDesc', label: '户数↓' },
  { key: 'priceDesc', label: '挂牌价↓' },
  { key: 'yearDesc', label: '建成↓' },
]

const sortKey = ref('default')
const localKw = ref('')

function setSort(k) {
  sortKey.value = k
  emit('update:page', 1)
}

// 表内筛选变化后页码可能越界，回到第一页
watch(localKw, () => emit('update:page', 1))

const rows = computed(() => {
  let arr = props.projects
  const kw = localKw.value.toLowerCase()
  if (kw) {
    arr = arr.filter((p) =>
      (p.name + p.street + p.company).toLowerCase().includes(kw))
  }
  const k = sortKey.value
  if (k === 'feeDesc') {
    arr = [...arr].sort((a, b) => (b.fee ?? -1) - (a.fee ?? -1))
  } else if (k === 'feeAsc') {
    arr = [...arr].sort((a, b) => (a.fee ?? 999) - (b.fee ?? 999))
  } else if (k === 'hhDesc') {
    arr = [...arr].sort((a, b) => (b.hh ?? 0) - (a.hh ?? 0))
  } else if (k === 'priceDesc') {
    arr = [...arr].sort((a, b) => (b.price ?? 0) - (a.price ?? 0))
  } else if (k === 'yearDesc') {
    arr = [...arr].sort((a, b) => (b.year ?? 0) - (a.year ?? 0))
  }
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

// 筛选后行数变少时，把越界的页码拉回最后一页
watch(() => rows.value.length, () => {
  if (props.page > totalPages.value) emit('update:page', totalPages.value)
})

const REGIME_COLOR = {
  业委会: 'var(--green)',
  物管会: 'var(--orange)',
  未成立: 'var(--red)',
}
function regimeColor(r) {
  return REGIME_COLOR[r] || 'var(--text-faint)'
}
</script>

<style scoped>
.tbl-panel { display: flex; min-width: 0; flex-direction: column; overflow: hidden; }
.tbl-head, .pager {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 14px;
  padding: 12px 16px;
}
.tbl-head { border-bottom: 1px solid var(--border-soft); }
.tbl-title { justify-content: flex-start; gap: 10px; padding: 0; font-size: 16px; font-weight: 670; }
.tbl-title .sub { font-size: 12px; }
.tbl-tools, .sort-tabs { display: flex; flex-wrap: wrap; align-items: center; gap: 5px; }
.tbl-tools { gap: 8px; }
.sort-tabs button { min-height: 33px; padding: 4px 10px; }
.mini-input {
  width: 170px;
  min-height: 37px;
  padding: 5px 9px;
  color: var(--text);
  background: var(--panel-2);
  border: 1px solid var(--border);
  border-radius: 8px;
  font-size: 13px;
}
.mini-input::placeholder { color: var(--text-faint); }

.tbl-wrap { min-width: 0; max-height: 445px; overflow: auto; }
table {
  width: 100%;
  min-width: 940px;
  table-layout: fixed;
  border-collapse: separate;
  border-spacing: 0;
  font-size: 13px;
}
thead th {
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
tbody td {
  padding: 5px 8px;
  overflow: hidden;
  color: var(--text-dim);
  border-bottom: 1px solid var(--border-soft);
  text-overflow: ellipsis;
  white-space: nowrap;
}
tbody tr:hover td { background: var(--panel-2); }
tbody tr:last-child td { border-bottom: 0; }
.c-name { width: 22%; cursor: pointer; }
th.c-name { cursor: default; }
.c-dist { width: 64px; }
td.c-dist { color: var(--text-faint); }
.c-street { width: 16%; }
.c-regime { width: 84px; }
.c-fee, .c-hh, .c-price, .c-year, .c-gov { text-align: right; font-variant-numeric: tabular-nums; }
.c-fee { width: 112px; }
.c-hh { width: 70px; }
.c-price { width: 76px; }
.c-year { width: 60px; }
.c-gov { width: 48px; }
.no-data { padding: 34px 12px; color: var(--text-faint); text-align: center; }

.pager { color: var(--text-dim); border-top: 1px solid var(--border-soft); font-size: 12px; }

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

:is(button, select, input, .tbl-wrap):focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: -2px;
}
@media (max-width: 640px) {
  .tbl-head, .pager { padding: 10px; }
  .tbl-tools, .mini-input { width: 100%; }
  .mini-input { font-size: 16px; }
  .sort-tabs button { min-height: 38px; }
  .no-data { text-align: left; }
  .no-data span { position: sticky; left: 12px; display: inline-block; }
  .pg-size select, .pg-btns button { min-height: 40px; }
  .pg-btns button { width: 40px; }
}
</style>
