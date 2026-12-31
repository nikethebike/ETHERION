<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, onMounted, ref, watch } from 'vue'
import { ArrowUp, Menu, MessageSquare, Mic, Plus, Search, Square, Trash2, X, AudioLines, Volume2 } from '@lucide/vue'
import Core from './Core.vue'
import AssistantMark from './AssistantMark.vue'
import Projection from './Projection.vue'
import {readBrief, summary, type Brief} from './research'
import MessageText from './MessageText.vue'
import { capture, voiceMeter } from './audio'
import { unlockSound } from './projectionSound'

type Entry = { role:'user'|'assistant', text:string, brief?:Brief }
type Chat = { id:string, messages:Entry[] }
const brief=ref<Brief>()
const closing=ref(false)
let meter: ((time:number)=>number)|undefined
function voiceLevel() {
  if(phase.value==='listening')return endCapture?.level()??0
  return player && !player.paused && meter ? meter(player.currentTime) : 0
}
const spoken=ref(-1)
const search=ref(localStorage.getItem('etherion.search')!=='off')
watch(search,enabled=>localStorage.setItem('etherion.search',enabled?'on':'off'))
const storage = 'etherion.hnds.v1'
function empty():Chat { return { id: crypto.randomUUID(), messages:[] } }
function load():Chat[] {
  try {
    const saved = JSON.parse(localStorage.getItem(storage) || '[]')
    if (Array.isArray(saved) && saved.length && saved.every(x=>typeof x.id==='string' &&
        Array.isArray(x.messages) && x.messages.every((m:Entry)=>typeof m.text==='string' &&
        ['user','assistant'].includes(m.role)))) return saved
  } catch {}
  return [empty()]
}
const chats = ref(load())
const active = ref(chats.value[0].id)
const thread = computed(()=>chats.value.find(c=>c.id === active.value)!)
const messages = computed(()=>thread.value.messages)
const title = (chat:Chat)=>chat.messages[0]?.text.slice(0,55) || 'Новый разговор'
import CommandDock from './CommandDock.vue'
import {bodies} from './space'
import {routeIntent} from './orbitIntent'
import {useRadioPlayer} from './useRadioPlayer'
import type {Target} from './orbit'
const Orbit = defineAsyncComponent(()=>import('./Orbit.vue'))
const atlas=ref<InstanceType<typeof Orbit>>()
const isOrbit=()=>['#orbit','#space'].includes(location.hash.split('/')[0])
const orbit = ref(isOrbit())
const voice = ref(location.hash !== '#chat')

const menu = ref(false)
const query = ref('')
const draft = ref('')
const feed = ref<HTMLElement>()
const input = ref<HTMLTextAreaElement>()
const file = ref<HTMLInputElement>()
const error = ref('')
const events = ref<string[]>([])
const phase = ref<'ready'|'listening'|'thinking'|'speaking'>('ready')
const busy = computed(()=>phase.value !== 'ready')
const action = computed(()=>busy.value ? phase.value==='listening' ? 'Завершить запись' : 'Остановить' : 'Говорить')
const timings = ref<Record<string,string>>({'Распознавание':'—','Модель':'—','Озвучка':'—'})
const gpu = ref<{used:number|null,total:number|null}>({used:null,total:null})
const recent = computed(()=>chats.value.filter(c=>c.messages.length && c.messages.some(m=>
  m.text.toLowerCase().includes(query.value.toLowerCase()))))
const last = (role:Entry['role'])=>messages.value.slice().reverse().find(m=>m.role===role)?.text
let controller:AbortController|undefined
let endCapture:Awaited<ReturnType<typeof capture>>|undefined
let timer:number
let player:HTMLAudioElement|undefined
const opening = ref(false)
const radio=useRadioPlayer(search,computed(()=>busy.value||opening.value))
const dockOpen=ref(false)
const dock=ref({question:'',answer:'',steps:[] as string[],stage:''})
let micAttempt=0
function beginCommand(question=''){
  dockOpen.value=true
  dock.value={question,answer:'',steps:[],stage:''}
}
function submitCommand(text:string){
  if(!text||busy.value||opening.value)return
  unlockSound()
  beginCommand(text)
  void run(()=>ask(text,true))
}
function log(text:string) {
  events.value.unshift(new Date().toLocaleTimeString('ru',{hour:'2-digit',minute:'2-digit'})+'  '+text)
  events.value.length = Math.min(12,events.value.length)
}
function scroll() { nextTick(()=>{ if(feed.value) feed.value.scrollTop = feed.value.scrollHeight }) }
watch(chats,()=>{
  try { localStorage.setItem(storage, JSON.stringify(chats.value)) }
  catch { error.value='История не сохранена. Проверьте свободное место в браузере.' }
  scroll()
},{deep:true})
function select(id:string) {
  if(busy.value || opening.value) return
  active.value=id
  menu.value=false
  draft.value=query.value=error.value=''
  scroll()
}
function create() {
  const blank = chats.value.find(c=>!c.messages.length)
  if(!blank) chats.value.unshift(empty())
  select(blank?.id || chats.value[0].id)
  input.value?.focus()
}
function remove() {
  if (!confirm('Удалить этот разговор из браузера?')) return
  const rest=chats.value.filter(c=>c!==thread.value)
  chats.value=rest.length ? rest : [empty()]
  select(chats.value[0].id)
}
function navigate(mode:string) {
  if(mode==='orbit'&&orbit.value) atlas.value?.go('')
  location.hash=mode
  menu.value=false
}
async function status() {
  if(document.hidden||orbit.value||!voice.value)return
  try {
    const r=await fetch('/api/status',{headers:{'X-Etherion':'web'}})
    if(!r.ok) throw Error()
    gpu.value=await r.json()
    if (!events.value.length) log('Сеанс открыт')
  } catch { gpu.value={used:null,total:null} }
}
onMounted(()=>{
  window.addEventListener('hashchange',()=>{
    if(orbit.value!==isOrbit()){
      if(busy.value||opening.value)stop()
      error.value=''
    }
    orbit.value=isOrbit()
    voice.value=location.hash!=='#chat'
    menu.value=false
    scroll()
  })
  window.addEventListener('keydown',e=>{
    if(closing.value) return
    if(brief.value) {
      if(e.key==='Escape') closeBrief()
      return
    }
    if(e.key==='Escape') {
      menu.value=false
      if(busy.value||opening.value) stop()
      else if(atlas.value?.closeSatelliteView()||atlas.value?.closeArchive())return
      else if(atlas.value?.far) atlas.value.go('')
      else if(orbit.value) navigate('voice')
    }
    if(e.ctrlKey && e.code==='Space' && !e.repeat) { e.preventDefault(); mic() }
  })
  watch([orbit,voice],status,{immediate:true})
  document.addEventListener('visibilitychange',status)
  setInterval(status,15000)
  scroll()
})

async function request(path:string, data:object, key:string) {
  const start=performance.now()
  const response=await fetch('/api/'+path,{
    method:'POST', signal:controller?.signal,
    headers:{'X-Etherion':'web','Content-Type':path==='asr'?'application/octet-stream':'application/json'},
    body:data instanceof Int16Array ? new Blob([new Uint8Array(data.buffer as ArrayBuffer)]) : JSON.stringify(data)
  })
  if(!response.ok) throw Error(path==='asr' ? 'Речь не распознана. Попробуйте ещё раз.' :
    path==='tts' ? 'Не удалось озвучить ответ.' : 'Модель недоступна. Проверьте llama-server на порту 8080.')
  if(response.headers.get('Content-Type')?.includes('ndjson')) return response
  timings.value[key]=((performance.now()-start)/1000).toFixed(1).replace('.',',')+' с'
  log(key+' ✓')
  return response
}
function stop() {
  micAttempt++
  opening.value=false
  if(orbit.value){
    if(dock.value.stage==='Перелёт')dock.value.answer='Переход прерван.'
    dock.value.stage='Остановлено'
  }
  clearTimeout(timer)
  controller?.abort()
  player?.pause()
  if(endCapture) { endCapture().catch(()=>{}); endCapture=undefined }
  phase.value='ready'
  log('Остановлено')
}
async function run(task:()=>Promise<void>) {
  const current=new AbortController()
  controller=current
  phase.value='thinking'
  error.value=''
  try { await task() }
  catch(e) {
    if(!current.signal.aborted) {
      error.value=e instanceof Error && !(e instanceof TypeError) ? e.message : 'Нет связи с локальным сервисом.'
      log('Ошибка запроса')
    }
  } finally {
    if(controller===current){
      phase.value='ready'
      if(!current.signal.aborted)dock.value.stage=''
    }
  }
}
function closeBrief() {
  if(closing.value || !brief.value) return
  closing.value=true
  if(busy.value) stop()
  brief.value=undefined
  error.value=''
}
function replay() {
  if(brief.value) run(()=>speak('',summary(brief.value!)))
}
async function synth(part:string, signal:AbortSignal) {
  signal.throwIfAborted()
  const response=await request('tts',{text:part},'Озвучка')
  return response.blob()
}
async function speak(text:string, lines?:string[], first?:Promise<Blob>) {
  const signal=controller!.signal
  if(orbit.value)dock.value.stage='Синтез речи'
  const parts=lines || text.split(/(?<=[.!?…])\s+(?=[А-ЯЁA-Z])/u).filter(s=>s.trim())
  let pending=first ?? synth(parts[0],signal)
  try {
    for(let i=0;i<parts.length;i++) {
      phase.value='thinking'
      const wav=await pending
      signal.throwIfAborted()
      const level=brief.value||orbit.value ? await voiceMeter(wav) : undefined
      signal.throwIfAborted()
      meter=level
      const url=URL.createObjectURL(wav)
      try {
        const audio=new Audio(url)
        player=audio
        try { await audio.play() }
        catch(e) {
          if(e instanceof DOMException && e.name==='NotAllowedError' && brief.value)
            throw Error('Браузер заблокировал звук. Нажмите «Озвучить справку».')
          throw e
        }
        signal.throwIfAborted()
        spoken.value=i
        phase.value='speaking'
        if(i+1<parts.length) {
          pending=synth(parts[i+1],signal)
          // The next clip may fail while the current one is playing.
          pending.catch(()=>{})
        }
        await new Promise<void>((resolve,reject)=>{
          const finish=()=>{
            signal.removeEventListener('abort',finish)
            if(audio.error) reject(Error('Ошибка воспроизведения.'))
            else resolve()
          }
          audio.onended=audio.onerror=finish
          signal.addEventListener('abort',finish,{once:true})
        })
        signal.throwIfAborted()
      } finally { URL.revokeObjectURL(url) }
    }
  } finally { if(controller?.signal===signal) { player=undefined; meter=undefined } }
}
function presentObject(data:Brief,project:boolean){
  if(busy.value||opening.value||closing.value)return
  beginCommand()
  dock.value.answer=summary(data).join(' ')
  if(project)brief.value=data
  void run(()=>speak('',summary(data)))
}
async function openAtlas(signal:AbortSignal){
  if(!orbit.value){
    draft.value=''
    orbit.value=voice.value=true
    navigate('orbit')
  }
  if(atlas.value)return atlas.value
  return new Promise<InstanceType<typeof Orbit>>((resolve,reject)=>{
    const cancel=()=>{cleanup();reject(Error('Не удалось открыть Орбиту.'))}
    const timer=window.setTimeout(cancel,15000)
    const cleanup=()=>{
      clearTimeout(timer)
      unwatch()
      signal.removeEventListener('abort',cancel)
    }
    const unwatch=watch(atlas,view=>{if(view){cleanup();resolve(view)}},{flush:'post'})
    signal.addEventListener('abort',cancel,{once:true})
  })
}
async function observationCommand(text:string,city:string,picked?:Target,filter?:string){
  const signal=controller!.signal
  if(!orbit.value)beginCommand(text)
  const result=dock.value
  result.question=text
  result.stage='Открываю карту'
  const view=await openAtlas(signal)
  signal.throwIfAborted()
  result.stage='Проверяю каталог'
  try{
    result.answer=await view.observe(city,signal,picked,filter)
  }catch{
    signal.throwIfAborted()
    result.answer='Не удалось получить данные для расчёта. Проверьте сеть и повторите запрос.'
  }
  signal.throwIfAborted()
  if(view.observation)result.steps.push('Город выбран','Горизонт рассчитан')
  if(result.answer)await speak(result.answer)
}
function chooseCity(city:Target){
  if(opening.value)return
  if(busy.value)stop()
  beginCommand(city.name)
  void run(()=>observationCommand(city.name,'',city))
}
let lastCameraWarning=0
function cameraWarning(message:string){
  if(!orbit.value||busy.value||document.hidden||Date.now()-lastCameraWarning<30000)return
  lastCameraWarning=Date.now()
  beginCommand()
  dock.value.answer=message
  void run(()=>speak(message))
}
function frostRead(message:string){
  if(busy.value||opening.value)return
  beginCommand('Где сейчас Дед Мороз?')
  dock.value.answer=message
  void run(()=>speak(message))
}
function archiveRead(message:string){
  if(busy.value)return stop()
  beginCommand('Что изменилось на снимках?')
  dock.value.answer=message
  void run(()=>speak(message))
}
async function ask(text:string, aloud:boolean) {
  const result=dock.value
  if(orbit.value){
    result.question=text
    result.stage='Думаю'
  }
  const intent=routeIntent(text,atlas.value?.awaitingCity,radio.playing)
  if(intent.kind==='visual'||intent.kind==='frost'){
    const signal=controller!.signal
    if(!orbit.value)beginCommand(text)
    const view=await openAtlas(signal)
    signal.throwIfAborted()
    dock.value.answer=intent.kind==='visual'?view.setVisual(intent.preset):view.frostCommand(intent.action)
    if(aloud)await speak(dock.value.answer)
    return
  }
  if(intent.kind==='radio'){
    const signal=controller!.signal
    if(!orbit.value)beginCommand(text)
    if(search.value)radio.unlock()
    dock.value.stage='Радио'
    const view=await openAtlas(signal)
    signal.throwIfAborted()
    view.radioPanel()
    const answer=await radio.command(intent,signal)
    signal.throwIfAborted()
    dock.value.answer=answer
    if(aloud&&answer)await speak(answer)
    return
  }
  if(intent.kind==='archive'){
    const signal=controller!.signal
    if(!orbit.value)beginCommand(text)
    dock.value.stage='Сравниваю снимки'
    const view=await openAtlas(signal)
    signal.throwIfAborted()
    const answer=await view.compareEarth(intent.query,signal)
    signal.throwIfAborted()
    if(answer){
      dock.value.answer=answer
      await speak(answer)
    }
    return
  }
  atlas.value?.closeArchive()
  if(intent.kind==='surface'||intent.kind==='airQuality'||intent.kind==='environment'){
    const signal=controller!.signal
    if(!orbit.value)beginCommand(text)
    const view=await openAtlas(signal)
    signal.throwIfAborted()
    dock.value.answer=intent.kind==='airQuality'?view.airCommand(intent.mode):
      intent.kind==='environment'?view.environmentCommand(intent.layer,intent.on):view.surfaceCommand(intent.layer,intent.on)
    if(aloud)await speak(dock.value.answer)
    return
  }
  if(intent.kind==='webcam'){
    const signal=controller!.signal
    if(!orbit.value)beginCommand(text)
    dock.value.stage='Камеры'
    const view=await openAtlas(signal)
    signal.throwIfAborted()
    const answer=await view.cameraCommand(intent.action,signal)
    signal.throwIfAborted()
    if(!answer)return
    dock.value.answer=answer
    await speak(answer)
    return
  }
  if(intent.kind==='observe')return observationCommand(text,intent.city,undefined,intent.filter)
  if(intent.kind==='family'||intent.kind==='city'||intent.kind==='landmark'){
    const signal=controller!.signal
    if(!orbit.value)beginCommand(text)
    const view=await openAtlas(signal)
    signal.throwIfAborted()
    if(intent.kind!=='family'){
      const answer=intent.kind==='landmark'?await view.showLandmark(intent.name,signal):await view.showCity(intent.city,signal)
      signal.throwIfAborted()
      dock.value.answer=answer
    }else{
      view.showGroup(intent.filter)
      dock.value.answer=search.value?'Открываю каталог спутников.':'Включите сеть для загрузки каталога.'
    }
    if(aloud)await speak(dock.value.answer)
    return
  }
  if(intent.kind==='cancel'||intent.kind==='restricted'){
    const answer=intent.kind==='cancel'?'Наблюдение закрыто.':'Для наблюдений доступны только гражданские миссии. Оперативные сведения о разведывательных спутниках не вывожу.'
    if(intent.kind==='cancel')atlas.value?.closeSky()
    if(orbit.value)result.answer=answer
    else{
      draft.value=''
      messages.value.push({role:'user',text},{role:'assistant',text:answer})
    }
    if(aloud)await speak(answer)
    return
  }
  const command=text.toLowerCase().replace(/ё/g,'е').replace(/[^а-я0-9 ]/g,' ').replace(/\s+/g,' ').trim()
  const subject=command.replace(/^(марк|эфирион) /,'').replace(/^(расскажи|покажи|открой|озвучь) (мне )?/,'')
    .replace(/ в проекции$/,'')
  const pointing=/^(что (это )?за |(про |об? )?(этот|этом|этого|это|эта|эту|этой|выбран[а-я]+|выделен[а-я]+) |(карточку|проекцию) (этого |этой |выбранного |выбранной )?)(город|стран|спутник|станци|самолет|борт|рейс|судн|корабл|объект)[а-я]*$/
  if(orbit.value&&(pointing.test(subject)||/^(о нем|о ней|про него|про нее)$/.test(subject))){
    const data=atlas.value?.selectedBrief()
    if(!data)return speak(result.answer='Сначала выберите объект на карте.')
    const requested=/город/.test(subject)?'city':/стран/.test(subject)?'country':/спутник|станци/.test(subject)?'space':/самолет|рейс|борт/.test(subject)?'air':/судн|корабл/.test(subject)?'ship':''
    const actual=data.orbit?.placeKind||(data.orbit?.identity.NORAD?'space':data.orbit?.identity.MMSI?'ship':'air')
    if(requested&&actual!==requested)return speak(result.answer='Сейчас выбран другой объект. Уточните выбор на карте.')
    result.answer=summary(data).join(' ')
    result.steps.push('Карточка найдена')
    if(/проекци|покажи|открой/.test(command))brief.value=data
    await speak('',summary(data))
    return
  }
  if(intent.kind==='camera'){
    const destination=intent.destination
    if(!orbit.value){
      draft.value=''
      navigate(destination||'orbit')
      return
    }
    const id=destination==='orbit'?'earth_daymap':destination.split('/')[1]||'system'
    const name=bodies.find(b=>b.id===id)?.name ||
      ({galaxy:'Млечный Путь',universe:'Вселенная'} as Record<string,string>)[id] || 'Солнечная система'
    result.steps.push('Объект найден')
    result.stage='Перелёт'
    result.answer='Открываю обзор. Цель — '+name+'.'
    const signal=controller!.signal
    const reached=await atlas.value?.sceneCommand(id,signal)
    signal.throwIfAborted()
    if(!reached){result.answer='Переход прерван.';return}
    result.steps.push('Сцена открыта')
    result.answer=name+' на экране, сэр.'
    if(aloud)await speak(result.answer)
    return
  }
  const signal=controller!.signal
  const history=messages.value.filter(m=>!m.brief).slice(-10).map(({role,text})=>({role,text}))
  const chat=thread.value
  chats.value=[chat,...chats.value.filter(c=>c.id!==chat.id)]
  chat.messages.push({role:'user',text})
  if(!orbit.value)draft.value=''
  const start=performance.now()
  const response=await request('chat',{text,history,search:search.value&&intent.kind==='reference'},'Модель')
  if(response.headers.get('Content-Type')?.includes('ndjson')) {
    if(orbit.value)dock.value.stage='Поиск'
    let first:Promise<Blob>|undefined
    const result=await readBrief(response,data=>{
      signal.throwIfAborted()
      brief.value=data
      // Prepare the opening sentence while the other sources and portrait load.
      if(!first && data.wiki?.facts[0]) {
        first=synth(data.wiki.facts[0],signal)
        first.catch(()=>{})
      }
    })
    signal.throwIfAborted()
    timings.value['Поиск']=((performance.now()-start)/1000).toFixed(1).replace('.',',')+' с'
    log('Поиск завершён')
    const lines=summary(result)
    if(orbit.value){
      dock.value.answer=lines.join(' ')
      dock.value.steps.push('Поиск завершён')
    }
    chat.messages.push({role:'assistant',text:lines.join(' '),brief:result})
    if(result.wiki || result.news?.length || aloud) await speak('',lines,first)
    return
  }
  const {answer}=await response.json()
  signal.throwIfAborted()
  chat.messages.push({role:'assistant',text:answer})
  if(orbit.value)result.answer=answer
  if(aloud) await speak(answer)
}
function send() {
  const text=draft.value.trim()
  if(text && !busy.value && !opening.value) {
    if(search.value) unlockSound()
    run(()=>ask(text,false))
  }
}
async function mic() {
  if(opening.value) return
  if(search.value) unlockSound()
  if(phase.value==='listening' && endCapture) {
    clearTimeout(timer)
    if(orbit.value)dock.value.stage='Распознаю'
    const finish=endCapture
    endCapture=undefined
    const aloud=voice.value
    return run(async()=>{
      const signal=controller!.signal
      const samples=await finish()
      signal.throwIfAborted()
      const response=await request('asr',samples,'Распознавание')
      const {text,projection}=await response.json()
      signal.throwIfAborted()
      if(!text?.trim())throw Error('Речь не распознана. Попробуйте ещё раз.')
      if(orbit.value)dock.value.steps.push('Речь распознана')
      const intent=routeIntent(text,atlas.value?.awaitingCity,radio.playing)
      if(aloud || (!draft.value.trim() && (['environment','frost','visual','airQuality','radio','archive','observe','camera','webcam','surface','city','landmark','family','restricted'].includes(intent.kind) || (projection && search.value)))) await ask(text,true)
      else draft.value=(draft.value+' '+text).trim().slice(0,4000)
    })
  }
  if(busy.value) return stop()
  const attempt=++micAttempt
  if(orbit.value)beginCommand()
  opening.value=true
  error.value=''
  try {
    const finish=await capture(orbit.value)
    if(attempt!==micAttempt){void finish().catch(()=>{});return}
    endCapture=finish
    phase.value='listening'
    log('Микрофон включён')
    timer=window.setTimeout(mic,29000)
  } catch { if(attempt===micAttempt)error.value='Микрофон недоступен. Проверьте разрешение в браузере.' }
  finally { if(attempt===micAttempt)opening.value=false }
}
async function attach() {
  const item=file.value?.files?.[0]
  if(!item) return
  file.value!.value=''
  if(item.size>16000 || !/\.(txt|md)$/i.test(item.name)) {
    error.value='Выберите небольшой текстовый файл TXT или Markdown.'
    return
  }
  const text=(draft.value+'\n'+await item.text()).trim()
  if(text.length>4000) { error.value='В сообщении должно быть не больше 4000 символов.'; return }
  error.value=''
  draft.value=text
}
</script>

<template>
  <Transition name="retract" @after-leave="closing=false" @before-leave="(el: Element)=>el.setAttribute('inert','')">
    <Projection v-if="brief" :data="brief" :phase="phase" :current="spoken" :error="error"
                :voice-level="voiceLevel" @close="closeBrief" @stop="brief.complete?stop():closeBrief()" @play="replay"/>
  </Transition>
  <div class="shell" :inert="!!brief || closing" :class="{chat:!voice}">
    <aside v-if="!voice" class="sidebar" :class="{open:menu}">
      <div class="brand"><AssistantMark compact/>HIGH <b>ЭФИРИОН</b></div>
      <button class="primary" :disabled="busy||opening" @click="create">+ Новый разговор</button>
      <label class="search"><Search/><input placeholder="Поиск" aria-label="Поиск" v-model="query"/></label>
      <button class="nav selected" @click="menu=false;query=''"><MessageSquare/>Чаты</button>
      <button class="nav" @click="navigate('voice')"><AudioLines/>Голос</button>
      <label class="online"><input type="checkbox" v-model="search"/>Поиск в интернете</label>
      <div class="caption">Недавние</div>
      <div class="history">
        <button v-for="c in recent" :key="c.id" :class="{current:c.id===active}" :disabled="busy||opening" @click="select(c.id)">{{title(c)}}</button>
        <small v-if="!recent.length">{{query?'Нет совпадений':'Здесь появятся ваши чаты'}}</small>
      </div>
      <div class="profile"><AssistantMark mark compact/>М.А.Р.К <small>локально</small></div>
    </aside>
    <button v-if="menu" class="overlay" aria-label="Закрыть меню" @click="menu=false"></button>
    <main>
      <header>
        <div v-if="voice" class="brand"><AssistantMark compact/>HIGH <b>ЭФИРИОН</b></div>
        <template v-else>
          <button class="hamburger" title="Открыть меню" @click="menu=true"><Menu/></button>
          <strong class="title">{{title(thread)}}</strong>
          <button v-if="messages.length" class="quiet" title="Удалить разговор" :disabled="busy||opening" @click="remove"><Trash2/></button>
        </template>
        <nav>
          <button :aria-pressed="voice && !orbit" @click="navigate('voice')">Голос</button>
          <button :aria-pressed="!voice" @click="navigate('chat')">Чат</button>
          <button :aria-pressed="orbit" @click="navigate('orbit')">Орбита</button>
          <button v-if="radio.playing" title="Остановить радио" @click="radio.stop()">■ Радио</button>
        </nav>
        <div class="tools" v-if="voice">
          <span>{{search?'Поиск · Сеть':'Поиск · Выкл'}}</span>
          <button class="micro" :disabled="opening" @click="mic">{{phase==='listening'?'● Микрофон вкл':busy?'■ Остановить':'○ Микрофон выкл'}}</button>
        </div>
      </header>
      <Orbit v-if="orbit" ref="atlas" :radio="radio" v-model:online="search" :phase="phase" :speech-busy="busy||opening" :speech-error="error" @archive-read="archiveRead" @frost-read="frostRead" @present="presentObject" @observe="chooseCity" @camera-warning="cameraWarning">
        <template #default="{locationLabel,visualLabel}">
        <CommandDock v-model:open="dockOpen" :location-label="locationLabel" :visual-label="visualLabel" :phase="phase" :opening="opening" :level="voiceLevel"
          :result="dock" :error="error" @submit="submitCommand" @mic="mic" @stop="stop" @location="atlas?.openLocation()" @visual="atlas?.openVisual()"/>
        </template>
      </Orbit>
      <div v-else-if="voice" class="dashboard">
        <section class="metrics">
          <div>Система</div><b>Локальная модель</b>
          <label class="online"><input type="checkbox" v-model="search"/>Поиск в интернете</label>
          <div class="reading" v-for="(value,key) in timings" :key="key">{{key}}<i></i>{{value}}</div>
          <div class="gpu">Видеопамять</div>
          <div class="meter"><div :style="{width:(gpu.total && gpu.used!=null ? gpu.used/gpu.total*100 : 0)+'%'}"></div></div>
          <span v-if="gpu.total && gpu.used!=null">{{(gpu.used/1024).toFixed(1).replace('.',',')}} / {{gpu.total/1024}} ГБ</span>
          <span v-else>Нет данных</span>
        </section>
        <div class="center">
          <button class="orb" :aria-label="action" :disabled="opening" @click="mic"><Core :phase="phase" :fault="!!error"/></button>
          <div class="transcript">{{last('user') ? '«'+last('user')+'»' : phase==='listening'?'Говорите…':'Чем могу помочь?'}}</div>
          <div class="hint" :class="{error}" aria-live="polite">{{error || (phase==='listening'?'Нажмите ещё раз, чтобы отправить':phase==='thinking'?'Нажмите на круг, чтобы остановить':last('assistant')||'Нажмите на круг или Ctrl + Пробел')}}</div>
        </div>
        <section class="log"><div>Журнал действий</div><span v-for="(item,i) in events" :key="i">{{item}}</span></section>
      </div>
      <template v-else>
        <div class="feed" ref="feed">
          <div v-if="!messages.length" class="empty">
            <AssistantMark phase="ready"/><h1>Чем могу помочь?</h1>
            <button v-for="q in [...(search?['Кто такой Дарио Амодей?']:[]),'Состояние компьютера','Что нового в Эфирионе?']" :key="q" @click="draft=q;send()">{{q}}</button>
          </div>
          <article v-for="(m,i) in messages" :key="i" :class="m.role">
            <AssistantMark v-if="m.role==='assistant'" compact class="avatar"/>
            <div class="answer-body">
              <MessageText :text="m.text"/>
              <button v-if="m.brief" class="view-brief" :disabled="busy||opening" @click="brief=m.brief;error=''">Открыть проекцию ↗</button>
            </div>
            <button v-if="m.role==='assistant'" class="quiet" :disabled="busy||opening" title="Озвучить" @click="run(()=>speak(m.text))"><Volume2/></button>
          </article>
          <div class="caption" v-if="busy">{{phase==='listening'?'Слушаю…':phase==='speaking'?'Говорю…':'Думаю…'}}</div>
        </div>
        <div v-if="error" class="error notice" role="alert">{{error}}<button @click="error=''"><X/></button></div>
        <form @submit.prevent="send">
          <div class="composer">
            <textarea v-model="draft" aria-label="Сообщение" maxlength="4000" rows="1" placeholder="Напишите сообщение…" @keydown.enter.exact.prevent="send"></textarea>
            <input ref="file" type="file" hidden accept=".txt,.md" @change="attach">
            <button type="button" class="quiet" title="Вставить текст из файла" @click="file?.click()"><Plus/></button>
          </div>
          <button v-if="draft.trim()&&!busy" class="round" :disabled="opening" aria-label="Отправить"><ArrowUp/></button>
          <button v-else type="button" class="round" :aria-label="action" :disabled="opening" @click="mic"><Square v-if="busy" fill="currentColor"/><Mic v-else/></button>
        </form>
      </template>
    </main>
  </div>
</template>
