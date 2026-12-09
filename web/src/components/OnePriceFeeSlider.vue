<template>
  <div class="fee-slider">
    <div class="readout">
      <label :for="sliderId">选择物业费</label>
      <span><strong>{{ feeText }}</strong> 元/㎡·月</span>
    </div>
    <div class="controls">
      <button type="button" aria-label="降低一档物业费" :disabled="groupIndex <= 0" @click="groupIndex--">−</button>
      <input
        :id="sliderId"
        v-model.number="groupIndex"
        type="range"
        min="0"
        :max="lastIndex"
        step="1"
        :disabled="lastIndex === 0"
        :aria-valuetext="`${feeText} 元/㎡·月`"
        :style="{ '--progress': progress }"
      />
      <button type="button" aria-label="提高一档物业费" :disabled="groupIndex >= lastIndex" @click="groupIndex++">+</button>
    </div>
  </div>
</template>

<script setup>
import { computed, useId } from 'vue'

const props = defineProps({ groups: { type: Array, required: true } })
const groupIndex = defineModel({ type: Number, required: true })
const sliderId = useId()
const lastIndex = computed(() => Math.max(0, props.groups.length - 1))
const feeText = computed(() => props.groups[groupIndex.value]?.fee.toFixed(2) ?? '—')
const progress = computed(() => `${lastIndex.value ? groupIndex.value / lastIndex.value * 100 : 0}%`)
</script>

<style scoped>
.fee-slider {
  --slider-track: #19413538;
  width: min(100%, 320px);
  color: var(--pine, #103b32);
  line-height: 1.2;
}

.readout {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 5px;
  font-size: 13px;
}

.readout strong {
  margin-right: 3px;
  color: var(--rust, #b83e20);
  font-size: 22px;
  font-variant-numeric: tabular-nums;
}

.controls {
  display: grid;
  grid-template-columns: 40px minmax(0, 1fr) 40px;
  align-items: center;
  gap: 12px;
}

button {
  display: grid;
  place-items: center;
  width: 40px;
  height: 40px;
  border: 1px solid currentColor;
  border-radius: 50%;
  color: inherit;
  background: transparent;
  font: 22px/1 system-ui, sans-serif;
  cursor: pointer;
}

button:hover:not(:disabled) {
  color: var(--paper, #f4f1e7);
  background: var(--pine, #103b32);
  border-color: var(--pine, #103b32);
}

button:disabled, input:disabled {
  opacity: .42;
  cursor: default;
}

:is(button, input):focus-visible {
  outline: 2px solid var(--rust, #b83e20);
  outline-offset: 3px;
}

input {
  appearance: none;
  width: 100%;
  height: 38px;
  background: transparent;
  cursor: pointer;
}

input::-webkit-slider-runnable-track {
  height: 2px;
  background: linear-gradient(to right, var(--rust, #b83e20) var(--progress), var(--slider-track) var(--progress));
}

input::-moz-range-track {
  height: 2px;
  background: var(--slider-track);
}

input::-moz-range-progress {
  height: 2px;
  background: var(--rust, #b83e20);
}

input::-webkit-slider-thumb {
  appearance: none;
  margin-top: -7px;
  width: 16px;
  height: 16px;
  border: 2px solid var(--rust, #b83e20);
  border-radius: 50%;
  background: var(--paper, #f4f1e7);
}

input::-moz-range-thumb {
  box-sizing: border-box;
  width: 16px;
  height: 16px;
  border: 2px solid var(--rust, #b83e20);
  border-radius: 50%;
  background: var(--paper, #f4f1e7);
}

@media (max-width: 760px) {
  .fee-slider { width: 100%; }
}
</style>
