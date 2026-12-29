<script setup lang="ts">
import {Radio,Repeat2,Volume2,VolumeX} from '@lucide/vue'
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
    </div>
    <div v-if="r.transcript" class="radio-log">
      <div v-for="line in r.transcript.lines" :key="line.callsign" :class="{talking:r.playing&&r.speaker===line.callsign}">
        <b>{{line.callsign}}</b><span>{{line.text}}</span>
      </div>
    </div>
    <small>Локальный синтез Марка с эффектом рации. Не реальные авиапереговоры.</small>
  </section>
</template>
<style scoped>
.frost-radio{display:grid;gap:8px;padding:9px;border:1px solid #536a73;border-radius:6px;background:#081822;color:#c7e9f4}
.radio-head,.radio-state,.radio-controls,.radio-controls label,.radio-controls button{display:flex;align-items:center;gap:6px}
.radio-head div{flex:1;min-width:0}.radio-head b{font:700 12px var(--mono);letter-spacing:.1em;color:#ffdc95}
.radio-head small{display:block;color:#a6bbc9;font:9px var(--mono);line-height:1.4}.radio-head button{padding:7px;border:1px solid #4f626c;border-radius:4px}
.radio-state{font:10px/1.5 var(--mono);color:#9db7c2}.radio-state i{width:7px;height:7px;border-radius:50%;background:#60818a}.radio-state i.on{background:#ffcf74;box-shadow:0 0 7px #ffcf74}
.radio-controls label{flex:1;min-width:0}.radio-controls input{min-width:0;width:100%;accent-color:#ffd389}
.radio-controls button{border:1px solid #536a73;padding:5px;border-radius:4px;font:10px var(--body)}
.radio-log{display:grid;gap:5px;max-height:160px;overflow:auto}.radio-log>div{border-left:2px solid #395763;padding:5px 7px;background:#142833;color:#bfd0d8;font:11px/1.45 var(--body)}
.radio-log b{display:block;font:10px var(--mono);color:#ffdc95;margin-bottom:3px}.radio-log .talking{border-color:#ffdc95;color:#fff}
.frost-radio>small{font:10px/1.5 var(--body);color:#97b1bf}
</style>
