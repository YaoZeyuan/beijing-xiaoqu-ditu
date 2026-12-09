<template>
  <main class="artwork" @wheel="handleWheel" @pointerdown="stopMotion">
    <header class="masthead">
      <div class="wrap masthead-row">
        <a href="#one-price" class="wordmark" aria-label="同价之城，回到开头">
          <i aria-hidden="true"></i>ONE PRICE
        </a>
        <nav v-if="data" aria-label="作品导览">
          <a href="#fees">物业费分布</a>
          <a href="#compare">小区对照</a>
          <a href="#atlas">年代地图</a>
          <div class="page-controls" role="group" aria-label="作品翻页">
            <button :disabled="index === 0" aria-label="上一屏" title="上一屏（←）" @click="turn(-1)">←</button>
            <span aria-live="polite">{{ index + 1 }} / {{ total }}</span>
            <button :disabled="index + 1 === total" aria-label="下一屏" title="下一屏（→）" @click="turn(1)">→</button>
          </div>
          <button v-if="canExpand" class="expand" type="button" @click="toggleFullscreen"
            :aria-label="fullscreen ? '退出全屏' : '全屏观看'" :title="fullscreen ? '退出全屏' : '全屏观看'">
            <i aria-hidden="true" :class="{ inward: fullscreen }"></i>
          </button>
        </nav>
      </div>
    </header>

    <div v-if="!data" class="wrap load-state" role="status">
      <h1>同价之城</h1>
      <p>{{ failed ? '暂时无法加载小区数据。' : '正在绘制北京的价格剖面…' }}</p>
      <button v-if="failed" type="button" class="outline" @click="load">重新加载</button>
    </div>

    <div v-else ref="pages" class="pages" @scroll="syncPage">
      <section id="one-price" class="cover" aria-labelledby="work-title">
        <div class="panorama">
          <div class="wrap introduction">
            <p class="eyebrow">北京住宅价格图谱</p>
            <h1 id="work-title">同价之城</h1>
            <p class="lead">交着一样的物业费，我们住在怎样的北京？</p>
            <a href="#fees" class="enter"><span aria-hidden="true">↓</span> 向下探索</a>
          </div>
          <div class="landscape-slot"><PriceLandscape :pair="pair" /></div>
        </div>
        <div class="readout">
          <div class="wrap readout-inner">
            <div><span>相同物业费</span><strong>{{ fee }}</strong><small>元/㎡·月</small></div>
            <div><span>两地房价之比</span><strong>{{ pair.gap.toFixed(2) }}</strong><small>倍</small></div>
            <button class="outline" @click="switchPair(1)"><i aria-hidden="true">↻</i> 换一组</button>
          </div>
        </div>
      </section>

      <section id="fees" class="wrap spread" aria-labelledby="fees-heading">
        <div class="prose">
          <p class="eyebrow">一平方米的月账单</p>
          <h2 id="fees-heading">我们每个月，<br />付了多少钱？</h2>
          <p>在北京的 {{ number(summary.feeSampleCount) }} 个住宅小区里，一半小区的物业费每月每平方米不超过 {{ summary.feeMedian.toFixed(2) }} 元。</p>
          <p>如果把这些小区按物业费排成一列，站在同一个位置的居民，买房时花的钱也接近吗？</p>
        </div>
        <OnePricePlot kind="fees" :data="data" :fee="group.fee" />
      </section>

      <section id="compare" class="comparison" aria-labelledby="compare-heading">
        <div class="wrap">
          <div class="compare-intro">
            <div>
              <p class="eyebrow">同价小区对照</p>
              <h2 id="compare-heading">同一笔物业费，两种房价。</h2>
            </div>
            <OnePriceFeeSlider v-model="groupIndex" :groups="data.groups" />
          </div>
          <div class="band">
            <div class="band-intro" aria-live="polite">
              <h3>{{ group.n }} 个小区同交 {{ fee }} 元</h3>
              <p>把房价从低到高排开，第 90 百分位是第 10 百分位的 <b>{{ group.idi.toFixed(2) }} 倍</b>。</p>
            </div>
            <dl class="quantiles" aria-label="档内历史参考均价百分位">
              <div v-for="row in quantiles" :key="row.key">
                <dt>{{ row.key }}</dt>
                <dd>
                  <span class="track"><i :style="{ width: row.price / group.p90 * 100 + '%' }"></i></span>
                  <span>{{ (row.price / 10000).toFixed(2) }} 万/㎡</span>
                </dd>
              </div>
            </dl>
          </div>

          <div class="diptych" aria-live="polite">
            <article v-for="card in cards" :key="card.id" class="record">
              <div class="site-line"><b>{{ card.id }}</b> {{ card.site.district }}</div>
              <h3>{{ card.site.name }}</h3>
              <p class="price-title">历史参考均价</p>
              <p class="unit-price"><strong>{{ number(card.site.price) }}</strong> 元/㎡</p>
              <dl class="facts">
                <div><dt>建成年份</dt><dd>{{ card.site.year ? card.site.year + ' 年' : '未知' }}</dd></div>
                <div><dt>规模</dt><dd>{{ card.site.households ? number(card.site.households) + ' 户' : '未知' }}</dd></div>
                <div><dt>物业费</dt><dd>{{ fee }} 元/㎡·月</dd></div>
              </dl>
            </article>
          </div>
          <div class="pair-nav">
            <p>同为每月 {{ fee }} 元/㎡，A 的房价是 B 的 <b>{{ pair.gap.toFixed(2) }} 倍</b>。</p>
            <div class="pair-switch">
              <button @click="switchPair(-1)" aria-label="上一组小区">←</button>
              <span>{{ pairIndex + 1 }} / {{ group.pairs.length }}</span>
              <button @click="switchPair(1)" aria-label="下一组小区">→</button>
            </div>
          </div>
          <button class="method-link" @click="method.showModal()">这 {{ number(summary.pairCount) }} 组对照是怎么挑的？</button>
          <dialog ref="method" class="method" aria-labelledby="method-heading">
            <h3 id="method-heading">同价小区的配对方式</h3>
            <p>物业费精确到分。至少有 {{ summary.groupMinSize }} 个小区的同价档共 {{ summary.groupCount }} 档。每档取房价最高和最低的各 {{ summary.extremesPerSide }} 个小区，两两配对，展示这一档的两端。</p>
            <p>横条给出全档的第 10、50、90 百分位房价，中间一条是中位数。同价不同命指数（IDI）取 P90 ÷ P10，用来衡量整档的房价差距。</p>
            <button class="outline" @click="method.close()">关闭</button>
          </dialog>
        </div>
      </section>

      <section id="scatter" class="wrap spread" aria-labelledby="dots-heading">
        <div class="prose">
          <p class="eyebrow">物业费与历史房价</p>
          <h2 id="dots-heading">一条竖线，<br />穿过多少种生活？</h2>
          <p>每个点是一座小区。沿橙色竖线向上看，这 {{ group.n }} 个小区每月每平方米都交 {{ fee }} 元，买下一平方米的价格却各不相同。</p>
          <p>{{ number(summary.priceSampleCount) }} 个小区的两种价格呈弱正相关，皮尔逊相关系数为 {{ summary.correlation.toFixed(2) }}。</p>
        </div>
        <OnePricePlot kind="scatter" :data="data" :fee="group.fee" />
      </section>

      <section id="atlas" class="atlas" aria-labelledby="atlas-heading">
        <div class="wrap spread">
          <div class="prose">
            <p class="eyebrow">北京 · 小区分布</p>
            <h2 id="atlas-heading">回到它们<br />建成的那一年。</h2>
            <p>沿时间轴看小区如何散落在城里。圆环标出了刚才比较的两处住址。</p>
            <div class="map-modes" role="group" aria-label="地图着色指标">
              <button :aria-pressed="mode === 'year'" @click="mode = 'year'">按建成年代</button>
              <button :aria-pressed="mode === 'price'" @click="mode = 'price'">按房价</button>
            </div>
            <OnePriceTimeline v-model="cutoff" :all-years="allYears" :count="visibleCount"
              :active="currentPage === 'atlas'" />
          </div>
          <figure class="atlas-figure">
            <div class="map-canvas">
              <OnePriceMap :points="data.points" :pair="pair" :year="year" :mode="mode" />
            </div>
            <figcaption>
              <span>{{ mode === 'year' ? '1980 年及以前' : '1 万/㎡及以下' }}</span>
              <i></i>
              <span>{{ mode === 'year' ? '2020 年及以后' : '16 万/㎡及以上' }}</span>
              <span v-if="mode === 'year' && year === null" class="unknown">年代未知</span>
            </figcaption>
          </figure>
        </div>
      </section>

      <section id="question" class="wrap question" aria-labelledby="last-question">
        <p class="eyebrow">每月每平方米，都是 {{ fee }} 元</p>
        <h2 id="last-question">你会住在哪一边？</h2>
        <p class="choices"><span>{{ pair.a.name }}</span><i aria-hidden="true"></i><span>{{ pair.b.name }}</span></p>
        <a class="outline" href="#compare">回看两座小区 ↑</a>
      </section>
      <footer id="end" class="colophon">
        <div class="wrap">
          <p>同价之城，<br />不同生活。</p>
          <a href="#one-price">回到开头 ↑</a>
        </div>
      </footer>
    </div>
  </main>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import PriceLandscape from './PriceLandscape.vue'
import OnePricePlot from './OnePricePlot.vue'
import OnePriceMap from './OnePriceMap.vue'
import OnePriceFeeSlider from './OnePriceFeeSlider.vue'
import OnePriceTimeline from './OnePriceTimeline.vue'
import { useOnePricePages } from '../utils/useOnePricePages'

const { pages, index, total, currentPage, syncPage, turn, handleWheel, stopMotion } = useOnePricePages()
const method = ref(null)
const data = shallowRef(null)
const failed = ref(false)
const groupIndex = ref(0)
const pairIndex = ref(0)
const mode = ref('year')
const allYears = 2021
const cutoff = ref(allYears)
const year = computed(() => cutoff.value === allYears ? null : cutoff.value)
const visibleCount = computed(() => data.value.points.filter(([, , built, lng, lat]) =>
  lng && lat && (year.value === null || (built && built <= year.value))).length)
const summary = computed(() => data.value.summary)
const group = computed(() => data.value.groups[groupIndex.value])
const fee = computed(() => group.value.fee.toFixed(2))
const pair = computed(() => group.value.pairs[pairIndex.value])
const cards = computed(() => [{ id: 'A', site: pair.value.a }, { id: 'B', site: pair.value.b }])
const quantiles = computed(() => [10, 50, 90].map(p => ({
  key: 'P' + p, price: group.value['p' + p],
})))
const number = new Intl.NumberFormat('zh-CN').format
const originalTitle = document.title
const canExpand = ref(document.fullscreenEnabled)
const fullscreen = ref(false)
const request = new AbortController()

watch(groupIndex, () => { pairIndex.value = 0 })

function switchPair(direction) {
  const count = group.value.pairs.length
  pairIndex.value = (pairIndex.value + count + direction) % count
}

function syncFullscreen() {
  fullscreen.value = Boolean(document.fullscreenElement)
}

async function toggleFullscreen() {
  try {
    if (document.fullscreenElement) await document.exitFullscreen()
    else await document.documentElement.requestFullscreen()
  } catch {
    canExpand.value = false
  }
}

async function load() {
  failed.value = false
  try {
    const response = await fetch(import.meta.env.BASE_URL + 'data/one-price.json', { signal: request.signal })
    if (!response.ok) throw new Error('数据加载失败')
    const payload = await response.json()
    if (!payload.groups?.length || !payload.points?.length) throw new Error('缺少样本')
    const initial = payload.groups.findIndex(item => item.fee === payload.summary.defaultFee)
    groupIndex.value = Math.max(0, initial)
    data.value = payload
  } catch {
    if (!request.signal.aborted) failed.value = true
    return
  }
  await nextTick()
  const target = document.getElementById(window.location.hash.slice(1))
  target?.scrollIntoView({ behavior: 'instant' })
  syncPage()
}

onMounted(() => {
  document.title = '同价之城 · One Price'
  document.addEventListener('fullscreenchange', syncFullscreen)
  syncFullscreen()
  load()
})
onBeforeUnmount(() => {
  request.abort()
  document.removeEventListener('fullscreenchange', syncFullscreen)
  document.title = originalTitle
})
</script>

<style scoped src="./OnePriceView.css"></style>
