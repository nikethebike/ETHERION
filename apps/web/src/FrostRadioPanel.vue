<script setup lang="ts">
import {Radio,Repeat2,SkipForward,Volume2,VolumeX} from '@lucide/vue'
import type {UnwrapNestedRefs} from 'vue'
import type {useFrostRadio} from './useFrostRadio'
const props=defineProps<{comms:UnwrapNestedRefs<ReturnType<typeof useFrostRadio>>}>()
const r=props.comms
</script>
<template>
  <section class="frost-radio" aria-label="Праздничная рация">
    <div class="radio-head"><Radio :size="17"/><div><b>FROST RADIO</b><small>ВЫМЫШЛЕННЫЙ КАНАЛ · МОРОЗ-01 / СЕВЕР</small></div>
      <button v-if="!r.enabled" aria-label="Включить рацию" @click="r.enable"><Volume2 :size="17"/></button>
      <button v-else aria-label="Выключить рацию" @click="r.disable"><VolumeX :size="17"/></button>
    </div>
    <div role="status" class="radio-state"><i :class="{on:r.playing}"/>{{r.status}}</div>
    <div v-if="r.enabled" class="radio-controls">
      <label aria-label="Громкость праздничной рации"><Volume2 :size="14"/><input type="range" min="0" max="1" step=".05" v-model.number="r.volume" aria-label="Громкость праздничной рации"/></label>
      <button @click="r.repeat" aria-label="Повторить переговоры"><Repeat2 :size="14"/>Повтор</button>
      <button @click="r.next" aria-label="Следующий разговор"><SkipForward :size="14"/>Далее</button>
    </div>
    <div v-if="r.transcript" class="radio-log">
      <div v-for="line in r.transcript.lines" :key="line.callsign" :class="{talking:r.playing&&r.speaker===line.callsign}">
        <b>{{line.callsign}}</b><span>{{line.text}}</span>
      </div>
    </div>
    <small>Марк озвучивает вымышленные переговоры локально.</small>
  </section>
</template>
<style scoped>
.frost-radio{display:grid;grid-template-columns:minmax(0,1fr);gap:8px;padding-top:12px;border-top:1px solid var(--line)}
.radio-head,.radio-state,.radio-controls,.radio-controls label,button{display:flex;align-items:center;gap:7px}
.radio-head{color:var(--accent)}
.radio-head div,.radio-controls label{flex:1;min-width:0}
.radio-head b{font:700 12px var(--mono);letter-spacing:.06em}
.radio-head small,.radio-state{display:block;color:var(--muted);font:10px/1.5 var(--mono)}
button{padding:6px;border:1px solid #333;background:#191919;color:var(--fg);border-radius:3px;font:700 11px var(--body)}
button:hover{color:var(--accent);border-color:var(--accent)}
.radio-state{display:flex}
.radio-state i{width:6px;height:6px;border-radius:50%;background:#666}
.radio-state i.on{background:var(--accent);box-shadow:0 0 6px var(--accent)}
.radio-controls{flex-wrap:wrap}
.radio-controls input{min-width:0;width:100%;accent-color:var(--accent)}
.radio-log{display:grid;gap:4px;max-height:172px;overflow:auto;scrollbar-width:thin}
.radio-log>div{border-left:2px solid #444;padding:6px 9px;background:var(--panel);color:#ccc;font:500 12px/1.45 var(--body)}
.radio-log b{display:block;font:600 10px var(--mono);color:var(--muted);margin-bottom:3px}
.radio-log .talking{border-color:var(--accent);color:var(--fg)}
.talking b{color:var(--accent)}
.frost-radio>small{font:11px/1.5 var(--body);color:var(--muted)}
</style>
