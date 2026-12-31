import {ref,shallowRef,watch,onUnmounted,type Ref} from 'vue'
import {findPlaces,rows,type Weather,type Front} from './atlasLayers'
import {vessel,type Target,type Point} from './orbit'
import {familyFilter} from './satelliteFamilies'

export function useAtlas(online:Ref<boolean>,center:Ref<Point>,query:Ref<string>,google:Ref<boolean>,geocode:(text:string)=>Promise<Target[]>) {
  const googleKey=ref(''),googleStatus=ref(''),keyInput=ref('')
  const weather=shallowRef<Weather[]>([]),fronts=shallowRef<Front[]>([])
  const places=shallowRef<Target[]>([]),traffic=shallowRef<Target[]>([])
  const placeStatus=ref(''),meteoStatus=ref(''),frontStatus=ref(''),seaStatus=ref('')
  const jobs=new Map<string,AbortController>()
  function cancel(id:string){
    jobs.get(id)?.abort()
    jobs.delete(id)
  }
  function begin(id:string){
    cancel(id)
    const controller=new AbortController()
    jobs.set(id,controller)
    return controller.signal
  }
  function clearSearch(){
    cancel('cities')
    places.value=[]
    placeStatus.value=''
  }
  function setLandmarks(results:Target[],status:string){
    clearTimeout(typing)
    clearSearch()
    places.value=results.map(t=>({...t,landmark:true}))
    placeStatus.value=status
  }
  let typing=0
  watch(query,q=>{
    clearTimeout(typing)
    clearSearch()
    if(q.trim().length>=2&&!familyFilter(q))typing=window.setTimeout(()=>search(true),200)
  })
  onUnmounted(()=>clearTimeout(typing))
  watch(google,()=>{clearTimeout(typing);clearSearch()})
  async function search(localOnly=false){
    clearTimeout(typing)
    if(query.value.trim().length<2)return
    clearSearch()
    placeStatus.value='Поиск…'
    const signal=begin('cities')
    try {
      if(google.value){
        if(localOnly){placeStatus.value='Для поиска Google нажмите «Города»';return}
        const results=await geocode(query.value.trim())
        if(signal.aborted)return
        places.value=results
        placeStatus.value='Google Maps · '+results.length
        return
      }
      const local=await findPlaces(query.value.trim(),signal,'local')
      const remote=!localOnly&&online.value&&!googleKey.value
        ?await findPlaces(query.value.trim(),signal,'online').catch(()=>[]):[]
      const result=[...local,...remote.filter(r=>!local.some(l=>l.id===r.id))]
      if(signal.aborted)return
      places.value=result
      placeStatus.value=result.length?'GeoNames · '+result.length:localOnly?'':'Населённые пункты не найдены'
    } catch {if(!signal.aborted)placeStatus.value='Поиск недоступен. Повторите позже.'}
  }
  const area=()=>{
    const [lon,lat]=center.value
    return '?lat='+lat.toFixed(3)+'&lon='+lon.toFixed(3)
  }
  async function conditions(){
    if(!online.value)return
    const signal=begin('weather')
    meteoStatus.value='Загрузка…'
    weather.value=[]
    try {
      const samples=await rows<Weather>('weather'+area(),signal)
      if(signal.aborted)return
      const w=samples[0].current
      meteoStatus.value=w.time.slice(11)+' UTC · '+w.temperature_2m+' °C · облака '+w.cloud_cover+
        '% · '+w.precipitation+' мм · ветер '+w.wind_speed_10m+' м/с'
      weather.value=samples
    } catch {if(!signal.aborted)meteoStatus.value='Погода недоступна'}
  }
  async function forecast(){
    if(!online.value)return
    const signal=begin('fronts')
    frontStatus.value='Загрузка…'
    try {
      const features=await rows<Front>('fronts',signal)
      if(signal.aborted)return
      fronts.value=features.filter(f=>/front/i.test(f.properties.feat))
      frontStatus.value=fronts.value[0]?.properties.popupconte?.split('Valid:').pop()||'Прогноз недоступен'
    } catch {if(!signal.aborted)frontStatus.value='Нет связи с NOAA'}
  }
  function stopSea(){
    cancel('marine')
    seaStatus.value=''
    traffic.value=[]
  }
  async function marine(){
    if(!online.value)return
    stopSea()
    const signal=begin('marine')
    const live=new Map<string,{t:Target,time:number}>()
    seaStatus.value='Подключение…'
    try {
      const r=await fetch('/api/orbit/marine'+area(),{headers:{'X-Etherion':'web'},signal})
      if(!r.ok||!r.body){
        seaStatus.value=r.status===503?'На сервере нужен AISSTREAM_API_KEY':'Поток недоступен'
        return
      }
      const reader=r.body.pipeThrough(new TextDecoderStream()).getReader()
      seaStatus.value='Ожидание AIS…'
      let rest=''
      const timer=window.setInterval(()=>{
        for(const [id,rec] of live)if(Date.now()-rec.time>900000)live.delete(id)
        traffic.value=Array.from(live.values(),item=>item.t)
        seaStatus.value='AISStream · '+live.size+' судов за 15 мин'
      },3000)
      signal.addEventListener('abort',()=>clearInterval(timer),{once:true})
      try {
        while(!signal.aborted) {
          const {value,done}=await reader.read()
          if(done)break
          const messages=(rest+value).split('\n')
          rest=messages.pop()!
          for(const line of messages){
            const t=vessel(JSON.parse(line),true)
            if(t)live.set(t.id,{time:Date.now(),t})
          }
        }
      } finally {clearInterval(timer)}
      if(!signal.aborted)seaStatus.value='Соединение закрыто'
    } catch {if(!signal.aborted)seaStatus.value='Нет связи с AISStream'}
  }
  function clearWeather(){
    cancel('weather')
    meteoStatus.value=''
    weather.value=[]
  }
  function clearFronts(){
    cancel('fronts')
    fronts.value=[]
    frontStatus.value=''
  }
  function reset(){
    clearWeather()
    clearFronts()
    stopSea()
    clearSearch()
    keyInput.value=googleKey.value=googleStatus.value=''
  }
  watch(online,enabled=>{if(!enabled)reset()})
  onUnmounted(reset)
  return {setLandmarks,googleKey,googleStatus,keyInput,weather,fronts,traffic,places,placeStatus,search,
    conditions,meteoStatus,forecast,frontStatus,marine,seaStatus,stopSea,clearWeather,clearFronts}
}
