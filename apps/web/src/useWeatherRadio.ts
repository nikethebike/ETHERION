import {onBeforeUnmount,reactive,ref,shallowRef,watch,type Ref} from 'vue'
import {resolveCity} from './orbitObserver'
import type {Target} from './orbit'

type Bulletin={text:string,observedAt:number,source:string,warnings:string,refreshSeconds:number}
const REPEAT=60000, REFRESH=900000, MAX_AGE=3600000
const headers={'X-Etherion':'web'}

export function useWeatherRadio(online:Ref<boolean>,duck:Ref<boolean>,volume:Ref<number>,onStart:()=>void){
  const audio=new Audio()
  const active=ref(false),status=ref(''),city=ref(''),choices=shallowRef<Target[]>([])
  const location=shallowRef<Target>(),bulletin=shallowRef<Bulletin>()
  const resolving=ref(false)
  let timer=0,controller:AbortController|undefined,lookup:AbortController|undefined
  let url='',lastFetch=0,sequence=0,blocked=false,index=0
  let parts:string[]=[],clips:Promise<Blob>[]=[]
  let synthesis=new AbortController()
  function resetClips(){
    synthesis.abort()
    synthesis=new AbortController()
    index=0
    parts=[]
    clips=[]
    clearAudio()
  }
  async function render(text:string,signal:AbortSignal){
    const res=await fetch('/api/tts',{method:'POST',headers:{...headers,'Content-Type':'application/json'},
      signal,body:JSON.stringify({text})})
    if(!res.ok)throw Error('Не удалось озвучить сводку. Проверьте локальный синтез речи.')
    const blob=await res.blob()
    if(blob.size<=44||!blob.type.startsWith('audio/'))throw Error('Синтезатор вернул пустую запись')
    return blob
  }
  function clip(i:number){
    if(!clips[i]){
      const cache=clips
      const pending=cache[i]=render(parts[i],synthesis.signal)
      // A prefetched clip can fail while the previous one is playing.
      pending.catch(()=>{if(cache[i]===pending)delete cache[i]})
    }
    return clips[i]
  }
  function clearAudio(){
    audio.pause()
    audio.removeAttribute('src')
    audio.load()
    if(url)URL.revokeObjectURL(url)
    url=''
  }
  function stop(){
    ++sequence
    active.value=false
    clearTimeout(timer)
    controller?.abort()
    lookup?.abort()
    lookup=undefined
    resolving.value=false
    controller=undefined
    resetClips()
    bulletin.value=undefined
    lastFetch=0
    blocked=false
    status.value='Остановлено'
  }
  function schedule(delay:number){
    clearTimeout(timer)
    if(active.value&&!blocked)timer=window.setTimeout(()=>void cycle(),delay)
  }
  function fresh(){return !!bulletin.value && Date.now()-bulletin.value.observedAt<=MAX_AGE}
  async function cycle(){
    if(!active.value||!location.value||controller||blocked)return
    if(duck.value){status.value='Пауза на время диалога';schedule(1000);return}
    const id=sequence, request=controller=new AbortController()
    try{
      if(!fresh()||(index===0&&Date.now()-lastFetch>=REFRESH)){
        status.value='Обновление сводки…'
        const [lon,lat]=location.value.point
        const res=await fetch('/api/radio/weather?'+new URLSearchParams({lat:String(lat),lon:String(lon)}),{headers,signal:request.signal})
        if(!res.ok)throw Error('Погодные данные недоступны')
        const data:Bulletin=await res.json()
        if(id!==sequence)return
        if(!Number.isFinite(data.observedAt)||typeof data.text!=='string'||Date.now()-data.observedAt>MAX_AGE)
          throw Error('Нет свежей сводки')
        if(data.observedAt!==bulletin.value?.observedAt||data.text!==bulletin.value?.text){
          resetClips()
          const city=location.value.name.split(' · ')[0]
          parts=['В эфире погодное радио Эфирион. '+city+'.',...data.text.split(/(?<=[.!?])\s+/u).filter(Boolean)]
        }
        bulletin.value=data
        lastFetch=Date.now()
      }
      if(!url){
        status.value='Синтез сводки · '+(index+1)+' из '+parts.length
        const blob=await clip(index)
        if(id!==sequence)return
        url=URL.createObjectURL(blob)
        audio.src=url
      }
      if(!fresh())throw Error('Нет свежей сводки')
      if(duck.value){status.value='Пауза на время диалога';schedule(1000);return}
      await audio.play()
      if(id===sequence&&index+1<parts.length)void clip(index+1)
      if(id===sequence)status.value='В эфире · синтез Марка'
    }catch(error){
      if(id!==sequence||request.signal.aborted)return
      if(duck.value){status.value='Пауза на время диалога';schedule(1000);return}
      audio.pause()
      blocked=error instanceof DOMException&&error.name==='NotAllowedError'
      status.value=blocked?'Нажмите ▶ для звука':error instanceof Error?error.message:'Сводка недоступна'
      if(!blocked){
        clearAudio()
        schedule(REPEAT)
      }
    }finally{if(controller===request)controller=undefined}
  }
  audio.onended=()=>{
    if(!active.value||!url)return
    clearAudio()
    if(++index<parts.length){schedule(0);return}
    index=0
    status.value='До следующей сводки'
    schedule(REPEAT)
  }
  audio.onerror=()=>{if(!active.value||!url)return;status.value='Ошибка воспроизведения';clearAudio();schedule(REPEAT)}
  watch(volume,v=>{audio.volume=v},{immediate:true})
  watch(duck,busy=>{
    if(!active.value)return
    if(busy){
      if(!audio.paused)audio.pause()
      clearTimeout(timer)
      status.value='Пауза на время диалога'
    }else if(!blocked){
      schedule(0)
    }
  })
  function start(place:Target){
    stop()
    if(!online.value)return 'Включите сеть для погодного радио.'
    onStart()
    location.value=place
    city.value=place.name
    choices.value=[]
    active.value=true
    status.value='Подготовка сводки…'
    schedule(0)
    return 'Готовлю погодную сводку. '+place.name+'.'
  }
  async function find(name:string,signal?:AbortSignal){
    if(!online.value)return 'Включите сеть для погодного радио.'
    if(!name.trim()){
      if(location.value)return start(location.value)
      status.value='Введите название города.'
      return status.value
    }
    lookup?.abort()
    const own=lookup=new AbortController()
    const cancel=signal?AbortSignal.any([own.signal,signal]):own.signal
    resolving.value=true
    city.value=name
    choices.value=[]
    try{
      const rows=await resolveCity(name.trim(),cancel)
      if(cancel.aborted||lookup!==own)return ''
      if(!rows.length){status.value='Город не найден. Уточните название.';return status.value}
      if(rows.length===1)return start(rows[0])
      choices.value=rows.slice(0,12)
      status.value='Уточните город в списке.'
      return status.value
    }catch{
      if(!cancel.aborted){status.value='Поиск города недоступен.';return status.value}
      return ''
    }finally{if(lookup===own){lookup=undefined;resolving.value=false}}
  }
  function repeat(){
    if(!active.value||controller)return
    if(blocked&&url&&fresh()&&!duck.value){
      blocked=false
      void cycle()
      return
    }
    blocked=false
    index=0
    clearAudio()
    schedule(0)
  }
  function visibility(){
    if(!document.hidden&&active.value&&!fresh()){
      audio.pause()
      schedule(0)
    }
  }
  document.addEventListener('visibilitychange',visibility)
  watch(online,v=>{if(!v)stop()})
  onBeforeUnmount(()=>{document.removeEventListener('visibilitychange',visibility);stop()})
  return reactive({active,status,city,choices,location,bulletin,resolving,find,start,stop,repeat})
}
