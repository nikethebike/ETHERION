<script setup lang="ts">
import {computed} from 'vue'
import AssistantMark from './AssistantMark.vue'
import VoiceWaveform from './VoiceWaveform.vue'
const props=defineProps<{phase:string,opening:boolean,stage:string,level:()=>number}>()
const active=computed(()=>props.phase==='speaking'||props.phase==='listening')
const status=computed(()=>props.opening?'Доступ к микрофону':
  props.phase==='listening'?'Слушаю':props.phase==='speaking'?'Говорю':props.stage||'Готов')
</script>

<template>
  <div class="identity">
    <AssistantMark compact mark :phase="phase==='ready'?'static':phase"/>М.А.Р.К.
    <span role="status" :class="{working:phase!=='ready'||opening}">{{status}}</span>
  </div>
  <slot/>
  <VoiceWaveform v-if="active" :level="level"/>
</template>

<style scoped>
.identity,.identity span{display:flex;align-items:center;gap:8px}
.identity{font:600 12px var(--mono);letter-spacing:.14em;color:var(--accent)}
.identity :deep(svg){height:20px;width:20px}
.identity span{margin-left:auto;color:#ccc;font:500 11px var(--mono);letter-spacing:.03em}
.identity span:before{content:'';width:6px;height:6px;background:currentColor;border-radius:50%}
.identity .working{color:var(--accent)}
.working:before{box-shadow:0 0 10px #fff30080}
</style>
