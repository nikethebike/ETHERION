<script setup lang="ts">
import AssistantMark from './AssistantMark.vue'
defineProps<{ phase: string, fault: boolean }>()
const bars = [6,10,18,12,26,34,22,40,30,16,24,44,28,18,36,20,12,26,14,8,16,10,6,4]
</script>

<template>
  <AssistantMark class="core" :phase="fault ? 'fault' : phase"/>
  <strong class="status" aria-live="polite">{{ {ready:'Готов', listening:'Слушаю', thinking:'Думаю', speaking:'Говорю'}[phase] }}</strong>
  <svg class="wave" :class="phase" viewBox="0 0 334 60" aria-hidden="true">
    <rect v-for="(n,i) in bars" :key="i" :x="i*14" :y="30-n/2" :height="n" width="6"
          fill="currentColor" :style="{animationDelay: -i*.137+'s'}"/>
  </svg>
</template>
