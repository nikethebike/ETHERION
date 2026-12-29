<script setup lang="ts">
import {computed,ref,watch,onUnmounted,nextTick} from 'vue'
import {ArrowUp,Mic,Square,X,MapPin,SlidersHorizontal,Keyboard,ChevronUp} from '@lucide/vue'
import VoiceWaveform from './VoiceWaveform.vue'
import CommandResult from './CommandResult.vue'
const open=defineModel<boolean>('open',{required:true})
const props=defineProps<{
  phase:string,opening:boolean,level:()=>number,error:string,
  locationLabel:string,visualLabel:string,
  result:{question:string,answer:string,steps:string[],stage:string}
}>()
const emit=defineEmits<{submit:[text:string],mic:[],stop:[],location:[],visual:[]}>()
const text=ref('')
const input=ref<HTMLInputElement>()
const busy=computed(()=>props.phase!=='ready'||props.opening)
const recording=computed(()=>props.phase==='listening')
const active=computed(()=>recording.value||props.phase==='speaking')
const action=computed(()=>recording.value?'Завершить запись':busy.value?'Остановить':'Говорить · Ctrl + Пробел')
const status=computed(()=>props.opening?'Доступ к микрофону':recording.value?'Слушаю':props.phase==='speaking'?'Говорю':busy.value?props.result.stage||'Обрабатываю':'Готов')
let timer=0
function keepOpen(){clearTimeout(timer)}
watch(busy,(value,was)=>{
  keepOpen()
  if(value)open.value=true
  else if(was&&!props.error)timer=window.setTimeout(()=>{if(!busy.value&&!text.value)open.value=false},12000)
})
onUnmounted(keepOpen)
function submit(){
  if(!text.value.trim()||busy.value)return
  emit('submit',text.value.trim())
  text.value=''
}
function close(){
  keepOpen()
  if(busy.value)emit('stop')
  open.value=false
}
async function toggle(){
  keepOpen()
  open.value=!open.value
  if(open.value&&!busy.value){await nextTick();input.value?.focus()}
}
function talk(){
  keepOpen()
  if(busy.value&&!recording.value)emit('stop')
  else emit('mic')
}
</script>

<template>
  <div class="command" role="region" aria-label="Команды Марка" @keydown.esc.stop="close">
    <div v-if="open" class="console" @focusin="keepOpen">
      <div class="console-head"><b>М.А.Р.К.</b><span role="status">{{status}}</span><button aria-label="Свернуть" title="Свернуть" @click="close"><X :size="16"/></button></div>
      <CommandResult v-bind="result" :error="error"/>
      <div class="entry">
        <Keyboard :size="15" aria-hidden="true"/>
        <input ref="input" v-model="text" maxlength="4000" aria-label="Команда Марку" autocomplete="off"
          placeholder="Введите команду…" :disabled="busy" @keydown.enter.prevent="!$event.isComposing && submit()"/>
        <button :disabled="!text.trim()||busy" title="Отправить" aria-label="Отправить" @click="submit"><ArrowUp :size="17"/></button>
      </div>
    </div>
    <div class="hud" aria-label="Командный HUD">
      <button class="wing location" aria-label="Location · поиск места" @click="emit('location')">
        <span class="wing-label"><MapPin :size="17"/>LOCATION</span>
        <span class="wing-value">{{locationLabel}}</span>
      </button>
      <div class="voice-unit" :class="{active}">
        <div class="mic-cell">
          <button class="talk" :title="action" :aria-label="action" @click="talk">
            <Square v-if="busy" fill="currentColor" :size="16"/><Mic v-else :size="22"/>
          </button>
          <span>MIC</span>
        </div>
        <div class="voice-readout">
          <span class="mark-status">М.А.Р.К. <i :class="{lit:busy}"/></span>
          <VoiceWaveform v-if="active" :level="level" :count="16"/>
          <span v-else class="meter-idle" aria-hidden="true"><i v-for="i in 16" :key="i"/></span>
          <button class="details" :aria-expanded="open" aria-label="Команды и ответ Марка" @click="toggle"><span>{{status}}</span><ChevronUp :size="12"/></button>
        </div>
      </div>
      <button class="wing visual" aria-label="Visual Presets · визуальные режимы" @click="emit('visual')">
        <span class="wing-label"><SlidersHorizontal :size="17"/>VISUAL PRESETS</span>
        <span class="wing-value">{{visualLabel}}</span>
      </button>
    </div>
  </div>
</template>

<style scoped>
.command{display:flex;flex-direction:column;align-items:center;gap:8px;min-width:0;width:min(560px,100%);pointer-events:none}
.console,.hud{pointer-events:auto}
.console{width:min(440px,100%);display:grid;gap:8px;padding:10px 12px;border:1px solid #fff30035;border-radius:10px;background:#0b141aef;box-shadow:0 12px 40px #0008;overflow:auto}
.console-head{display:flex;align-items:center;gap:8px;font:600 11px var(--mono);letter-spacing:.08em;color:var(--accent)}
.console-head span{margin-left:auto;color:#b8c5c8;letter-spacing:0}
.console-head button,.entry button{display:grid;place-items:center;width:30px;height:30px;color:#b8c5c8}
.entry{display:flex;align-items:center;gap:7px;padding:3px 6px;border:1px solid #3b4b51;background:#111b20;border-radius:6px;color:#aabdc5}
.entry input{flex:1;outline:none;font:500 13px var(--body);min-width:0}.entry:focus-within{border-color:var(--accent)}
.entry button:enabled{color:var(--accent)}.entry button:disabled{opacity:.35}
.hud{width:100%;display:grid;grid-template-columns:minmax(0,1fr) clamp(130px,32%,175px) minmax(0,1fr);align-items:center;gap:0;isolation:isolate}
.wing{height:65px;min-width:0;text-align:left;display:flex;flex-direction:column;justify-content:center;gap:5px;padding:9px 13px;color:#b2c2c8;border:1px solid #42535b;background:linear-gradient(125deg,#101d24ed,#0a1319ee);box-shadow:0 7px 22px #0009}
.wing.location{border-radius:16px 0 0 16px;border-right:0}
.wing.visual{border-radius:0 16px 16px 0;border-left:0}
.wing:hover,.wing:focus-visible{color:var(--accent);border-color:#fff3006a}
.wing-label{display:flex;align-items:center;gap:7px;letter-spacing:.13em;font:600 10px var(--mono);letter-spacing:.11em;white-space:nowrap}
.wing-value{border-top:1px solid #52636a66;padding-top:5px;font:10px var(--mono);color:#92a5ad;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.voice-unit{height:88px;display:grid;grid-template-columns:45px minmax(0,1fr);align-items:center;gap:9px;padding:7px 10px;background:linear-gradient(145deg,#102b38,#071820);border:1px solid #426e7e;border-radius:19px;box-shadow:0 3px 18px #0009,inset 0 0 14px #4fc4e516;position:relative;z-index:1}
.voice-unit.active{border-color:var(--accent);box-shadow:0 0 14px #fff30025}
.mic-cell{display:grid;justify-items:center;gap:3px;font:9px var(--mono);letter-spacing:.16em;color:#9eb0b6}
.talk{display:grid;place-items:center;width:45px;height:45px;border:1px solid #68818f;border-radius:50%;background:#10232d;color:#d0dde0;box-shadow:0 0 0 3px #8ab3c711}
.talk:hover,.talk:focus-visible,.voice-unit.active .talk{color:var(--accent);border-color:var(--accent)}
.voice-readout{display:grid;gap:3px;min-width:0}
.mark-status{display:flex;align-items:center;justify-content:space-between;font:9px var(--mono);letter-spacing:.12em;color:#a7bac3;white-space:nowrap}
.mark-status i{width:5px;height:5px;border-radius:50%;background:#55717a}.mark-status i.lit{background:var(--accent);box-shadow:0 0 6px var(--accent)}
.voice-readout :deep(.wave),.meter-idle{height:24px;padding-top:2px;display:flex;justify-content:space-between;align-items:flex-end;gap:1px;border-bottom:1px solid #607c864f}
.meter-idle i{background:#527b89;width:3px;height:6px;opacity:.7}
.details{display:flex;align-items:center;justify-content:space-between;gap:2px;font:10px var(--mono);color:#9eafb7;text-align:left;min-width:0;height:20px}
.details span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.details[aria-expanded=true] svg{transform:rotate(180deg)}
@container(max-width:520px){.wing{padding:7px;height:56px}.wing-label{font-size:9px;gap:4px;letter-spacing:0}.wing-label svg{width:13px}.wing-value{font-size:9px}.voice-unit{height:74px;padding:5px 6px;gap:5px;grid-template-columns:38px minmax(0,1fr)}.talk{width:38px;height:38px}.mic-cell{font-size:8px}}
@container(max-width:370px){.hud{grid-template-columns:minmax(0,1fr) 120px minmax(0,1fr)}.wing-label svg{display:none}.wing-label{white-space:normal}.wing{padding:5px}}
</style>
