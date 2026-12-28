<script setup lang="ts">
import {Check} from '@lucide/vue'
defineProps<{question:string,answer:string,steps:string[],error:string}>()
</script>

<template>
  <div v-if="question||answer||steps.length||error" class="exchange" aria-live="polite">
    <div v-if="question" class="line"><b>Вы</b>{{question}}</div>
    <div v-if="answer" class="line"><b>Марк</b>{{answer}}</div>
    <div v-if="steps.length" class="steps">
      <span v-for="step in steps" :key="step"><Check :size="13"/>{{step}}</span>
    </div>
    <div v-if="error" class="issue">{{error}}</div>
  </div>
</template>

<style scoped>
.exchange{display:grid;gap:6px;max-height:min(20cqh,166px);overflow:auto;overscroll-behavior:contain;scrollbar-width:thin;overflow-wrap:anywhere;font:500 13px/1.5 var(--body)}
.line{display:grid;grid-template-columns:52px 1fr;white-space:pre-line}
.line b{font:500 12px/1.7 var(--mono);color:var(--accent)}
.line:first-child b{color:#aaa}
.steps,.steps span{display:flex;align-items:center;gap:5px}
.steps{flex-wrap:wrap;column-gap:14px;color:#bebebe;font:11px var(--mono)}
.steps svg{color:var(--accent)}
.issue{color:#ffae84}
@media(max-width:800px) and (min-height:561px){
  .exchange{max-height:22cqh;gap:3px}
}
</style>
