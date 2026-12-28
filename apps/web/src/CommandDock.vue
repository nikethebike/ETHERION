<script setup lang="ts">
import {computed,ref} from 'vue'
import {ArrowUp,Mic,Square,X,AudioLines} from '@lucide/vue'
import VoicePanel from './VoicePanel.vue'
import CommandResult from './CommandResult.vue'
const open=defineModel<boolean>('open',{required:true})
const props=defineProps<{
  phase:string,opening:boolean,level:()=>number,error:string,
  result:{question:string,answer:string,steps:string[],stage:string}
}>()
const emit=defineEmits<{submit:[text:string],mic:[],stop:[]}>()
const text=ref('')
const busy=computed(()=>props.phase!=='ready'||props.opening)
const recording=computed(()=>props.phase==='listening')
const action=computed(()=>recording.value?'Завершить запись':busy.value?'Остановить':'Говорить · Ctrl + Пробел')
function submit(){
  if(!text.value.trim()||busy.value)return
  emit('submit',text.value.trim())
  text.value=''
}
function close(){
  if(busy.value)emit('stop')
  open.value=false
}
</script>

<template>
  <div class="command" role="region" aria-label="Команды Марка" @keydown.esc.stop="close">
    <div v-if="open" class="console">
      <VoicePanel :phase="phase" :level="level" :opening="opening" :stage="result.stage">
        <CommandResult v-bind="result" :error="error"/>
      </VoicePanel>
      <div class="entry">
        <button class="talk" :title="action" :aria-label="action" @click="busy&&!recording?emit('stop'):emit('mic')">
          <Square v-if="busy" fill="currentColor" :size="14"/><Mic v-else :size="18"/>
        </button>
        <input v-model="text" maxlength="4000" aria-label="Команда Марку" autocomplete="off"
          :placeholder="recording?'Нажмите ■ для отправки':'Введите команду…'"
          :disabled="busy" @keydown.enter.prevent="!$event.isComposing && submit()"/>
        <button v-if="text.trim()&&!busy" title="Отправить" aria-label="Отправить" @click="submit"><ArrowUp :size="18"/></button>
        <button title="Свернуть" aria-label="Свернуть" @click="close"><X :size="16"/></button>
      </div>
    </div>
    <button v-else class="launch" aria-label="Открыть команды Марка" @click="open=true"><AudioLines :size="16"/>М.А.Р.К.</button>
  </div>
</template>

<style scoped>
.command{position:absolute;z-index:3;bottom:32px;left:50%;transform:translateX(-50%);width:min(410px,100% - 24px);pointer-events:none}
.console,.launch{pointer-events:auto;background:#101010f2;backdrop-filter:blur(16px);border:1px solid #ffffff30;border-radius:6px;box-shadow:0 12px 40px #0008}
.console{display:grid;gap:10px;padding:12px 14px 14px;max-height:calc(100cqh - 85px);overflow:auto}
.entry,.command button{display:flex;align-items:center}
.entry{gap:4px;padding:4px;border:1px solid #393939;background:#202020;border-radius:4px}
.entry:focus-within{border-color:#fff30099}
.entry input{flex:1;padding:0 6px;outline:none;font:500 14px var(--body)}
.entry input::placeholder{color:#aaa}
.command button{justify-content:center;color:#bbb;width:32px;height:32px}
.command button:hover{color:white;background:#333}
.command .talk{background:var(--accent);color:#101010}
.command .talk:hover{background:#fff975;color:#111}
.command .launch{gap:8px;margin:auto;width:auto;padding:0 14px;font:600 11px var(--mono);letter-spacing:.1em;color:var(--accent)}
@container(max-width:840px){.command{bottom:80px}}
@container(max-height:450px){.console{gap:5px;padding:6px 9px}.command{bottom:76px}}
@media(max-width:800px) and (min-height:561px){
  .command{position:static;transform:none;width:100%}
  .console{gap:6px;padding:7px 10px;border-radius:0;max-height:47cqh}
  .command .launch{margin:4px auto}
}
</style>
