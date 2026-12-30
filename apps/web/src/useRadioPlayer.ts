import {computed,onBeforeUnmount,reactive,ref,shallowRef,watch,type Ref} from 'vue'
import type {Point} from './orbit'
import type {RadioAction,RadioQuery} from './radioIntent'
import {kiwiAudio} from './kiwiAudio'
import {attachStream} from './radioMedia'
import {radioTuning} from './radioTuning'
import {locateRadio,hasCoordinates,validPoint,type RadioLocation} from './radioLocation'
import {useWeatherRadio} from './useWeatherRadio'

export type Station={id:string,name:string,country:string,code:string,region:string,language:string,tags:string,
  derived?:boolean,approximate?:boolean,point:Point|null,codec:string,bitrate:number,checked:string,sdr?:{low:number,high:number,users:number,capacity:number},favorite?:boolean,played?:number}
type Tab='catalog'|'favorites'|'history'|'sdr'|'weather'
const api='/api/radio/'
async function request<T>(path:string,method='GET',signal?:AbortSignal):Promise<T>{
  const res=await fetch(api+path,{method,signal,headers:{'X-Etherion':'web'}})
  if(!res.ok)throw Error('Радиосервис недоступен')
  return res.json()
}
export function useRadioPlayer(online:Ref<boolean>,duck:Ref<boolean>){
  const audio=new Audio()
  let release=()=>{},startup=0
  const current=shallowRef<Station>(),items=shallowRef<Station[]>([]),saved=shallowRef<Station[]>([])
  const volume=ref(.25),open=ref(false),tab=ref<Tab>('catalog'),noise=ref(true)
  const status=ref(''),notice=ref(''),playing=ref(false),track=ref(''),logo=ref(''),loading=ref(false)
  const filters=reactive({country:'',name:'',city:'',genre:''})
  const favorites=computed(()=>saved.value.filter(s=>s.favorite))
  const receivers=shallowRef<Station[]>([]),sdrQuery=ref(''),khz=ref(10000),sdrStatus=ref('')
  let kiwi:ReturnType<typeof kiwiAudio>|undefined,directory:AbortController|undefined
  const filtered=computed(()=>{
    const q=sdrQuery.value.toLowerCase().trim()
    return receivers.value.filter(s=>(s.name+' '+s.country).toLowerCase().includes(q))
  })
  const list=computed(()=>tab.value==='sdr'?filtered.value:tab.value==='favorites'?favorites.value:tab.value==='history'?saved.value.filter(s=>s.played):tab.value==='catalog'?items.value:[])
  const location=shallowRef<RadioLocation>()
  let locating:AbortController|undefined
  const finding=ref(false)
  const storageKey='etherion.radio.points'
  const personal=shallowRef(new Map<string,Point>())
  const resolved=shallowRef(new Map<string,RadioLocation>())
  try{
    const entries=Object.entries(JSON.parse(localStorage.getItem(storageKey)||'{}'))
    for(const [id,p] of entries)if(validPoint(p))personal.value.set(id,p)
  }catch{ /* Local storage may be disabled. */ }
  function stored(s:Station):RadioLocation|undefined{
    if(hasCoordinates(s)&&!s.approximate)return
    const point=personal.value.get(s.id)
    return point?{point,height:145000,label:'Моя точка · сохранена в браузере'}:resolved.value.get(s.id)
  }
  function pinFor(s:Station){
    const place=stored(s)
    if(place&&!place.overview)return {...s,point:place.point,approximate:place.approximate,derived:true}
    if(hasCoordinates(s))return s
  }
  function locate(s:Station){
    locating?.abort()
    const controller=locating=new AbortController()
    const cached=stored(s)
    location.value=cached
    finding.value=!cached
    if(cached){fly.value?.(cached.point,cached.height);return}
    void locateRadio(s,controller.signal).then(place=>{
      if(controller.signal.aborted)return
      finding.value=false
      location.value=place
      if(!place)return
      if(!hasCoordinates(s)&&!place.overview){
        const next=new Map(resolved.value)
        if(next.size>=500)next.delete(next.keys().next().value!)
        next.set(s.id,place)
        resolved.value=next
      }
      fly.value?.(place.point,place.height)
    })
  }
  function setPoint(point?:Point){
    const s=current.value
    if(!s||s.sdr||hasCoordinates(s)||point&&!validPoint(point))return
    const next=new Map(personal.value)
    if(point)next.set(s.id,[...point])
    else next.delete(s.id)
    try{localStorage.setItem(storageKey,JSON.stringify(Object.fromEntries(next)))}
    catch{notice.value='Не удалось сохранить координаты в браузере.';return}
    personal.value=next
    locate(s)
  }
  const pins=computed(()=>{
    if(!open.value||!online.value)return []
    const pins=list.value.map(pinFor).filter(p=>p!==undefined)
    const station=current.value
    if(station&&location.value&&!location.value.overview&&!pins.some(p=>p.id===station.id)){
      const pin=pinFor(station)
      if(pin)pins.push(pin)
    }
    return pins
  })
  const analyser=shallowRef<AnalyserNode>()
  let context:AudioContext|undefined,session='',sequence=0,recorded=false
  let polling=0,timeout=0,alarmTimer=0,searching:AbortController|undefined
  const stopAt=ref(''),alarmAt=ref(''),alarmStation=ref('')
  const fly=shallowRef<(p:Point,h:number)=>void>()
  const localTime=(time:number)=>new Date(time).toLocaleTimeString('ru',{hour:'2-digit',minute:'2-digit'})
  const labels=ref(true)
  const weather=useWeatherRadio(online,duck,volume,disconnect)
  let tuning:ReturnType<typeof radioTuning>|undefined
  function endTuning(){
    tuning?.fade()
    tuning=undefined
  }
  watch(noise,on=>{if(!on)endTuning()})
  watch([volume,duck],()=>{
    audio.volume=volume.value*(duck.value ? .14 : 1)
    tuning?.level(audio.volume)
    kiwi?.level(audio.volume)
  },{immediate:true})
  function unlock(){
    try{
      if(!context){
        context=new AudioContext()
        analyser.value=context.createAnalyser()
        analyser.value.fftSize=256
        context.createMediaElementSource(audio).connect(analyser.value).connect(context.destination)
      }
      if(context.state==='suspended')void context.resume().catch(()=>{})
    }catch{ /* Native media playback remains available without Web Audio. */ }
  }
  async function library(action='',station=current.value){
    try{
      const path=action==='clear'?'clear':action&&station?action+'/'+station.id:'library'
      saved.value=await request<Station[]>(path,action?'POST':'GET')
      return true
    }catch{notice.value='Не удалось обновить медиатеку.';return false}
  }
  const favorite=(s:Station)=>favorites.value.some(f=>f.id===s.id)
  async function search(q:RadioQuery={},signal?:AbortSignal){
    if(!online.value)return
    searching?.abort()
    const controller=searching=new AbortController()
    loading.value=true
    tab.value='catalog'
    notice.value=''
    const params=new URLSearchParams()
    for(const [k,v] of Object.entries(q))if(v?.trim())params.set(k,v.trim())
    for(const k of Object.keys(filters) as (keyof typeof filters)[])filters[k]=params.get(k)||''
    const cancel=signal?AbortSignal.any([signal,controller.signal]):controller.signal
    try{
      const result=await request<{items:Station[],center:Point|null}>('search?'+params,'GET',cancel)
      if(cancel.aborted)return
      items.value=q.geo==='1'?result.items.filter(hasCoordinates):result.items
      if(!items.value.length)notice.value='Подходящих потоков нет. Измените запрос.'
      const location=result.center||({JP:[138,37],US:[-97,38],RU:[70,58],UA:[31,49]} as Record<string,Point>)[filters.country]
      if(location)fly.value?.(location,result.center?220000:3000000)
      return items.value
    }catch{
      if(!cancel.aborted){notice.value='Каталог недоступен. Повторите поиск позже.';items.value=[]}
    }finally{if(searching===controller)loading.value=false}
  }
  async function show(mode:Tab='catalog'){
    open.value=true
    tab.value=mode
    if(mode==='sdr'){
      if(!online.value||directory)return
      const {signal}=directory=new AbortController()
      sdrStatus.value='Загрузка KiwiSDR…'
      try{
        const rows=await request<Station[]>('sdr','GET',signal)
        if(signal.aborted)return
        receivers.value=rows
        sdrStatus.value=''
      }catch{if(!signal.aborted)sdrStatus.value='Каталог KiwiSDR недоступен. Повторите позже.'}
      finally{directory=undefined}
      return
    }
    void library()
    if(mode==='catalog'&&!items.value.length&&!loading.value)await search({geo:'1'})
  }
  function sleep(minutes:number){
    clearTimeout(timeout)
    stopAt.value=''
    if(minutes>0&&minutes<=1440){
      stopAt.value=localTime(Date.now()+minutes*60000)
      timeout=window.setTimeout(stop,minutes*60000)
    }
  }
  function alarm(time:string,s?:Station){
    clearTimeout(alarmTimer)
    alarmAt.value=alarmStation.value=''
    if(!s||!time)return
    unlock()
    const when=new Date(), [h,m]=time.split(':').map(Number)
    when.setHours(h,m,0,0)
    if(+when<=Date.now())when.setDate(when.getDate()+1)
    alarmAt.value=time
    alarmStation.value=s.name
    alarmTimer=window.setTimeout(()=>{alarm('');void play(s)},+when-Date.now())
  }
  async function metadata(){
    const token=session
    try{
      const r=await request<{title:string}>('metadata/'+token)
      if(session===token)track.value=r.title
    }catch{ /* Stream metadata is optional. */ }
  }
  function disconnect(){
    endTuning()
    locating?.abort()
    finding.value=false
    ++sequence
    clearTimeout(startup)
    kiwi?.close()
    kiwi=undefined
    release()
    release=()=>{}
    clearInterval(polling)
    session=track.value=''
    playing.value=recorded=false
    audio.pause()
    audio.removeAttribute('src')
    audio.load()
    if(logo.value)URL.revokeObjectURL(logo.value)
    logo.value=''
  }
  function stop(){
    weather.stop()
    disconnect()
    sleep(0)
    status.value='Остановлено'
  }
  audio.onplaying=()=>{
    if(!session)return
    endTuning()
    clearTimeout(startup)
    status.value='В эфире'
    playing.value=true
    if(!recorded){
      recorded=true
      void library('played')
      void metadata()
      polling=window.setInterval(metadata,12000)
    }
  }
  audio.onwaiting=()=>{if(session)status.value='Буферизация…'}
  audio.onerror=audio.onended=failed
  function failed(){
    if(!session)return
    disconnect()
    status.value='Поток прерван. Повторите или выберите другую станцию.'
  }
  async function play(s:Station,signal?:AbortSignal){
    if(!online.value)return false
    // Map pins can contain a derived town centre. Always tune the original station.
    if(s.derived)s=list.value.find(item=>item.id===s.id)??{...s,derived:false,approximate:false,point:null}
    if(s.sdr&&(!Number.isInteger(khz.value)||khz.value<s.sdr.low||khz.value>s.sdr.high)){
      sdrStatus.value='Для этого приёмника выберите '+s.sdr.low+'–'+s.sdr.high+' кГц.'
      return false
    }
    weather.stop()
    unlock()
    const switching=current.value&&(current.value.id!==s.id||s.sdr)&&(playing.value||session||status.value==='Подключение…')
    disconnect()
    if(switching&&noise.value&&context&&context.state!=='closed')tuning=radioTuning(context,audio.volume)
    current.value=s
    const id=sequence
    status.value='Подключение…'
    locate(s)
    try{
      if(s.sdr){
        if(!context||!analyser.value)throw Error()
        sdrStatus.value=''
        const frequency=khz.value
        const failure=()=>{
          if(id!==sequence)return
          disconnect()
          status.value='Приёмник занят или связь прервана. Выберите другой.'
        }
        kiwi=kiwiAudio(context,analyser.value,api+'sdr/'+s.id+'?khz='+frequency,audio.volume,()=>{
          if(id!==sequence)return
          endTuning()
          clearTimeout(startup)
          track.value='AM · '+frequency+' кГц'
          status.value=context?.state==='suspended'?'Нажмите ▶ для звука':'В эфире'
          playing.value=true
        },failure)
        startup=window.setTimeout(failure,28000)
        return true
      }
      const res=await request<{token:string,logo:boolean}>('prepare/'+s.id,'POST',signal)
      if(sequence!==id||signal?.aborted)return false
      session=res.token
      if(res.logo)void fetch(api+'logo/'+s.id,{headers:{'X-Etherion':'web'}}).then(async r=>{
        if(!r.ok)return
        const blob=await r.blob()
        if(id===sequence)logo.value=URL.createObjectURL(blob)
      }).catch(()=>{})
      release=attachStream(audio,'/radio/live/'+session,s.codec,failed)
      startup=window.setTimeout(failed,25000)
      const cancel=()=>{if(id===sequence)stop()}
      signal?.addEventListener('abort',cancel,{once:true})
      try{await audio.play()}finally{signal?.removeEventListener('abort',cancel)}
      if(id!==sequence)return false
      if(context?.state==='suspended')status.value='Нажмите ▶ для звука'
      return true
    }catch(e){
      if(sequence===id){
        disconnect()
        status.value=e instanceof DOMException&&e.name==='NotAllowedError'?'Нажмите ▶ для звука':'Поток недоступен'
      }
      return false
    }
  }
  function step(direction:number,signal?:AbortSignal){
    const stations=list.value.length?list.value:saved.value
    const index=stations.findIndex(s=>s.id===current.value?.id)
    const next=stations[(index<0?0:index+stations.length+direction)%stations.length]
    if(next)return play(next,signal)
  }
  async function command(cmd:RadioAction,signal:AbortSignal){
    const action=cmd.action
    if(action==='weatherStop'){if(weather.active)stop();else weather.stop();return 'Погодное радио выключено.'}
    if(action==='weatherRepeat'){if(!weather.active)return 'Сначала включите погодное радио.';weather.repeat();return 'Повторяю погодную сводку.'}
    if(action==='weather'){open.value=true;tab.value='weather';return weather.find(cmd.query?.city||'',signal)}
    if(action==='stop'){stop();return 'Радио выключено.'}
    if(!online.value)return 'Включите сеть для интернет-радио.'
    open.value=true
    if(action==='sdr'){
      await show('sdr')
      return sdrStatus.value||'На карте приёмники KiwiSDR. Задайте частоту и выберите точку для прослушивания.'
    }
    if(action==='save'&&current.value?.sdr&&!weather.active)return 'В избранное можно добавить станции интернет-радио.'
    if(action==='up'||action==='down'){
      volume.value=Math.max(0,Math.min(1,volume.value+(action==='up' ? .1 : -.1)))
      return 'Громкость радио '+Math.round(volume.value*100)+' %.'
    }
    if(action==='save'&&weather.active)return 'Погодное радио всегда доступно в отдельной вкладке.'
    if(action==='save')return current.value&&await library('add')?'Станция в избранном.':'Сначала выберите станцию.'
    if(action==='timer'){
      if(!playing.value&&!weather.active)return 'Сначала включите станцию.'
      if(!cmd.minutes||cmd.minutes>1440)return 'Укажите от одной минуты до суток.'
      sleep(cmd.minutes)
      return 'Выключу радио в '+stopAt.value+'.'
    }
    if(action==='track'&&weather.active)return 'Погодное радио. '+(weather.location?.name||'')+'.'
    if(action==='track')return playing.value?track.value||'Станция не передаёт название композиции.':'Радио выключено.'
    if(action==='next'||action==='prev')await step(action==='next'?1:-1,signal)
    else if(action==='resume'){
      await library()
      signal.throwIfAborted()
      const s=current.value||saved.value[0]
      if(s)await play(s,signal)
      else {await show();return 'Выберите первую станцию из каталога.'}
    }else{
      const rows=await search(cmd.query||{geo:'1'},signal)
      if(!rows?.length)return notice.value
      if(action!=='play')return 'В выборке станций — '+rows.length+'. '+rows.slice(0,3).map(s=>s.name).join(', ')+'.'
      const candidates=cmd.query?.name?rows.slice(0,1):rows.slice(0,3)
      for(const row of candidates){
        signal.throwIfAborted()
        if(await play(row,signal)||status.value.includes('▶')||current.value!==row||status.value==='Остановлено')break
      }
    }
    return playing.value?'Включаю '+current.value?.name+', сэр.':status.value||'Выберите станцию.'
  }
  watch(online,v=>{if(!v){searching?.abort();directory?.abort();stop();alarm('');open.value=false}})
  onBeforeUnmount(()=>{searching?.abort();directory?.abort();stop();alarm('');void context?.close()})
  return reactive({khz,sdrQuery,sdrStatus,weather,open,tab,items,filters,loading,search,show,library,favorite,favorites,saved,list,pins,labels,
    current,location,finding,personal,setPoint,pinFor,notice,track,logo,playing:computed(()=>playing.value||weather.active),status,noise,volume,analyser,play,step,stop,sleep,stopAt,alarm,alarmAt,alarmStation,command,fly,unlock})
}
export type RadioPlayer=ReturnType<typeof useRadioPlayer>
