<script setup lang="ts">
import {ref,onBeforeUnmount,onMounted} from 'vue'
const props=defineProps<{node:AnalyserNode}>()
const consent=ref(false),text=ref(''),answer=ref(''),pending=ref('')
const music=ref(false)
onMounted(async()=>{
  try{
    const r=await fetch('/api/radio/recognition',{headers:{'X-Etherion':'web'}})
    music.value=r.ok&&(await r.json()).configured&&MediaRecorder.isTypeSupported('audio/webm')
  }catch{ /* Optional provider. */ }
})
let abort:AbortController|undefined
function cancel(){
  abort?.abort()
  text.value=answer.value=pending.value=''
}
onBeforeUnmount(cancel)
async function process(mode:string){
  if(!consent.value||pending.value)return
  const {signal}=abort=new AbortController()
  pending.value=mode==='listen'?'Слушаю фрагмент · 15 с':mode==='song'?'Фрагмент для AudD · 10 с':'Обрабатываю…'
  answer.value=''
  try{
    let body:BodyInit
    if(mode==='listen'||mode==='song'){
      text.value=''
      const bus=(props.node.context as AudioContext).createMediaStreamDestination()
      props.node.connect(bus)
      const recorder=new MediaRecorder(bus.stream,mode==='song'?{mimeType:'audio/webm'}:{})
      try{
        const blob=await new Promise<Blob>((resolve,reject)=>{
          const timer=setTimeout(()=>recorder.stop(),mode==='song'?10000:15000)
          signal.addEventListener('abort',()=>{clearTimeout(timer);if(recorder.state!=='inactive')recorder.stop();reject()},{once:true})
          recorder.ondataavailable=e=>resolve(e.data)
          recorder.onerror=()=>{clearTimeout(timer);reject()}
          recorder.start()
        })
        signal.throwIfAborted()
        pending.value='Распознаю…'
        if(mode==='song'){
          const res=await fetch('/api/radio/recognition',{method:'POST',signal,body:blob,
            headers:{'X-Etherion':'web','X-Radio-Consent':'AudD'}})
          if(!res.ok)throw Error()
          answer.value=(await res.json()).title||'AudD не определил композицию.'
          return
        }
        const context=new OfflineAudioContext(1,1,16000)
        const decoded=await context.decodeAudioData(await blob.arrayBuffer())
        body=Int16Array.from(decoded.getChannelData(0),x=>Math.max(-1,Math.min(1,x))*32767).buffer
      }finally{props.node.disconnect(bus);bus.stream.getTracks().forEach(t=>t.stop())}
    }else body=JSON.stringify({text:text.value,mode})
    const res=await fetch(mode==='listen'?'/api/radio/transcribe':'/api/radio/text',{
      method:'POST',signal,headers:{'X-Etherion':'web'},body})
    if(!res.ok)throw Error()
    const result=await res.json()
    if(mode==='listen')text.value=result.text
    else answer.value=result.answer
  }catch{if(!signal.aborted)answer.value='Не удалось обработать фрагмент. Проверьте речь и локальные модели.'}
  finally{if(!signal.aborted)pending.value=''}
}
</script>
<template>
  <details>
    <summary>Текст эфира · RU{{music?' / AudD':''}}</summary>
    <label><input type="checkbox" v-model="consent" @change="cancel"/>У меня есть разрешение на обработку эфира</label>
    <template v-if="consent">
      <button v-if="pending" @click="cancel">{{pending}} · отменить</button>
      <button v-else @click="process('listen')">Распознать 15 с русской речи</button>
      <button v-if="music&&!pending" @click="process('song')">Отправить 10 с в AudD для распознавания музыки</button>
      <p v-if="text">{{text}}</p>
      <template v-if="text&&!pending"><button @click="process('summary')">Кратко</button> <button @click="process('translate')">На английский</button></template>
      <p v-if="answer">{{answer}}</p>
    </template>
  </details>
</template>
<style scoped>
summary{color:var(--accent);cursor:pointer}
label,p{display:block;line-height:1.55;margin:6px 0}
button{color:white;background:#303234;padding:6px;border-radius:4px;cursor:pointer}
</style>
