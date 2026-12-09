<template>
  <div class="dd">
    <div class="dd-head">
      <div>
        <div class="dd-name">{{ district }}</div>
        <div class="dd-sub">{{ stats.streetCount }} 个街道 · {{ stats.count.toLocaleString() }} 个小区</div>
      </div>
      <button class="close-btn" type="button" @click="$emit('close')" title="返回全市" aria-label="返回全市">
        <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M18 6L6 18M6 6l12 12" stroke-linecap="round"/>
        </svg>
      </button>
    </div>

    <div class="dd-mini">
      <div class="mini">
        <span class="mv good">{{ stats.regime['业委会'] || 0 }}</span>
        <span class="ml">业委会</span>
      </div>
      <div class="mini">
        <span class="mv warn">{{ stats.regime['物管会'] || 0 }}</span>
        <span class="ml">物管会</span>
      </div>
      <div class="mini">
        <span class="mv bad">{{ stats.regime['未成立'] || 0 }}</span>
        <span class="ml">均未成立</span>
      </div>
      <div class="mini">
        <span class="mv">{{ stats.feeAvg === null ? '—' : stats.feeAvg.toFixed(2) }}</span>
        <span class="ml">均价 元/㎡·月</span>
      </div>
    </div>

    <div class="dd-sec-title">
      街道明细
      <span class="sub">按{{ metricLabel }}降序</span>
    </div>

    <div class="street-table">
      <div class="st-row st-head">
        <span class="st-name">街道</span>
        <span class="st-num">小区数</span>
        <span class="st-num">自治率</span>
        <span class="st-num">{{ detailColumn.label }}<small class="st-unit">{{ detailColumn.unit }}</small></span>
      </div>
      <button
        v-for="s in sortedStreets"
        :key="s.name"
        type="button"
        class="st-row"
        :class="{ dim: s.count === 0, on: s.name === selectedStreet }"
        :aria-pressed="s.name === selectedStreet"
        @click="$emit('selectStreet', s.name)"
      >
        <span class="st-name" :title="s.name">
          <span v-if="s.name === selectedStreet" class="pin" aria-hidden="true">●</span>{{ s.name }}
        </span>
        <span class="st-num">{{ s.count.toLocaleString() }}</span>
        <span class="st-num" :style="{ color: rateColor(s.rate) }">
          {{ s.rate === null ? '—' : (s.rate * 100).toFixed(0) + '%' }}
        </span>
        <span class="st-num">{{ detailColumn.format(s) }}</span>
      </button>
      <div v-if="!sortedStreets.length" class="empty">该区暂无符合条件的小区</div>
    </div>

    <div class="dd-foot">
      <span>共 {{ sortedStreets.length }} 个街道</span>
      <span>物业费基于 {{ stats.feeCount }} 个小区的公开数据</span>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  district: { type: String, required: true },
  projects: { type: Array, required: true },
  streets: { type: Array, default: () => [] },
  metric: { type: String, default: 'count' },
  selectedStreet: { type: String, default: '' },
})
defineEmits(['close', 'selectStreet'])

const METRIC_LABELS = {
  count: '小区数', rate: '覆盖率', feeAvg: '平均物业费', hh: '户数合计', price: '平均挂牌价',
}
const DETAIL_COLUMNS = {
  feeAvg: { label: METRIC_LABELS.feeAvg, unit: '元/㎡·月', format: (s) => s.feeAvg?.toFixed(2) ?? '—' },
  hh: { label: METRIC_LABELS.hh, unit: '户', format: (s) => s.hh ? s.hh.toLocaleString() : '—' },
  price: { label: METRIC_LABELS.price, unit: '元/㎡', format: (s) => s.priceAvg?.toLocaleString() ?? '—' },
}
const metricLabel = computed(() => METRIC_LABELS[props.metric] ?? METRIC_LABELS.count)
const detailColumn = computed(() => DETAIL_COLUMNS[props.metric] ?? DETAIL_COLUMNS.feeAvg)

const stats = computed(() => {
  const list = props.projects
  const fees = list.filter((p) => p.feeOk).map((p) => p.fee)
  const regime = { 业委会: 0, 物管会: 0, 未成立: 0, 未知: 0 }
  for (const p of list) regime[p.regime] = (regime[p.regime] || 0) + 1
  return {
    count: list.length,
    regime,
    feeCount: fees.length,
    feeAvg: fees.length ? fees.reduce((a, b) => a + b, 0) / fees.length : null,
    streetCount: new Set(list.map((p) => p.street)).size,
  }
})

const sortedStreets = computed(() => [...props.streets]
  .sort((a, b) => (b.value ?? -Infinity) - (a.value ?? -Infinity))
  .map((street) => ({ ...street, rate: street.count ? street.selfGov / street.count : null })))

function rateColor(r) {
  if (r === null) return 'var(--text-faint)'
  if (r >= 0.6) return 'var(--green)'
  if (r >= 0.3) return 'var(--orange)'
  return 'var(--red)'
}
</script>

<style scoped>
.dd { display: flex; flex-direction: column; height: 100%; min-height: 0; overflow: hidden; }

.dd-head {
  display: flex; align-items: flex-start; justify-content: space-between;
  padding: 15px 16px 10px;
}
.dd-name { font-size: 17px; font-weight: 650; letter-spacing: 0.2px; }
.dd-sub { font-size: 12px; color: var(--text-dim); margin-top: 2px; }
.close-btn {
  background: var(--panel-2); border: 1px solid var(--border);
  color: var(--text-dim); border-radius: 7px; cursor: pointer;
  width: 26px; height: 26px; display: grid; place-items: center;
  flex-shrink: 0; transition: all 0.15s;
}
.close-btn:hover { color: #a54e2f; border-color: #dc986f; background: #fff5ee; }
.close-btn:focus-visible, button.st-row:focus-visible { outline: 2px solid var(--accent); outline-offset: -2px; }

.dd-mini {
  display: grid; grid-template-columns: repeat(4, 1fr);
  gap: 6px; padding: 0 14px 12px;
  border-bottom: 1px solid var(--border-soft);
}
.mini {
  background: var(--panel-2); border: 1px solid var(--border-soft); border-radius: 8px;
  padding: 7px 4px; text-align: center;
  display: flex; flex-direction: column; gap: 1px;
}
.mv { font-size: 15px; font-weight: 650; font-variant-numeric: tabular-nums; }
.mv.good { color: var(--green); }
.mv.warn { color: var(--orange); }
.mv.bad { color: var(--red); }
.ml { font-size: 10px; color: var(--text-dim); letter-spacing: 0.1px; }

.dd-sec-title {
  display: flex; justify-content: space-between; align-items: center;
  font-size: 12px; font-weight: 600; padding: 11px 16px 7px;
}
.dd-sec-title .sub { font-size: 10.5px; color: var(--text-faint); font-weight: 400; }

.street-table { flex: 1; min-height: 0; overflow-y: auto; padding: 0 8px; }
.st-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 42px 48px 77px;
  gap: 4px;
  align-items: center;
  padding: 5px 8px;
  border-radius: 6px;
  font-size: 12px;
  line-height: 1.55;
  cursor: pointer;
  transition: background 0.12s, box-shadow 0.12s;
}
button.st-row {
  width: 100%;
  border: 0;
  background: transparent;
  text-align: left;
  font-family: inherit;
}
.st-row:hover { background: var(--panel-2); }
.st-row.dim { opacity: 0.45; }
button.st-row.on {
  background: #fff0e6;
  box-shadow: inset 0 0 0 1px #e7b397;
}
.st-row.on .st-name { color: #944529; font-weight: 650; }
.pin { color: var(--accent-2); font-size: 7px; margin-right: 4px; vertical-align: 1px; }
.st-head {
  color: var(--text-faint); font-size: 10.5px;
  position: sticky; top: 0; background: var(--panel); z-index: 1;
  padding-bottom: 6px;
  cursor: default;
}
.st-head:hover { background: var(--panel); }
.st-name { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; color: var(--text-dim); }
.st-num { text-align: right; font-variant-numeric: tabular-nums; color: var(--text); }
.st-unit { display: block; color: var(--text-dim); font-size: 10px; line-height: 1.3; }

.dd-foot {
  display: flex; justify-content: space-between;
  font-size: 11px; color: var(--text-dim);
  padding: 8px 16px 12px;
  border-top: 1px solid var(--border-soft);
  margin-top: 4px;
  flex-wrap: wrap; gap: 4px;
}
</style>
