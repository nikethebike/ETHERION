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
  let url='',lastFetch=0,stamp=0,sequence=0,blocked=false
  function clearAudio(){
    audio.pause()
    audio.removeAttribute('src')
    audio.load()
    if(url)URL.revokeObjectURL(url)
    url=''
    stamp=0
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
    clearAudio()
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
      if(!fresh()||Date.now()-lastFetch>=REFRESH){
        status.value='Обновление сводки…'
        const [lon,lat]=location.value.point
        const res=await fetch('/api/radio/weather?'+new URLSearchParams({lat:String(lat),lon:String(lon)}),{headers,signal:request.signal})
        if(!res.ok)throw Error('Погодные данные недоступны')
        const data:Bulletin=await res.json()
        if(id!==sequence)return
        if(!Number.isFinite(data.observedAt)||typeof data.text!=='string'||Date.now()-data.observedAt>MAX_AGE)
          throw Error('Нет свежей сводки')
        bulletin.value=data
        lastFetch=Date.now()
      }
      if(!url||stamp!==bulletin.value!.observedAt){
        status.value='Синтез сводки…'
        const res=await fetch('/api/tts',{method:'POST',headers:{...headers,'Content-Type':'application/json'},
          signal:request.signal,body:JSON.stringify({text:'В эфире погодное радио Эфирион. '+location.value.name+'. '+bulletin.value!.text})})
        if(!res.ok)throw Error('Не удалось озвучить сводку')
        const blob=await res.blob()
        if(id!==sequence)return
        clearAudio()
        url=URL.createObjectURL(blob)
        audio.src=url
        stamp=bulletin.value!.observedAt
      }
      if(!fresh())throw Error('Нет свежей сводки')
      if(duck.value){status.value='Пауза на время диалога';schedule(1000);return}
      audio.currentTime=0
      await audio.play()
      if(id===sequence)status.value='В эфире · синтез Марка'
    }catch(error){
      if(id!==sequence||request.signal.aborted)return
      audio.pause()
      blocked=error instanceof DOMException&&error.name==='NotAllowedError'
      status.value=blocked?'Нажмите ▶ для звука':error instanceof Error?error.message:'Сводка недоступна'
      if(!blocked){
        clearAudio()
        bulletin.value=undefined
        lastFetch=0
        schedule(REPEAT)
      }
    }finally{if(controller===request)controller=undefined}
  }
  audio.onended=()=>{if(!active.value)return;status.value='До следующей сводки';schedule(REPEAT)}
  audio.onerror=()=>{if(!active.value||!url)return;status.value='Ошибка воспроизведения';clearAudio();schedule(REPEAT)}
  watch(volume,v=>{audio.volume=v},{immediate:true})
  watch(duck,busy=>{
    if(!active.value)return
    if(busy){
      if(!audio.paused)audio.pause()
      clearTimeout(timer)
      status.value='Пауза на время диалога'
    }else if(!blocked){
      if(url&&!audio.ended&&audio.currentTime>0&&fresh()){
        void audio.play().then(()=>{if(active.value)status.value='В эфире · синтез Марка'})
          .catch(()=>{if(active.value){blocked=true;status.value='Нажмите ▶ для звука'}})
      }else schedule(0)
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
    blocked=false
    audio.pause()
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
