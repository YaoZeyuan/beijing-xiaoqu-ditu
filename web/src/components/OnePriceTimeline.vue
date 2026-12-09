<template>
  <div class="timeline">
    <div class="timeline-head">
      <div class="timeline-status">
        <label for="built-through">{{ yearLabel }}</label>
        <span>{{ countLabel }} 个小区</span>
      </div>
      <button
        class="timeline-button"
        type="button"
        :aria-label="playing ? '暂停年代播放' : '播放建成年代'"
        @click="togglePlayback"
      >
        <i class="timeline-icon" :class="{ paused: playing }" aria-hidden="true"></i>
        {{ playing ? '暂停' : '播放' }}
      </button>
    </div>
    <input
      id="built-through"
      class="timeline-range"
      type="range"
      :value="modelValue"
      :min="FIRST_YEAR"
      :max="allYears"
      step="1"
      aria-label="显示截至哪一年建成的小区"
      :aria-valuetext="yearLabel"
      @input="setYear"
    />
    <div class="timeline-scale" aria-hidden="true"><span>1980</span><span>2000</span><span>全部</span></div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'

const props = defineProps({
  modelValue: { type: Number, required: true },
  allYears: { type: Number, required: true },
  count: { type: Number, required: true },
  active: { type: Boolean, default: true },
})
const emit = defineEmits(['update:modelValue'])

const FIRST_YEAR = 1980
const PLAYBACK_DELAY = 500
const formatNumber = new Intl.NumberFormat('zh-CN').format
const yearLabel = computed(() => props.modelValue === props.allYears ? '全部年代' : `截至 ${props.modelValue} 年`)
const countLabel = computed(() => formatNumber(props.count))
const playing = ref(false)
let timer

function pause() {
  if (!playing.value) return
  window.clearInterval(timer)
  playing.value = false
}

function togglePlayback() {
  if (playing.value) {
    pause()
    return
  }
  if (!props.active || document.hidden) return

  if (props.modelValue >= props.allYears) emit('update:modelValue', FIRST_YEAR)
  playing.value = true
  timer = window.setInterval(() => {
    const year = Math.min(props.modelValue + 1, props.allYears)
    emit('update:modelValue', year)
    if (year === props.allYears) pause()
  }, PLAYBACK_DELAY)
}

function setYear(event) {
  pause()
  emit('update:modelValue', event.target.valueAsNumber)
}

function pauseWhenHidden() {
  if (document.hidden) pause()
}

watch(() => props.active, active => {
  if (!active) pause()
})

onMounted(() => document.addEventListener('visibilitychange', pauseWhenHidden))
onUnmounted(() => {
  pause()
  document.removeEventListener('visibilitychange', pauseWhenHidden)
})
</script>

<style scoped>
.timeline-head, .timeline-status, .timeline-scale {
  display: flex;
  align-items: center;
}

.timeline-head, .timeline-scale {
  justify-content: space-between;
}

.timeline-head { gap: 8px; }

.timeline-status {
  flex-wrap: wrap;
  gap: 0 10px;
  font-size: 13px;
  color: #d3dfd4;
}

.timeline-status label {
  font-size: 16px;
  font-weight: 600;
  color: var(--paper, #f4f1e7);
}

.timeline-button {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-height: 44px;
  padding: 0 12px;
  background: transparent;
  border: 1px solid #bed1bd9c;
  border-radius: 0;
  color: var(--paper, #f4f1e7);
  white-space: nowrap;
  font-family: inherit;
  font-size: 13px;
  cursor: pointer;
}

.timeline-button:hover { background: var(--pine, #103b32); }

.timeline-button:focus-visible, .timeline-range:focus-visible {
  outline: 2px solid #ff9c71;
  outline-offset: 3px;
}

.timeline-icon {
  display: block;
  width: 0;
  height: 0;
  border-width: 5px 0 5px 8px;
  border-style: solid;
  border-color: transparent transparent transparent currentColor;
}

.timeline-icon.paused {
  width: 8px;
  height: 10px;
  border-width: 0 2px;
  border-color: currentColor;
}

.timeline-range {
  display: block;
  width: 100%;
  min-height: 32px;
  margin: 3px 0 0;
  accent-color: #ff885f;
  cursor: pointer;
}

.timeline-scale {
  color: #d3dfd4;
  font: 12px/1.4 var(--mono, monospace);
}
</style>
