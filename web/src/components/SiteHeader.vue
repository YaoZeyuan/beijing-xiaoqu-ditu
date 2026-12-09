<template>
  <header class="site-bar">
    <div class="bar-inner">
      <button class="brand" @click="$emit('navigate', 'map')" aria-label="北京住宅小区治理地图首页">
        <svg viewBox="0 0 42 42" width="40" height="40" fill="none" aria-hidden="true">
          <circle cx="32" cy="9" r="6" fill="#ed7444" />
          <path fill="#116354" d="M2 16 19 6l9 5.3v6.5l-9-5.2-11.3 6.6v13.4l-5.7 3.3z"/>
          <path fill="#168878" d="m11 21 8-4.7 8.9 5.1v13.7l-5.8-3.4v-7.1L19 22.8l-2.4 1.4v10.2L11 37.7z"/>
          <path fill="#0b473d" d="m31 16.4 7 4v17.3l-7-4z"/>
        </svg>
        <h1>北京住宅小区治理地图</h1>
      </button>
      <nav class="view-tabs" aria-label="主导航">
        <button v-for="v in views" :key="v.key" :title="v.title"
          :aria-current="view === v.key ? 'page' : undefined" :class="{ active: view === v.key }"
          @click="$emit('navigate', v.key)">{{ v.label }}</button>
        <RouterLink class="view-link" :to="{ name: 'one-price' }" title="同价之城">ict作业-2</RouterLink>
      </nav>
      <div class="actions">
        <button title="数据说明" aria-label="数据说明" @click="about.showModal()">
          <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.8">
            <circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7v1" stroke-linecap="round"/>
          </svg>
          <span>数据说明</span>
        </button>
        <button class="share" :class="{ done: copied }" :title="copied ? '链接已复制' : '复制分享链接'"
          :aria-label="copied ? '链接已复制' : '复制分享链接'" @click="$emit('copy')">
          <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round">
            <path v-if="copied" d="M4 12.5l5 5L20 6.5" stroke-linecap="round" />
            <path v-else d="M10 13a5 5 0 0 0 7 0l2-2a5 5 0 0 0-7-7l-1 1M14 11a5 5 0 0 0-7 0l-2 2a5 5 0 0 0 7 7l1-1" stroke-linecap="round" />
          </svg>
          <span>{{ copied ? '已复制' : '分享' }}</span>
        </button>
        <a :href="repo" title="在 GitHub 上查看源码" aria-label="GitHub" target="_blank" rel="noopener">
          <svg viewBox="0 0 16 16" width="19" height="19" aria-hidden="true">
              <path
                fill="currentColor"
                d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0 0 16 8c0-4.42-3.58-8-8-8Z"
              />
            </svg>
        </a>
      </div>
    </div>
    <dialog ref="about" class="site-dialog" aria-labelledby="about-title" @click.self="about.close()">
      <div class="dialog-inner">
        <div class="dialog-title">
          <h2 id="about-title">数据说明</h2>
          <button class="close" @click="about.close()" aria-label="关闭数据说明">×</button>
        </div>
        <p>数据来源　<a :href="meta.sourceUrl" target="_blank" rel="noopener">北京市住建委 · 物业项目信息查询 ↗</a></p>
        <p>更新时间　{{ meta.generated || '—' }}</p>
        <h3>小区与物业费</h3>
        <p v-if="meta.withRegime < meta.total * 0.9">数据补抓中，当前已匹配 {{ (meta.withRegime || 0).toLocaleString() }} / {{ (meta.total || 0).toLocaleString() }} 个小区。</p>
        <p v-else>全量 {{ (meta.total || 0).toLocaleString() }} 个小区已从住建委抓取完成，
          <b>{{ (meta.withRegime || 0).toLocaleString() }}</b> 个有业委会/物管会状态、
          <b>{{ (meta.withFee || 0).toLocaleString() }}</b> 个有物业费标准。
        </p>
        <p>无物业费的小区多为<b>酬金制</b>（{{ (meta.feeMode?.酬金制 || 0).toLocaleString() }} 个，费用按实结算、不设固定单价）或尚未申报；
          另有 {{ meta.feeSuspect || 0 }} 个申报值明显异常（&gt;20 元/㎡·月），已在统计中标注并排除均价计算。
        </p>
        <p v-if="meta.withFeeTiers">另有 <b>{{ meta.withFeeTiers.toLocaleString() }}</b> 个小区按房屋性质 / 建筑类型分档登记，
            其中 <b>{{ (meta.withFeeRange || 0).toLocaleString() }}</b> 个各档单价不同
            （如同一小区回迁房 1.0、商品房 2.58），列表里显示<b>区间</b>。
            <b>点小区名</b>可看逐档构成；每行末尾的 ↗ 可直接跳到住建委原页面。
        </p>
        <h3 v-if="meta.withHH">户数与历史挂牌价</h3>
        <p v-if="meta.withHH">
            户数与挂牌参考价来自<b>链家开源小区库</b>（2018/2019 快照，与备案一对一匹配）与
            <b>互联网公开页补查</b>（百科 / 房产平台 / 政府网站，来源见小区详情），
            分别覆盖 {{ (meta.withHH || 0).toLocaleString() }} 与 {{ (meta.withPrice || 0).toLocaleString() }} 个小区，
            挂牌价≠成交价，仅供横向比较。
            带 <b>*</b> 的户数是<b>所在小区合计</b>。该备案只是一个分区/楼栋，网上查不到分区独立户数；
            这类数在合计与地图着色里已按小区去重，只算一次。
        </p>
      </div>
    </dialog>
  </header>
</template>

<script setup>
import { ref } from 'vue'

defineProps({
  view: { type: String, required: true },
  meta: { type: Object, required: true },
  copied: Boolean,
})
defineEmits(['navigate', 'copy'])
const about = ref(null)
const repo = 'https://github.com/YaoZeyuan/beijing-xiaoqu-ditu'
const views = [
  { key: 'map', label: '地图视图' },
  { key: 'list', label: '街道列表' },
  { key: 'data', label: '数据下载' },
  { key: 'fold', label: 'ict作业-1', title: '北京折叠' },
]
</script>

<style scoped>
.site-bar { background: white; border-bottom: 1px solid var(--border-soft); color: var(--text); }
.bar-inner, .brand, .view-tabs, .actions, .actions > * { display: flex; align-items: center; }
.bar-inner { max-width: var(--site-width); margin: auto; padding-inline: var(--gutter); min-height: 72px; gap: clamp(28px, 4.8vw, 92px); }
.brand, .view-tabs button, .actions button { border: 0; background: none; font: inherit; cursor: pointer; }
.brand { gap: 10px; color: var(--text); }
.brand h1 { font-size: clamp(17px, 1.42vw, 22px); white-space: nowrap; font-weight: 700; letter-spacing: .01em; }
.view-tabs { gap: clamp(20px, 2.4vw, 46px); align-self: stretch; }
.view-tabs > * { display: grid; align-items: center; height: 100%; position: relative; font-size: 14px; text-decoration: none; white-space: nowrap; color: var(--text-dim); }
.view-tabs .active { color: var(--accent); font-weight: 700; }
.view-tabs .active::after { content: ''; position: absolute; bottom: -1px; height: 3px; inset-inline: 0; background: var(--accent); }
.actions { margin-left: auto; gap: 18px; }
.actions > * { justify-content: center; color: var(--text-dim); text-decoration: none; white-space: nowrap; min-height: 36px; gap: 6px; }
.actions button { font-size: 13px; }
.actions .share { border: 1px solid var(--border); border-radius: 8px; padding-inline: 13px; }
.actions > *:hover, .view-tabs > *:hover, .actions .done, .dialog-inner a { color: var(--accent); }
.dialog-inner p { font-size: 14px; line-height: 1.85; color: var(--text-dim); margin: 9px 0 0; }
.dialog-inner h3 { font-size: 16px; margin: 20px 0 5px; }
.dialog-inner b { color: var(--text); }
@media (max-width: 1080px) {
  .actions { gap: 10px; }
  .actions span { display: none; }
  .actions .share, .actions > * { border: 0; padding: 0; width: 32px; }
  .actions svg { width: 19px; height: 19px; }
  .bar-inner { gap: 3vw; }
}
@media (max-width: 870px) {
  .bar-inner { display: grid; grid-template-columns: 1fr auto; grid-template-rows: 60px 42px; gap: 0; }
  .view-tabs { grid-row: 2; grid-column: 1 / -1; gap: 8px; justify-content: space-between; }
  .brand svg { width: 32px; height: 32px; }
  .brand { gap: 6px; }
  .actions { gap: 4px; }
}
@media (max-width: 500px) {
  .view-tabs > *, .view-tabs button { font-size: 13px; }
  .actions { gap: 1px; }
}
@media (max-width: 370px) {
  .brand h1 { font-size: 15px; }
  .brand svg { width: 27px; }
  .actions > *, .actions .share { width: 28px; }
  .view-tabs > *, .view-tabs button { font-size: 11.5px; }
}
</style>
