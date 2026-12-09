<template>
  <figure ref="stage" class="landscape" :aria-label="description">
    <canvas ref="sky" class="sky" aria-hidden="true" />
    <div class="terrain">
      <canvas ref="surface" aria-hidden="true" />
      <div v-for="marker in markers" :key="marker.side" :class="['site-label', marker.side, { below: marker.below }]"
        :style="{ left: marker.x + 'px', top: marker.y + 'px' }">
        <span>{{ marker.site.district }} · {{ marker.site.name }}</span>
        <strong>{{ (marker.site.price / 10000).toFixed(2) }}</strong> 万元/㎡
      </div>
    </div>
  </figure>
</template>

<script setup>
import { computed, onMounted, onBeforeUnmount, ref, watch } from 'vue'
import { drawLandscape, drawSky } from '../utils/priceLandscape'

const props = defineProps({ pair: { type: Object, required: true } })
const stage = ref(null)
const sky = ref(null)
const surface = ref(null)
const markers = ref([])
const description = computed(() => `同一物业费下的两座山，山高随历史参考均价变化。高处是${props.pair.a.name}，低处是${props.pair.b.name}。`)
let observer
let frame

function prepare(canvas, width, height) {
  const density = Math.min(2, window.devicePixelRatio || 1)
  canvas.width = Math.round(width * density)
  canvas.height = Math.round(height * density)
  const ctx = canvas.getContext('2d')
  ctx.scale(density, density)
  return ctx
}

function redraw() {
  const { width, height } = stage.value.getBoundingClientRect()
  if (!width || !height) return
  drawSky(prepare(sky.value, width, height), width, height)
  markers.value = drawLandscape(prepare(surface.value, width, height), width, height, props.pair)
}

function resize() {
  cancelAnimationFrame(frame)
  frame = requestAnimationFrame(redraw)
}

onMounted(() => {
  redraw()
  observer = new ResizeObserver(resize)
  observer.observe(stage.value)
})
watch(() => props.pair, () => {
  redraw()
  if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
    surface.value.animate([{ opacity: 0.45 }, { opacity: 1 }], { duration: 420 })
  }
})
onBeforeUnmount(() => {
  cancelAnimationFrame(frame)
  observer.disconnect()
})
</script>

<style scoped>
.landscape, canvas { display: block; width: 100%; height: 100%; }
.landscape { position: relative; overflow: hidden; pointer-events: none; }
.terrain, .sky { position: absolute; inset: 0; }
@media (prefers-reduced-motion: no-preference) {
  .sky { transform: translate3d(0, calc(var(--drift, 0px) * .72), 0); }
  .terrain { transform: translate3d(0, calc(var(--drift, 0px) * .18), 0); }
}
.site-label {
  position: absolute;
  transform: translate(-50%, -100%);
  text-align: center;
  color: var(--pine);
  font-size: 12px;
  line-height: 1.35;
  width: max-content;
  max-width: min(220px, 22vw);
  text-shadow: 0 0 4px var(--paper), 0 0 6px var(--paper);
}
.site-label.below {
  transform: translate(-50%, 0);
  background: var(--paper);
  padding: 5px 12px;
}
.site-label span {
  display: block;
  font-weight: 600;
  letter-spacing: .04em;
  text-wrap: balance;
}
.site-label strong {
  font: 500 clamp(24px, 2.2vw, 36px)/1.2 var(--number);
  letter-spacing: -.025em;
}
@media (max-width: 680px) {
  .site-label { max-width: 39vw; font-size: 10px; }
  .site-label strong { font-size: 21px; }
}
@media (orientation: landscape) and (max-width: 680px) and (max-height: 500px) {
  .site-label strong { font-size: 17px; line-height: 1; }
}
</style>
