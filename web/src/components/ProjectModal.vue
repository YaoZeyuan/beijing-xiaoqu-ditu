<template>
  <Teleport to="body">
    <Transition name="pm">
      <dialog v-if="project" ref="dialog" class="pm-mask" aria-labelledby="project-detail-title" @click.self="close" @cancel.prevent="close">
        <div class="pm-card">
          <header class="pm-head">
            <div class="pm-title-wrap">
              <h2 id="project-detail-title" class="pm-name">{{ project.name }}</h2>
              <div class="pm-loc">
                {{ project.district }}
                <span class="sep">·</span>
                {{ project.street === '未标注街道' ? '街道未标注' : project.street }}
              </div>
            </div>
            <button class="pm-x" type="button" title="关闭（Esc）" aria-label="关闭小区详情" @click="close">
              <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                <path d="M18 6L6 18M6 6l12 12" stroke-linecap="round" />
              </svg>
            </button>
          </header>

          <div class="pm-body">
            <!-- ── 基本信息 ── -->
            <section class="pm-sec">
              <h3 class="pm-sec-h">基本信息</h3>
              <dl class="pm-grid">
                <div class="kv">
                  <dt>治理状态</dt>
                  <dd><span class="regime-tag" :class="REGIME_TONE[project.regime]">{{ project.regime }}</span></dd>
                </div>
                <div class="kv">
                  <dt>计费方式</dt>
                  <dd>{{ project.feeMode || '—' }}</dd>
                </div>
                <div class="kv">
                  <dt>建成年代</dt>
                  <dd>{{ project.year || '—' }}</dd>
                </div>
                <div class="kv">
                  <dt>{{ hhLabel }}</dt>
                  <dd>
                    <template v-if="project.hh">{{ project.hh.toLocaleString() }} 户</template>
                    <template v-else>—</template>
                    <span v-if="project.hh && project.hhSrc" class="src-tag" :title="hhSrcTip">
                      {{ project.hhSrc }}
                    </span>
                    <span v-if="project.hh && project.hhScope" class="scope-tag" :title="hhScopeTip">
                      {{ project.hhScope }}
                    </span>
                  </dd>
                </div>
                <div class="kv">
                  <dt>挂牌参考价</dt>
                  <dd>
                    <template v-if="project.price">{{ project.price.toLocaleString() }} 元/㎡</template>
                    <template v-else>—</template>
                    <span v-if="project.price" class="src-tag" :title="priceSrcTip">{{ project.priceSrc }}</span>
                  </dd>
                </div>
                <div class="kv">
                  <dt>业委会/物管会人数</dt>
                  <dd>{{ project.committeeSize || '—' }}</dd>
                </div>
                <div class="kv wide">
                  <dt>物业服务企业</dt>
                  <dd>{{ project.company || '未登记' }}</dd>
                </div>
              </dl>
            </section>

            <!-- ── 物业费 ── -->
            <section class="pm-sec">
              <h3 class="pm-sec-h">
                物业费构成
                <span class="pm-sec-sub">元 / ㎡ · 月</span>
              </h3>

              <template v-if="items.length">
                <div v-if="kind === 'range'" class="pm-note">
                  该小区按房屋性质 / 建筑类型分 <b>{{ live.length }}</b> 档登记，单价
                  <b>{{ fmtPrice(lo) }} – {{ fmtPrice(hi) }}</b> 元/㎡·月。
                  列表里给出的就是这个区间；排序和均价统计用的是
                  <b>{{ fmtPrice(project.fee) }}</b>（主力户型所在建筑类型组的中位数）。
                  <span class="warn">不同楼栋实际收费不同，请按下表对照自己所属的房屋性质。</span>
                </div>
                <div v-else-if="kind === 'single'" class="pm-note">
                  <template v-if="live.length > 1">
                    该小区登记了 <b>{{ live.length }}</b> 档住宅物业费，单价均为
                    <b>{{ fmtPrice(lo) }}</b> 元/㎡·月——不同房屋性质 / 建筑类型之间没有差价。
                  </template>
                  <template v-else>
                    仅登记一档住宅物业费：<b>{{ fmtPrice(lo) }}</b> 元/㎡·月。
                  </template>
                </div>
                <div v-else-if="kind === 'high'" class="pm-note">
                  登记的住宅单价为 <b>{{ fmtPrice(lo) }}</b> 元/㎡·月，高于 {{ FEE_VALID_MAX }} 元的上限，
                  <span class="warn">未计入区间与均价统计</span>，可能是特殊物业或录入有误。
                </div>
                <div v-else-if="kind === 'zero'" class="pm-note">
                  住建委登记的单价为 <b>0 元</b>，多为未填报的占位值，
                  <span class="warn">无法确定实际收费标准</span>。下表仅作原始登记留档。
                </div>
                <div v-else-if="kind === 'mixed'" class="pm-note">
                  登记的是<b>综合类</b>业态（住宅与商业混合），未单独标注住宅单价。
                  下表仅作原始登记留档。
                </div>
                <div v-else class="pm-note">
                  登记的都是<b>非居住类</b>业态（商业 / 写字楼等），没有住宅物业费可比。
                  下表仅作原始登记留档。
                </div>

                <div class="pm-tbl-wrap" tabindex="0" role="region" aria-label="物业费档位明细">
                  <table class="pm-tbl">
                    <thead>
                      <tr>
                        <th>业态</th>
                        <th>房屋性质</th>
                        <th>建筑类型</th>
                        <th class="r">单价</th>
                        <th class="r">对照</th>
                      </tr>
                    </thead>
                    <tbody>
                      <tr v-for="(f, i) in sortedItems" :key="i" :class="{ ghost: !isLive(f), odd: isOdd(f) }">
                        <td>{{ f.kind }}</td>
                        <td class="prop">{{ f.prop }}</td>
                        <td>{{ f.build }}</td>
                        <td class="r strong">{{ fmtPrice(f.price) }}</td>
                        <td class="r">
                          <span v-if="f.kind !== '居住类'" class="flag grey">非住宅</span>
                          <span v-else-if="f.price === 0" class="flag grey">疑未填</span>
                          <span v-else-if="f.price > 10" class="flag red">偏高</span>
                          <span v-else class="flag ok">有效</span>
                        </td>
                      </tr>
                    </tbody>
                  </table>
                </div>
                <p class="pm-fine">
                  0 元多为未填报占位、20 元以上多为录入笔误，均不计入区间与均价统计；本次共
                  {{ items.length }} 档，其中有效 {{ live.length }} 档。
                </p>
              </template>

              <div v-else-if="project.fee !== null && project.fee !== undefined" class="pm-note">
                住建委只登记了一个总价：<b>{{ fmtPrice(project.fee) }}</b> 元/㎡·月，未按房屋性质分档。
              </div>
              <div v-else class="pm-note dim">
                住建委未登记该小区的物业费标准。
              </div>
            </section>
          </div>

          <footer class="pm-foot">
            <span class="pm-src">数据来源：北京市住建委物业项目信息查询</span>
            <div class="pm-acts">
              <button class="pm-btn" type="button" @click="close">关闭</button>
              <GovLink v-if="project.id" :id="project.id" :name="project.name" text="政府原页面" />
              <span v-else class="pm-noid">该项目无项目编号，无法直达官方页面</span>
            </div>
          </footer>
        </div>
      </dialog>
    </Transition>
  </Teleport>
</template>

<script setup>
import { computed, onUnmounted, ref, watch } from 'vue'
import { detailProject, closeDetail } from '../utils/detailStore'
import { feeView, fmtPrice, tierIsLive, tierIsOdd, FEE_VALID_MAX } from '../utils/fee'
import GovLink from './GovLink.vue'

const project = computed(() => detailProject.value)
const dialog = ref(null)
watch(dialog, el => el?.showModal(), { flush: 'post' })
function close() {
  dialog.value?.close()
  closeDetail()
}
onUnmounted(closeDetail)

// 户数/挂牌价来源说明（链家=开源小区库匹配，AI=互联网公开页补查）
const SRC_TIP = {
  链家: '链家开源小区库（2018/2019 快照）与备案一对一匹配得到',
  AI: '互联网公开页（百科/房产平台/政府网站）补查，详情见数据下载页 beian_master 备注列',
}
// 「整小区合计·分区未拆」不是这条备案自己的户数，标题也要改，否则会被当成该分区户数
const hhLabel = computed(() => (project.value?.hhScope === '整小区合计·分区未拆'
  ? '所在小区户数' : '户数'))
const hhScopeTip = computed(() => (project.value?.hhScope === '整小区合计·分区未拆'
  ? '这条备案只是该小区的一个分区/楼栋，查不到分区独立户数，这里给的是整个小区的合计'
  : project.value?.hhScope || ''))
const hhSrcTip = computed(() => SRC_TIP[project.value?.hhSrc] || '')
const priceSrcTip = computed(() => SRC_TIP[project.value?.priceSrc] || '')

const view = computed(() => (project.value ? feeView(project.value) : null))
const items = computed(() => view.value?.items || [])
const live = computed(() => items.value.filter(tierIsLive))
const lo = computed(() => view.value?.lo ?? view.value?.value ?? null)
const hi = computed(() => view.value?.hi ?? view.value?.value ?? null)
const kind = computed(() => view.value?.kind || 'none')

function isLive(f) { return tierIsLive(f) }
function isOdd(f) { return tierIsOdd(f) }

// 按房屋性质 → 建筑类型排序，方便对照自己的房本
const sortedItems = computed(() => {
  const order = ['普通商品房', '房改房', '央产房', '回迁房', '保障房', '自管公房', '直管公房', '别墅', '其他']
  const rank = (p) => {
    const i = order.indexOf(p)
    return i < 0 ? order.length : i
  }
  return [...items.value].sort((a, b) =>
    rank(a.prop) - rank(b.prop)
    || String(a.build).localeCompare(String(b.build), 'zh-Hans-CN')
    || (b.price ?? 0) - (a.price ?? 0))
})

const REGIME_TONE = {
  业委会: 'green',
  物管会: 'orange',
  未成立: 'red',
}

</script>

<style scoped>
.pm-mask::backdrop { background: transparent; }
.pm-mask[open] {
  position: fixed;
  inset: 0;
  border: 0;
  width: 100%;
  height: 100%;
  max-width: none;
  max-height: none;
  z-index: 900;
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  place-items: center;
  padding: 24px;
  background: rgba(16, 45, 40, 0.45);
  backdrop-filter: blur(2px);
}
.pm-card {
  width: min(760px, 100%);
  min-width: 0;
  max-height: min(86dvh, 800px);
  display: flex;
  flex-direction: column;
  background: var(--panel);
  color: var(--text);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  box-shadow: 0 24px 60px rgba(16, 45, 40, 0.2);
  overflow: hidden;
}
.pm-head {
  display: flex;
  flex: none;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 18px 22px 14px;
  border-bottom: 1px solid var(--border-soft);
}
.pm-title-wrap { min-width: 0; }
.pm-name { font-size: clamp(19px, 3vw, 24px); font-weight: 700; line-height: 1.3; overflow-wrap: anywhere; }
.pm-loc { color: var(--text-dim); font-size: 13px; margin-top: 4px; }
.pm-loc .sep { margin-inline: 3px; color: var(--text-faint); }

.pm-x, .pm-btn {
  display: inline-grid;
  place-items: center;
  min-height: 36px;
  border: 1px solid var(--border);
  border-radius: 7px;
  background: var(--panel);
  color: var(--text-dim);
  cursor: pointer;
  font: inherit;
  font-size: 13px;
}
.pm-x { width: 36px; flex-shrink: 0; }
.pm-btn { padding-inline: 13px; }
.pm-x:hover, .pm-btn:hover { background: var(--panel-3); border-color: var(--accent); color: var(--accent); }

.pm-body {
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: 16px 22px 20px;
}
.pm-sec + .pm-sec { margin-top: 18px; }
.pm-sec-h {
  display: flex;
  align-items: baseline;
  gap: 8px;
  margin-bottom: 9px;
  font-size: 15px;
  font-weight: 650;
  color: var(--text);
}
.pm-sec-sub { font-size: 12px; font-weight: 400; color: var(--text-faint); }

.pm-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1px;
  background: var(--border-soft);
  border: 1px solid var(--border-soft);
  border-radius: 8px;
  overflow: hidden;
}
.kv {
  display: grid;
  grid-template-columns: minmax(88px, auto) minmax(0, 1fr);
  align-items: baseline;
  gap: 6px 10px;
  padding: 9px 12px;
  background: var(--panel-2);
}
.kv.wide { grid-column: 1 / -1; }
.kv dt { font-size: 12px; color: var(--text-dim); }
.kv dd { color: var(--text); font-size: 13px; overflow-wrap: anywhere; font-variant-numeric: tabular-nums; }

.scope-tag, .src-tag, .regime-tag, .flag {
  display: inline-block;
  padding: 1px 6px;
  border-radius: 5px;
  background: var(--panel-3);
  color: var(--text-dim);
  font-size: 11px;
  line-height: 1.5;
}
.scope-tag, .src-tag { margin-left: 4px; cursor: help; }
.src-tag { color: var(--cyan); }
.scope-tag, .src-tag[title*='互联网'] { color: var(--orange); background: #fff1e5; }
.regime-tag.green, .flag.ok { color: var(--green); }
.regime-tag.orange { color: var(--orange); background: #fff1e5; }
.regime-tag.red, .flag.red { color: var(--red); background: #fbece8; }
.flag.grey { background: var(--panel-2); }

.pm-note {
  margin-bottom: 10px;
  padding: 9px 12px;
  background: var(--panel-2);
  border: 1px solid var(--border-soft);
  border-left: 2px solid var(--accent);
  border-radius: 7px;
  color: var(--text-dim);
  font-size: 13px;
  line-height: 1.65;
}
.pm-note b { color: var(--text); }
.pm-note .warn { color: var(--orange); }
.pm-note.dim { border-left-color: var(--border); }
.pm-tbl-wrap {
  border: 1px solid var(--border-soft);
  border-radius: 8px;
  overflow: auto;
  max-height: 290px;
}
.pm-tbl { width: 100%; border-collapse: collapse; font-size: 13px; }
.pm-tbl thead th {
  position: sticky;
  top: 0;
  padding: 8px 10px;
  border-bottom: 1px solid var(--border);
  background: var(--panel-3);
  color: var(--text-dim);
  font-size: 12px;
  font-weight: 650;
  text-align: left;
  white-space: nowrap;
}
.pm-tbl th.r, .pm-tbl td.r { text-align: right; font-variant-numeric: tabular-nums; }
.pm-tbl td { padding: 7px 10px; border-bottom: 1px solid var(--border-soft); color: var(--text-dim); white-space: nowrap; }
.pm-tbl tbody tr:last-child td { border-bottom: 0; }
.pm-tbl .prop, .pm-tbl .strong { color: var(--text); }
.pm-tbl .strong { font-weight: 650; }
.pm-tbl tr.ghost td { background: var(--panel-2); color: var(--text-faint); }
.pm-tbl tr.odd td.strong { color: var(--red); }
.pm-fine { margin-top: 8px; color: var(--text-faint); font-size: 12px; line-height: 1.65; }

.pm-foot {
  display: flex;
  flex: none;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 16px;
  padding: 12px 22px;
  border-top: 1px solid var(--border-soft);
  background: var(--panel-2);
}
.pm-src, .pm-noid { color: var(--text-dim); font-size: 12px; }
.pm-acts { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
.pm-acts :deep(.gov-link) {
  min-height: 36px;
  padding: 5px 12px;
  border-color: var(--accent);
  background: var(--accent);
  color: #fff;
}
.pm-acts :deep(.gov-link:hover) { border-color: var(--text); background: var(--text); color: #fff; }
.pm-acts :deep(.gl-text) { font-size: 13px; }
.pm-x:focus-visible, .pm-btn:focus-visible, .pm-tbl-wrap:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.pm-enter-active, .pm-leave-active { transition: opacity 0.16s ease; }
.pm-enter-from, .pm-leave-to { opacity: 0; }

@media (max-width: 640px) {
  .pm-mask[open] { padding: 10px; }
  .pm-card { max-height: 92dvh; }
  .pm-head, .pm-body, .pm-foot { padding-inline: 14px; }
  .pm-grid { grid-template-columns: 1fr; }
  .pm-tbl-wrap { max-height: none; }
  .pm-x { width: 44px; }
  .pm-x, .pm-btn, .pm-acts :deep(.gov-link) { min-height: 44px; }
  .pm-acts { width: 100%; }
}
@media (prefers-reduced-motion: reduce) {
  .pm-enter-active, .pm-leave-active { transition: none; }
}
</style>
