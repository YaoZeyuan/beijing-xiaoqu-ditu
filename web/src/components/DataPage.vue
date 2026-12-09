<template>
  <div class="dp">
    <!-- ── 概述 ── -->
    <section class="dp-hero">
      <div class="hero-txt">
        <h2>数据下载</h2>
        <p>
          这套数据把北京市住建委的<b>住宅小区备案信息</b>和链家的<b>开源小区库</b>对齐了。
          备案有物业费、物业公司、收费方式、业委会状态，但没有户数；链家有户数、楼栋数、经纬度，
          但没有治理信息。两边的小区名还经常对不上——备案记「今家园」，链家叫「宣海家园」。
        </p>
        <p>
          公开数据集提供 <b>CSV 和 JSON</b> 两种格式，中文台账提供 CSV。数据已脱敏，许可为 CC BY 4.0，注明来源即可自由使用。
          备案库里本来没有户数，户数是我们从链家小区库和互联网公开页一条条查来的：
          查到哪一档就标哪一档（<code>AI户数置信度</code> 分 A 政府 / B 官媒 / C 百科 / D 平台互证），
          查不到就留 <code>-</code>，不拿估算值凑数。
        </p>
        <p class="hero-note">
          本站地图上展示的是其中能定位到城区 / 街道的小区，本页给的是备案系统的<b>全量</b>记录，
          包括少数区划信息缺失的项目。
        </p>
      </div>
      <div v-if="meta" class="hero-stats">
        <div class="hs">
          <span class="hs-v">{{ n(meta.stats.备案项目) }}</span>
          <span class="hs-l">备案项目</span>
        </div>
        <div class="hs">
          <span class="hs-v accent">{{ n(meta.stats.已匹配) }}</span>
          <span class="hs-l">已匹配 {{ meta.stats.匹配率 }}%</span>
        </div>
        <div class="hs">
          <span class="hs-v">{{ n(meta.stats.去重小区) }}</span>
          <span class="hs-l">去重小区</span>
        </div>
        <div class="hs">
          <span class="hs-v">{{ n(meta.stats.未匹配) }}</span>
          <span class="hs-l">未匹配</span>
        </div>
        <div v-if="meta.stats.户数覆盖率 != null" class="hs">
          <span class="hs-v accent">{{ meta.stats.户数覆盖率 }}%</span>
          <span class="hs-l">户数可得 {{ n(meta.stats.有户数备案) }}</span>
        </div>
      </div>
    </section>

    <div v-if="!ds" class="dp-loading">正在读取数据清单…</div>

    <template v-else>
      <!-- ── 文件分组 ── -->
      <section v-for="g in ds.groups" :key="g.key" class="dp-group">
        <div class="dg-head">
          <span class="dg-tag" :class="g.key">{{ g.key }}</span>
          <h3>{{ g.title }}</h3>
          <span class="dg-desc">{{ g.desc }}</span>
        </div>

        <div class="dg-grid">
          <article v-for="it in g.items" :key="it.name" class="card">
            <div class="c-top">
              <code class="c-path">{{ it.local ? 'data/' + it.csv : g.key + '/' + it.name }}</code>
              <span class="c-size">{{ it.jsonSize ? it.csvSize + ' / ' + it.jsonSize : it.csvSize + ' · 仅 CSV' }}</span>
            </div>
            <h4>{{ it.title }}</h4>
            <p class="c-desc">{{ it.desc }}</p>
            <div class="c-meta">
              <span><b>{{ n(it.rows) }}</b> 行</span>
              <span><b>{{ it.fields }}</b> 字段</span>
            </div>
            <div class="c-actions">
              <a class="dl" :href="url(it.csv, it.local)" :download="it.local ? it.name + '.csv' : null" target="_blank" rel="noopener">
                <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="M12 3v12m0 0l-4-4m4 4l4-4M4 19h16" stroke-linecap="round" stroke-linejoin="round"/>
                </svg>
                CSV
              </a>
              <a v-if="it.json" class="dl ghost" :href="url(it.json)" target="_blank" rel="noopener">
                <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="M12 3v12m0 0l-4-4m4 4l4-4M4 19h16" stroke-linecap="round" stroke-linejoin="round"/>
                </svg>
                JSON
              </a>
            </div>
          </article>
        </div>
      </section>

      <!-- ── 用法 ── -->
      <section class="dp-usage">
        <h3>怎么用</h3>
        <div class="usage-grid">
          <div class="u-block">
            <div class="u-head">
              <div class="u-label">做统计 → 用 <code>processed/xiaoqu</code></div>
              <button class="copy" type="button" @click="copyCode">
                {{ copied ? '已复制' : '复制代码' }}
              </button>
            </div>
            <pre class="code"><code>import pandas as pd

df = pd.read_csv(
    'processed/xiaoqu.csv',
    encoding='utf-8-sig',
)

# 先过滤掉登记残缺的记录，否则成立率会被压低一半
ok = df[
    (df['备案登记完整'] == '是')
    &amp; (df['是否住宅'] == '是')
]

print(ok['业委会状态'].value_counts(normalize=True))</code></pre>
          </div>

          <div class="u-side">
            <div class="u-tip">
              <span class="tip-k">想自己重跑匹配</span>
              <p>用 <code>raw/</code> 下三份数据即可。<code>processed/matched</code> 里记了每条匹配用的是哪个规则，可以对照复核。</p>
            </div>
            <div class="u-tip">
              <span class="tip-k">想看某个小区为什么这么对</span>
              <p>在 <code>processed/matched</code> 里按 <code>project_no</code> 搜，看 <code>匹配方式</code> 与 <code>置信度</code>。</p>
            </div>
            <div class="u-tip">
              <span class="tip-k">CSV 编码</span>
              <p>全部 UTF-8 BOM，Excel 双击打开不乱码；pandas 用 <code>encoding='utf-8-sig'</code>。</p>
            </div>
            <div class="u-tip">
              <span class="tip-k">JSON 结构</span>
              <p><code>{ meta, count, data }</code>，<code>data</code> 是对象数组，<code>meta</code> 里带每个字段的说明。</p>
            </div>
          </div>
        </div>
      </section>

      <!-- ── 口径 ── -->
      <section class="dp-caveat">
        <h3>引用数字前请先看这四条</h3>
        <ol>
          <li>
            <b>先过滤 <code>备案登记完整 = 是</code></b>
            备案库里有 19% 的记录只填了项目名、区、街道和收费方式，地址、物业公司、物业费明细全空，
            业委会状态清一色「均未成立」。这批残缺记录 <b>75% 集中在酬金制上</b>（包干制只有 3%）。
            不过滤会得出「酬金制小区几乎不成立业委会」的假结论——过滤后两者没有差异。
          </li>
          <li>
            <b>户数分两列，先看口径再用</b>
            链家匹配到 {{ n(meta.stats.户数链家) }} 条（2018 / 2019 两期交叉核对，92% 一致），
            互联网补查 {{ n(meta.stats.户数补查) }} 条（<code>AI户数置信度</code> 分 A 政府 / B 官媒 / C 百科 / D 平台互证），
            合计覆盖 {{ n(meta.stats.有户数备案) }} 条（{{ meta.stats.户数覆盖率 }}%）。
            其中 {{ n(meta.stats.户数整小区共用) }} 条的 <code>AI户数口径</code> 是「整小区合计·分区未拆」——
            多条备案共用一个小区总数，求和前必须按 <code>链家id</code> 去重。
          </li>
          <li>
            <b><code>链家为聚合页 = 是</code> 的户数是合计值</b>
            链家把多个院落合成一条展示时，户数是整片街区的合计。做户数分析务必用
            <code>xiaoqu</code> 这张去重后的表，不要用 <code>matched</code>。
          </li>
          <li>
            <b>剔除非住宅</b>
            <code>是否住宅 = 否</code> 的是写字楼、商场，做住宅分析要排除。
          </li>
        </ol>

        <div v-if="meta" class="sample">
          <div class="s-head">按上面四条口径，只看登记完整的住宅小区</div>
          <div class="s-row">
            <div class="s-item">
              <span class="s-v">{{ n(meta.regime.样本) }}</span>
              <span class="s-l">样本小区</span>
            </div>
            <div class="s-item">
              <span class="s-v green">{{ meta.regime.业委会率 }}%</span>
              <span class="s-l">业委会 {{ n(meta.regime.业委会) }}</span>
            </div>
            <div class="s-item">
              <span class="s-v orange">{{ meta.regime.物管会率 }}%</span>
              <span class="s-l">物管会 {{ n(meta.regime.物管会) }}</span>
            </div>
            <div class="s-item">
              <span class="s-v red">{{ (100 - meta.regime.业委会率 - meta.regime.物管会率).toFixed(1) }}%</span>
              <span class="s-l">均未成立 {{ n(meta.regime.均未成立) }}</span>
            </div>
          </div>
          <div class="s-foot">数字随数据更新变化，正式引用前请自己重算。</div>
        </div>
      </section>

      <!-- ── 底部操作 ── -->
      <section class="dp-foot">
        <a class="fbtn" :href="ds.meta.browseBase" target="_blank" rel="noopener">
          <svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true">
            <path fill="currentColor" d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0 0 16 8c0-4.42-3.58-8-8-8Z"/>
          </svg>
          在 GitHub 查看完整数据集
        </a>
        <a class="fbtn ghost" :href="url('dictionary.csv')" target="_blank" rel="noopener">
          字段字典 dictionary.csv
        </a>
        <a class="fbtn ghost" :href="url('manifest.json')" target="_blank" rel="noopener">
          数据清单 manifest.json
        </a>
        <span class="f-note">
          CC BY 4.0 · 更新于 {{ ds.meta.generated }} · 数据来自北京市住建委公开页面与链家开源小区库
        </span>
      </section>
    </template>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'

const ds = ref(null)
const copied = ref(false)
const meta = computed(() => ds.value?.meta || null)

function n(v) {
  return (v ?? 0).toLocaleString()
}

// raw.githubusercontent.com 直连，点开即下载/预览；local 为站内自带的文件（中文台账）
function url(p, local) {
  if (local) return `${import.meta.env.BASE_URL}data/${p}`
  const base = ds.value?.meta?.rawBase || ''
  return base + p
}

const SAMPLE = `import pandas as pd

df = pd.read_csv(
    'processed/xiaoqu.csv',
    encoding='utf-8-sig',
)

# 先过滤掉登记残缺的记录，否则成立率会被压低一半
ok = df[
    (df['备案登记完整'] == '是')
    & (df['是否住宅'] == '是')
]

print(ok['业委会状态'].value_counts(normalize=True))`

async function copyCode() {
  try {
    await navigator.clipboard.writeText(SAMPLE)
  } catch (e) {
    return
  }
  copied.value = true
  setTimeout(() => { copied.value = false }, 1600)
}

onMounted(async () => {
  try {
    const res = await fetch(`${import.meta.env.BASE_URL}data/dataset.json`)
    ds.value = await res.json()
  } catch (e) {
    console.error('dataset.json 加载失败', e)
  }
})
</script>

<style scoped>
.dp {
  display: grid;
  gap: clamp(24px, 4vw, 44px);
  padding-bottom: 32px;
}

.dp-hero, .dp-usage, .dp-caveat, .card {
  background: var(--panel);
  border: 1px solid var(--border-soft);
  border-radius: var(--radius);
}

.dp-hero {
  display: grid;
  grid-template-columns: minmax(0, 1.6fr) minmax(260px, 1fr);
  align-items: center;
  gap: clamp(22px, 4vw, 54px);
  padding: clamp(20px, 3vw, 38px);
}
.hero-txt h2 {
  font-size: clamp(26px, 3vw, 40px);
  font-weight: 700;
  line-height: 1.2;
  letter-spacing: -0.035em;
  margin-bottom: 16px;
}
.hero-txt p { max-width: 64ch; color: var(--text-dim); line-height: 1.75; }
.hero-txt p + p { margin-top: 10px; }
.hero-txt b { color: var(--text); font-weight: 650; }
.hero-txt .hero-note {
  border-left: 2px solid var(--accent-2);
  padding-left: 12px;
  margin-top: 16px;
  font-size: 13px;
}

.hero-stats {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1px;
  border: 1px solid var(--border-soft);
  border-radius: 10px;
  overflow: hidden;
  background: var(--border-soft);
}
.hs {
  display: flex;
  flex-direction: column;
  gap: 2px;
  background: var(--panel-2);
  padding: 13px 16px;
}
.hs:last-child:nth-child(odd) { grid-column: 1 / -1; }
.hs-v, .s-v {
  font-size: clamp(21px, 2.4vw, 30px);
  font-weight: 650;
  font-variant-numeric: tabular-nums;
  line-height: 1.2;
}
.hs-v.accent { color: var(--accent); }
.hs-l, .s-l { font-size: 12px; color: var(--text-dim); }
.dp-loading { color: var(--text-dim); padding: 12px 4px; }

.dp-group { display: grid; gap: 14px; }
.dg-head {
  display: flex;
  align-items: baseline;
  gap: 8px 12px;
  flex-wrap: wrap;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--border);
}
.dg-head h3, .dp-usage h3, .dp-caveat h3 {
  font-size: clamp(18px, 1.7vw, 22px);
  line-height: 1.3;
  font-weight: 650;
}
.dg-tag {
  font: 600 11px/1.5 ui-monospace, Consolas, monospace;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  padding: 2px 7px;
  border-radius: 4px;
  background: var(--panel-2);
  color: var(--text-dim);
}
.dg-tag.processed { background: var(--panel-3); color: var(--accent); }
.dg-tag.release { background: #fff1e5; color: var(--orange); }
.dg-desc { font-size: 13px; color: var(--text-dim); }

.dg-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
}
.card {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
  padding: 16px;
  transition: border-color 0.15s ease;
}
.card:hover, .card:focus-within { border-color: var(--border); }
.c-top {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 2px 10px;
}
.c-path {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  overflow-wrap: anywhere;
}
.c-path, .c-size { color: var(--text-faint); font-size: 12px; }
.c-size { font-variant-numeric: tabular-nums; }
.card h4 { font-size: 16px; line-height: 1.35; font-weight: 650; }
.c-desc { color: var(--text-dim); font-size: 13px; line-height: 1.65; flex: 1; }
.c-meta { display: flex; gap: 14px; font-size: 12px; color: var(--text-dim); }
.c-meta b { color: var(--text); font-weight: 650; font-variant-numeric: tabular-nums; }

.c-actions {
  display: flex;
  gap: 8px;
  margin-top: 4px;
  padding-top: 12px;
  border-top: 1px solid var(--border-soft);
}
.dl, .fbtn, .copy {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  min-height: 38px;
  padding: 6px 12px;
  border: 1px solid var(--accent);
  border-radius: 7px;
  color: #fff;
  background: var(--accent);
  font: inherit;
  font-size: 13px;
  font-weight: 600;
  text-decoration: none;
  transition: background 0.15s ease, border-color 0.15s ease, color 0.15s ease;
}
.dl { flex: 1; }
.dl:hover, .fbtn:hover { background: var(--text); border-color: var(--text); }
.dl.ghost, .fbtn.ghost, .copy {
  border-color: var(--border);
  color: var(--accent);
  background: var(--panel-2);
}
.dl.ghost:hover, .fbtn.ghost:hover, .copy:hover { border-color: var(--accent); background: var(--panel-3); }
.copy { cursor: pointer; white-space: nowrap; }
.dl:focus-visible, .fbtn:focus-visible, .copy:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.dp-usage, .dp-caveat { padding: clamp(16px, 3vw, 28px); }
.dp-usage h3, .dp-caveat h3 { margin-bottom: 16px; }
.usage-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr);
  align-items: start;
  gap: clamp(16px, 3vw, 28px);
}
.u-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 8px;
  flex-wrap: wrap;
}
.u-label { font-size: 13px; color: var(--text-dim); }
.hero-txt code, .u-label code, .u-side code, .dp-caveat code {
  font: 0.95em ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  color: var(--accent);
  background: var(--panel-3);
  padding: 1px 4px;
  border-radius: 3px;
  overflow-wrap: anywhere;
}
.code {
  background: var(--panel-2);
  border: 1px solid var(--border-soft);
  border-radius: 8px;
  padding: 12px 14px;
  overflow-x: auto;
  color: var(--text);
  font: 12px/1.75 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
}
.code code { font: inherit; }
.u-side { display: grid; gap: 10px; }
.u-tip:not(:last-child) { padding-bottom: 10px; border-bottom: 1px solid var(--border-soft); }
.tip-k { color: var(--text); font-size: 14px; font-weight: 650; }
.u-tip p { font-size: 13px; color: var(--text-dim); line-height: 1.65; margin-top: 3px; }

.dp-caveat ol {
  list-style: none;
  counter-reset: cv;
  display: grid;
  gap: 12px;
}
.dp-caveat li {
  counter-increment: cv;
  position: relative;
  padding-left: 31px;
  font-size: 14px;
  color: var(--text-dim);
  line-height: 1.7;
}
.dp-caveat li::before {
  content: counter(cv);
  position: absolute;
  left: 0;
  top: 2px;
  width: 22px;
  height: 22px;
  display: grid;
  place-items: center;
  border-radius: 5px;
  background: #fff1e5;
  color: var(--orange);
  font-size: 12px;
  font-weight: 700;
}
.dp-caveat li b { color: var(--text); font-weight: 650; }
.dp-caveat li > b:first-child { display: block; }

.sample { margin-top: 18px; border-top: 1px solid var(--border-soft); padding-top: 14px; }
.s-head { font-size: 13px; color: var(--text-dim); margin-bottom: 10px; }
.s-row { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }
.s-item { display: flex; flex-direction: column; gap: 4px; }
.s-v.green { color: var(--green); }
.s-v.orange { color: var(--orange); }
.s-v.red { color: var(--red); }
.s-foot { font-size: 12px; color: var(--text-faint); margin-top: 10px; }

.dp-foot {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  padding-top: 18px;
  border-top: 1px solid var(--border);
}
.f-note { flex-basis: 100%; margin-top: 3px; font-size: 12px; color: var(--text-faint); }

@media (max-width: 1100px) {
  .dg-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 720px) {
  .dp-hero, .dg-grid, .usage-grid { grid-template-columns: minmax(0, 1fr); }
  .hs { padding: 12px; }
  .dg-desc { flex-basis: 100%; }
  .s-row { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .dl, .fbtn, .copy { min-height: 44px; }
}
</style>
