<script setup lang="ts">
import {computed, nextTick, onMounted, onUnmounted, reactive, ref, shallowRef, shallowReactive, watch} from 'vue'
import {geoContains,geoDistance, geoGraticule10, geoOrthographic, geoPath} from 'd3-geo'
import {feature} from 'topojson-client'
import type {Topology} from 'topojson-specification'
import atlas from 'world-atlas/countries-110m.json'
import {Activity,Building2,ChevronRight,Cloud,CloudRain,Crosshair,Layers3,MapPin,Orbit as OrbitIcon,PanelRightClose,PanelRightOpen,Plane,RefreshCw,Satellite,Search,Ship,Sun,X} from '@lucide/vue'
import {countryMatches,countryTarget,countryByNumber,nearestPlace} from './orbitPlaces'
import {symbolUrl,targetSymbol} from './mapSymbols'
import OrbitObjectCard from './OrbitObjectCard.vue'
import OrbitVisualPanel from './OrbitVisualPanel.vue'
import {visualKeys,visualPresets,type VisualPreset} from './orbitVisual'
import FrostJourneyPanel from './FrostJourneyPanel.vue'
import {useFrostJourney} from './useFrostJourney'
import {useFrostRadio} from './useFrostRadio'
import type {FrostAction,FrostPoint} from './frostJourney'
import OrbitCameraPanel from './OrbitCameraPanel.vue'
import OrbitCameraGrid from './OrbitCameraGrid.vue'
import {useOrbitCameras} from './useOrbitCameras'
import type {CameraAction,RoadCamera} from './orbitCameras'
import {useOrbitRegistry,objectBrief} from './orbitRegistry'
import type {Brief} from './research'
const emit=defineEmits<{archiveRead:[message:string],frostRead:[message:string],observe:[city:Target],present:[brief:Brief,project:boolean],cameraWarning:[message:string]}>()
import OrbitRadioPanel from './OrbitRadioPanel.vue'
import type {RadioPlayer} from './useRadioPlayer'
const props=defineProps<{phase:string,speechBusy:boolean,speechError:string,radio:RadioPlayer}>()
props.radio.fly=fly
onUnmounted(()=>{if(props.radio.fly===fly)props.radio.fly=undefined})
function radioPanel(){
  visualOpen.value=false
  frost.tv=false
  closeArchive()
  closeSky()
  cams.reset()
  selected.value=''
  following.value=catalog.value=collapsed.value=false
  nextTick(()=>scroll.value?.scrollTo(0,0))
}
import {trafficHistory} from './traffic'
import SkyChart from './SkyChart.vue'
import {aboveHorizon,civilCatalogue,describeSky,resolveCity,type Observation} from './orbitObserver'
import {useTimeline} from './useTimeline'
import Earth from './Earth.vue'
import EarthArchive from './EarthArchive.vue'
import type {ArchiveQuery} from './earthArchive'
const archiveView=ref<InstanceType<typeof EarthArchive>>()
const archiveCenter=ref<Point>()
function openArchive(){
  frost.tv=false
  archiveCenter.value=[...center.value]
  cams.reset()
  closeSky()
  selected.value=''
  following.value=false
}
function closeArchive(){
  if(!archiveCenter.value)return false
  archiveCenter.value=undefined
  return true
}
async function compareEarth(query:ArchiveQuery,signal:AbortSignal){
  if(!online.value)return 'Включите интернет в Орбите для доступа к архиву снимков.'
  openArchive()
  await nextTick()
  signal.throwIfAborted()
  return archiveView.value?.start(query,signal)??''
}
import {languages,modes,type Mode,type Language} from './orbitMaps'
import {archive} from './orbitArchive'
import IonControls from './IonControls.vue'
import {usesGoogle,type IonSettings} from './ionLayers'
const ion=ref<IonSettings>({image:0,model:0,terrain:false})
const ionStatus=ref('')
const mapMode=ref<Mode>('satellite')
const language=ref<Language>('ru')
const showArchive=ref(false)
const report=ref(-1)
function toggleArchive(){
  report.value=-1
  if(showArchive.value)fly([35.5,49.5],1100000)
}
import LaunchCalendar from './LaunchCalendar.vue'
import SurfaceControls from './SurfaceControls.vue'
import WorldControls from './WorldControls.vue'
import {useWorld} from './orbitWorld'
import NetworkControls from './NetworkControls.vue'
import {useConnectivity} from './connectivity'
import AirControls from './AirControls.vue'
import {useAirQuality} from './orbitAir'
import {useSurface} from './orbitSurface'
import WeatherControls from './WeatherControls.vue'
import type {EnvironmentLayer} from './orbitIntent'
const weatherPanel=ref<HTMLDetailsElement>()
const weatherControls=ref<InstanceType<typeof WeatherControls>>()
const surfacePanel=ref<HTMLElement>()
import type {WeatherFrame,LayerState} from './weatherFields'
const weatherFrame=ref<WeatherFrame>({})
const weatherState=reactive<LayerState>({})
import {bodies} from './space'
import {useAtlas} from './useAtlas'

const collapsed=ref(false)
const visualOpen=ref(true)
const visualPreset=ref<VisualPreset>('normal')
const visualScope=ref(false)
const visualContrast=ref(100)
const renderFilter=computed(()=>[visualPresets[visualPreset.value].filter,visualContrast.value!==100?'contrast('+visualContrast.value+'%)':''].filter(v=>v&&v!=='none').join(' ')||'none')
function setVisual(preset:VisualPreset){
  visualPreset.value=preset
  if(preset==='normal'){visualScope.value=false;visualContrast.value=100}
  collapsed.value=false
  visualOpen.value=true
  return 'Визуальный режим '+visualPresets[preset].name+' включён.'
}
function visualKey(event:KeyboardEvent){
  if(event.ctrlKey||event.metaKey||event.altKey||event.repeat||event.isComposing)return
  if(event.target instanceof HTMLElement&&(event.target.isContentEditable||event.target.closest('input,textarea,select')))return
  if(onboard.value&&event.code==='KeyH'){
    showHud.value=!showHud.value
    return
  }
  const preset=visualKeys[Number(event.key)-1]
  if(!/^[1-6]$/.test(event.key)||!preset)return
  event.preventDefault()
  setVisual(preset)
}
onMounted(()=>window.addEventListener('keydown',visualKey))
onUnmounted(()=>window.removeEventListener('keydown',visualKey))
const catalog=ref(false)
const scroll=ref<HTMLElement>()
const locationInput=ref<HTMLInputElement>()
function openVisual(){
  visualOpen.value=true
  collapsed.value=false
}
async function openLocation(){
  closeSky()
  cams.panel=false
  visualOpen.value=false
  collapsed.value=false
  await nextTick()
  locationInput.value?.focus()
}
const frost=reactive(useFrostJourney())
const frostComms=reactive(useFrostRadio(computed(()=>frost.enabled),computed(()=>props.speechBusy||props.phase!=='ready'||props.radio.playing),computed(()=>frost.revision),()=>({route:frost.route,frame:frost.frame,demo:frost.demo})))
function frostFly(point:FrostPoint){
  if(!frost.enabled)return
  if(fallback.value){center.value=point;zoom.value=1.5;return}
  if(!ready.value){pendingView=()=>frostFly(point);return}
  following.value=false
  selected.value=''
  nextTick(()=>{if(frost.enabled)earth.value?.sleighView()})
}
function frostOpen(){
  visualOpen.value=false
  closeArchive()
  closeSky()
  cams.reset()
  following.value=catalog.value=collapsed.value=false
  selected.value=''
  frost.open()
  nextTick(()=>scroll.value?.scrollTo(0,0))
  frostFly(frost.frame.point)
}
function frostClose(){
  if(frost.tv)earth.value?.cancelTravel()
  frostComms.disable()
  frost.close()
}
function frostCommand(action:FrostAction){
  if(action==='close'){frostClose();return 'Новогоднее путешествие закрыто.'}
  if(action==='radioOff'){frostComms.disable();return 'Праздничная рация выключена.'}
  if(action==='radioOn'||action==='radioRepeat'){
    if(!frost.enabled)frostOpen()
    if(action==='radioRepeat')frostComms.repeat()
    else frostComms.enable()
    return 'Праздничная рация открыта. Слушаем вымышленные переговоры.'
  }
  if(!frost.enabled||action==='open'||action==='replay'||action==='tv'){
    frostOpen()
  }
  return frost.command(action)
}
watch(()=>frost.tv,on=>{
  if(on)frostFly(frost.frame.point)
})
watch(()=>frost.frame.point,p=>{
  if(fallback.value&&frost.tv)center.value=p
})
const icons={space:OrbitIcon,geo:Satellite,seismic:Activity,air:Plane,ships:Ship,city:MapPin}
watch(catalog,()=>scroll.value?.scrollTo(0,0))
const localModel=ref(false)
const onboard=ref<import('./station').SatelliteView>()
const lensZoom=ref(1)
const showHud=ref(true)
function closeSatelliteView(){
  if(!onboard.value)return false
  setSatelliteView()
  return true
}
function setSatelliteView(mode?:import('./station').SatelliteView){
  const t=current.value
  if(!t?.sat||!earth.value)return
  if(mode&&!onboard.value)showHud.value=true
  following.value=true
  earth.value.focus(t,false,localModel.value,mode)
}
const destinations=[{id:'system',name:'Система'},{id:'galaxy',name:'Галактика'},{id:'universe',name:'Вселенная'}]
const far=ref(false)
const paused=ref(matchMedia('(prefers-reduced-motion: reduce)').matches)
const place=ref('')
const label=computed(()=>[...destinations,...bodies].find(b=>b.id===place.value)?.name)
function go(id:string,finish?:(ok:boolean)=>void) {
  frost.tv=false
  cams.reset()
  closeSky()
  following.value=false
  selected.value=''
  earth.value?.go(id,finish)
}
function sceneCommand(id:string,signal:AbortSignal){
  if(fallback.value)throw Error('Для перехода нужна 3D-сцена. Сейчас доступна только карта.')
  if(!ready.value||!earth.value)throw Error('Сцена загружается. Повторите команду чуть позже.')
  signal.throwIfAborted()
  return new Promise<boolean>(resolve=>{
    const cancel=()=>{earth.value?.cancelTravel();resolve(false)}
    signal.addEventListener('abort',cancel,{once:true})
    go(id,ok=>{
      signal.removeEventListener('abort',cancel)
      resolve(ok)
    })
  })
}

let pendingView:(()=>void)|undefined
const ready=ref(false)
function sceneReady(){
  ready.value=true
  if(pendingView)pendingView()
  else route()
  pendingView=undefined
}
function route() {
  if(location.hash.startsWith('#space')) go(location.hash.split('/')[1]||'system')
  else if(location.hash==='#orbit' && far.value) go('')
}
window.addEventListener('hashchange',route)
onUnmounted(()=>window.removeEventListener('hashchange',route))
const earth=ref<InstanceType<typeof Earth>>()
const fallback=ref(false)
function useFallback(){
  onboard.value=undefined
  fallback.value=true
  zoom.value=1
  const queued=pendingView
  pendingView=undefined
  if(queued)queued()
  else if(frost.enabled)frostFly(frost.frame.point)
}
import {categories,cities, fetchLayer, locate, type Point, type Target, type Layer} from './orbit'

const online=defineModel<boolean>('online',{required:true})
watch(online,value=>{if(!value)closeArchive()})
const feeds={
  worldair:{title:'Рейсы мира',source:'OpenSky · 2 мин',interval:120},
  sat_weather:{title:categories.sat_weather,source:'CelesTrak · Weather',interval:7200},
  sat_science:{title:categories.sat_science,source:'CelesTrak · Science',interval:7200},
  sat_resource:{title:categories.sat_resource,source:'CelesTrak · Resource',interval:7200},
  sat_galileo:{title:categories.sat_galileo,source:'CelesTrak · Galileo',interval:7200},
  rassvet:{title:categories.rassvet,source:'CelesTrak · RASSVET',interval:7200},
  space:{title:'Станции',source:'CelesTrak · SGP4',interval:7200},
  geo:{title:'Спутники GEO',source:'CelesTrak · GEO',interval:7200},
  seismic:{title:'Землетрясения',source:'USGS · M2.5+ / 24 ч',interval:300},
  air:{title:'Авиация',source:'ADSB.lol · 278 км',interval:20},
  ships:{title:'Суда AIS',source:'Fintraffic · Финляндия',interval:30}
}
type Feed=keyof typeof feeds
const keys:Feed[]=['space','rassvet','geo','seismic','air','worldair','ships','sat_weather','sat_science','sat_resource','sat_galileo']
const feedIcon=(key:Feed)=>key==='worldair'?'air':key in categories?'space':key as Layer
const colors:Record<Layer,string>={space:'#fff300',geo:'#80efc8',air:'#68eaff',seismic:'#ff8056',city:'#dde7ee',ships:'#53aeff'}
const enabled=reactive<Record<Feed,boolean>>({rassvet:false,worldair:false,sat_weather:false,sat_science:false,sat_resource:false,sat_galileo:false,air:false,space:true,geo:true,seismic:true,ships:false})
const data=shallowReactive<Partial<Record<Feed,Awaited<ReturnType<typeof fetchLayer>>>>>({})
const status=reactive<Partial<Record<Feed,string>>>({})
const pending=new Map<Feed,AbortController>()
const {now,real,utc,live,rate,seek,play,reset:goLive}=useTimeline()
const pageSize=ref(100)
watch(catalog,()=>pageSize.value=100)
const center=ref<Point>([29,9])
const zoom=ref(1)
const surface=reactive(useSurface(online,center,now,live))
const world=useWorld(online,live,center)
const net=useConnectivity(online,live)
const airQuality=useAirQuality(online,live,center)
function environmentCommand(layer:EnvironmentLayer,on:boolean){
  visualOpen.value=false
  frost.tv=false
  if(!online.value||fallback.value)return 'Включите сеть и трёхмерную карту.'
  if(on&&!live.value&&(layer==='perimeters'||layer==='lightning'))return 'Верните часы в режим «Сейчас».'
  if(on){
    closeSky()
    cams.reset()
    following.value=catalog.value=collapsed.value=false
    selected.value=''
  }
  if(layer==='contours'||layer==='perimeters'){
    surface[layer]=on
    if(on&&layer==='contours')surface.heat=true
    if(on)nextTick(()=>surfacePanel.value?.scrollIntoView({block:'start'}))
  }else{
    weatherControls.value?.setLayer(layer,on)
    if(on&&weatherPanel.value){
      weatherPanel.value.open=true
      nextTick(()=>weatherPanel.value?.scrollIntoView({block:'start'}))
    }
  }
  if(!on)return 'Слой выключен.'
  if(layer==='lightning')return 'Показываю вспышки молний в зоне обзора спутников над Америкой.'
  if(layer==='perimeters')return 'Загружаю обновлённые за неделю контуры природных пожаров в США.'
  if(layer==='contours')return 'Показываю линии интенсивности тепловой карты.'
  return 'Включаю глобальное поле по прогнозу погоды.'
}
function airCommand(mode:'world'|'local'|'off'){
  visualOpen.value=false
  if(mode==='off'){
    airQuality.enabled=false
    return 'Слой качества воздуха выключен.'
  }
  if(!online.value||fallback.value)return 'Для качества воздуха нужны интернет и трёхмерная карта.'
  if(!live.value)return 'Качество воздуха доступно в режиме «Сейчас».'
  closeSky()
  cams.reset()
  following.value=catalog.value=collapsed.value=false
  selected.value=''
  airQuality.focus(mode==='local')
  nextTick(()=>scroll.value?.scrollTo(0,0))
  return mode==='local'?'Запрашиваю качество воздуха в центре карты.':'Открываю карту качества воздуха по городам мира.'
}
function surfaceCommand(layer:'points'|'heat'|'lights'|'traffic'|'borders',on:boolean){
  visualOpen.value=false
  if(!online.value)return 'Включите сеть в Орбите для загрузки данных.'
  if(fallback.value)return 'Для этого слоя нужна трёхмерная карта.'
  if(on){
    cams.reset()
    closeSky()
    selected.value=''
    following.value=collapsed.value=catalog.value=false
    scroll.value?.scrollTo(0,0)
    if(layer==='lights'&&surface.lights)void surface.scan()
  }
  if(layer==='traffic'||layer==='borders'){
    surface.roads[layer].enabled=on
    if(!on)return 'Выключил слой, сэр.'
    if(!live.value)return 'Выберите текущее время. Архива у этого источника нет.'
    if(layer==='traffic'){
      fly([-3.7038,40.417],25000)
      return 'Запрашиваю загруженность дорог Мадрида.'
    }
    fly([-106,32],3600000)
    return 'Запрашиваю статусы пунктов въезда в США из Канады и Мексики.'
  }
  surface[layer]=on
  if(!on)return 'Выключил слой, сэр.'
  if(layer==='lights')return 'Запрашиваю расположение светофоров в радиусе полутора километров от центра карты. Фазы сигнала неизвестны.'
  return layer==='heat'?'Включаю тепловую карту спутниковых термоточек.':'Показываю тепловые аномалии. Не все они связаны с пожарами.'
}
const cams=reactive(useOrbitCameras(online,center,zoom,seek,goLive,fly,live,now))
watch(()=>live.value?cams.opened.map(c=>{
  const state=cams.states[c.id]?.state
  if(c.fault)return 'Fintraffic сообщает о возможной неисправности станции.'
  if(state==='unavailable')return 'Не удалось получить снимок с камеры.'
  if(state==='stale')return 'Последний снимок с камеры старше получаса.'
  if(state==='fallback')return 'Эфир недоступен. Показываю резервный снимок.'
  if(state==='unknown')return 'Не удалось подтвердить время снимка.'
  return ''
}).find(Boolean):undefined,message=>{
  if(message)emit('cameraWarning',message)
})
watch(()=>cams.panel,visible=>{
  if(!visible&&cams.opened.length>1)cams.open([])
})
function enterCameras(){
  visualOpen.value=false
  frost.tv=false
  if(!online.value)return
  selected.value=''
  following.value=false
  closeSky()
  collapsed.value=false
  catalog.value=false
  cams.enter()
  scroll.value?.scrollTo(0,0)
}
function showCameraLayer(){
  const initial=!cams.enabled
  enterCameras()
  if(initial&&cams.enabled&&!fallback.value)fly(cams.source.point,cams.source.height)
}
function openRoad(c:RoadCamera){
  enterCameras()
  cams.pick(c)
}
function cameraCommand(action:CameraAction,signal:AbortSignal){
  if(action.mode==='project'&&fallback.value)return 'Проекция доступна только на трёхмерной карте.'
  if(action.mode!=='close')enterCameras()
  return cams.command(action,signal)
}
const region=ref<Point>([...center.value])
const selected=ref('')
const pickedPlace=shallowRef<Target>()
const countryResults=computed(()=>countryMatches(query.value))
let locationRequest:AbortController|undefined
function cancelLocation(){locationRequest?.abort();locationRequest=undefined}
onUnmounted(cancelLocation)
watch(selected,cancelLocation)
function selectCountry(code:string){
  const country=countryTarget(code)
  if(country)focus(country)
}
const query=ref('')
watch(query,q=>{catalog.value=!!q.trim();scroll.value?.scrollTo(0,0)})
const following=ref(false)
const clouds=ref(true)
const lights=ref(true)
const {setLandmarks,googleKey,googleStatus,keyInput,weather,fronts,traffic,places,placeStatus,search,
  conditions,meteoStatus,forecast,frontStatus,marine,seaStatus,stopSea,clearWeather,clearFronts}=useAtlas(online,center,query,computed(()=>online.value&&!fallback.value&&usesGoogle(ion.value)),
    text=>earth.value?.googleSearch(text)??Promise.resolve([]))
function switchMap(mode:Mode){
  if(ion.value.image)ion.value={...ion.value,image:0}
  mapMode.value=mode
}
watch(ion,(settings,old)=>{
  if(settings.image!==old.image||settings.model!==old.model){
    if(settings.image||settings.model===2275207)mapMode.value='satellite'
    googleKey.value=''
  }
})
watch(mapMode,mode=>{
  if(mode!=='satellite')ion.value={...ion.value,image:0,model:ion.value.model===2275207?0:ion.value.model}
})
const ionMessage=computed(()=>[ionStatus.value,ion.value.model?googleStatus.value:''].filter(Boolean).join(' · '))
const visibleWeather=computed(()=>live.value?weather.value:[])
const visibleFronts=computed(()=>live.value?fronts.value:[])
function fly(p:Point,h:number){
  frost.tv=false
  if(!ready.value&&!fallback.value){pendingView=()=>fly(p,h);return}
  selected.value=''
  following.value=false
  if(fallback.value){
    center.value=p
    zoom.value=Math.min(80,Math.max(1,15000000/h))
  }else earth.value?.fly(p,h)
}
function weatherHere(){
  const point:Point=[...center.value]
  conditions()
  fly(point,1030000)
}
const coords=([lon,lat]:Point)=>lat.toFixed(2)+'° / '+lon.toFixed(2)+'°'
const clock=(time:number)=>new Date(time).toISOString().slice(11,19)
const layerRequests=new Map<Feed,ReturnType<typeof fetchLayer>>()
async function update(key:Feed) {
  if(!online.value || !enabled[key] || pending.has(key)) return
  const job=new AbortController()
  pending.set(key,job)
  status[key]='Приём…'
  try {
    const request=fetchLayer(key,region.value,job.signal)
    layerRequests.set(key,request)
    const result=await request
    if(job.signal.aborted) return
    data[key]=result
    status[key]=''
  } catch {
    if(!job.signal.aborted) status[key]='Нет связи'
  } finally {
    if(pending.get(key)===job){
      pending.delete(key)
      layerRequests.delete(key)
    }
  }
}
function reset(key:Feed) {
  layerRequests.delete(key)
  pending.get(key)?.abort()
  pending.delete(key)
  delete data[key]
  status[key]=''
}
function scan() {
  reset('air')
  region.value=[...center.value]
  update('air')
}
const timers:number[]=[]
for(const key of keys) {
  watch(()=>online.value && enabled[key],on=>{
    reset(key)
    if(on) key==='air'?scan():update(key)
  },{immediate:true})
  timers.push(window.setInterval(()=>{if(!document.hidden) update(key)},feeds[key].interval*1000))
}
const stations=computed(()=> {
  const sources:Feed[]=['space','rassvet','sat_weather','sat_science','sat_resource','sat_galileo']
  const seen=new Set((data.geo?.items||[]).map(t=>t.id.slice(1)))
  return sources.flatMap(k=>data[k]?.items||[]).flatMap(item=>{
    if(seen.has(item.id.slice(1)))return []
    seen.add(item.id.slice(1))
    const loc=locate(item.sat!,now.value)
    return loc?[{...item,...loc}]:[]
  })
})
// GEO moves slowly in the Earth-fixed frame. Recompute the full group once per minute.
const geoTime=computed(()=>Math.floor(now.value/60000)*60000)
const geo=computed(()=> (data.geo?.items||[]).flatMap(item=>{
  const loc=locate(item.sat!,geoTime.value)
  return loc?[{...item,...loc}]:[]
}).sort((a,b)=>a.name.localeCompare(b.name)))
function recorded(source:()=>Target[],maxAge:number){
  const archive=trafficHistory()
  const current=computed(source)
  watch(current,items=>{
    if(items.length)archive.add(items)
    else archive.reset()
  })
  return computed(()=>{
    if(live.value||!current.value.length)return current.value
    return now.value>real.value?[]:archive.at(now.value,maxAge)
  })
}
const localShips=recorded(()=>data.ships?.items||[],60000)
const streamShips=recorded(()=>traffic.value,30000)
const worldAir=recorded(()=>data.worldair?.items||[],135000)
const localAir=recorded(()=>data.air?.items||[],45000)
const combine=(a:Target[],b:Target[])=>[...new Map([...a,...b].map(t=>[t.id,t])).values()]
const ships=computed(()=>combine(localShips.value,streamShips.value))
const flights=computed(()=>combine(worldAir.value,localAir.value))
const quakes=computed(()=>(data.seismic?.items||[]).filter(t=>t.observed!=null&&
  t.observed<=now.value&&t.observed>now.value-86400000))
function count(key:Feed){
  if(key==='seismic')return quakes.value.length
  if(key==='air')return localAir.value.length
  if(key==='ships')return localShips.value.length
  if(key==='worldair')return worldAir.value.length
  return data[key]?.items.length
}
const pad=ref<Target>()
function showPad(target:Target){
  pad.value=target
  focus(target)
}
watch(online,on=>{if(!on)pad.value=undefined})
const observing=ref(false)
const awaitingCity=ref(false)
const choices=ref<Target[]>([])
const observation=shallowRef<Observation>()
import {useStarlink} from './useStarlink'
import {broadcast,normalizeName,familyMatches,familyFilter} from './satelliteFamilies'
const star=useStarlink(now,online)
const {frame:starFrame,enabled:showStar,status:starStatus}=star
const tvOnly=ref(false)
const requestedFamily=ref('')
const starSelection=computed(()=>{
  if(!selected.value.startsWith('l')||observing.value||!showStar.value)return
  return star.target(selected.value)
})
function pickStar(id:string){
  const t=star.target(id)
  if(t)focus(t)
}
watch(now,()=>star.tick(showStar.value||!!observation.value&&(!requestedFamily.value||requestedFamily.value.startsWith('starlink'))))
watch(tvOnly,on=>{if(on)enabled.geo=true})
watch(query,q=>{
  const filter=familyFilter(q)
  if(!online.value||!filter)return
  if(filter.startsWith('starlink'))showStar.value=true
  else if(filter.startsWith('rassvet'))enabled.rassvet=true
  else enabled.geo=true
})
function showGroup(name:string){
  visualOpen.value=false
  cams.reset()
  closeSky()
  selected.value=''
  following.value=false
  collapsed.value=false
  catalog.value=true
  tvOnly.value=name==='tv'
  showStar.value=name.startsWith('starlink')
  query.value=name
  const view=()=>name.startsWith('starlink')||name.startsWith('rassvet')?earth.value?.home():earth.value?.belt()
  if(ready.value)view()
  else if(!fallback.value)pendingView=view
}
async function showLandmark(name:string,signal:AbortSignal){
  visualOpen.value=false
  cams.reset()
  closeSky()
  following.value=false
  catalog.value=true
  collapsed.value=false
  query.value=''
  await nextTick()
  signal.throwIfAborted()
  if(!ready.value&&!fallback.value)await new Promise<void>(resolve=>{
    const stop=watch([ready,fallback],done)
    const timer=setTimeout(done,15000)
    function done(){stop();clearTimeout(timer);signal.removeEventListener('abort',done);resolve()}
    signal.addEventListener('abort',done,{once:true})
  })
  signal.throwIfAborted()
  if(!ready.value||fallback.value||!earth.value)return 'Для подлёта нужна доступная 3D-сцена Орбиты.'
  // АСК-1, ул. Академика Королёва, 12. Distinct from the TV tower and the estate.
  const local=/^(?:в москве |москва )?(?:телецентр[уа]? останкино|останкинск(?:ий|ому) телецентр[уа]?|останкино телецентр)(?: аск[- ]?1)?(?: в москве| москва)?$/.test(name)
  let results:Target[]
  if(local)results=[{id:'poi-ostankino-ask1',name:'Телецентр «Останкино» · АСК-1',layer:'city',
    point:[37.606281,55.822884],elevation:160,description:'Москва · улица Академика Королёва, 12'}]
  else{
    if(!online.value)return 'Включите поиск в интернете для поиска здания по названию или адресу.'
    try{results=await earth.value.googleSearch(name)}
    catch{signal.throwIfAborted();return 'Поиск по адресу недоступен. Проверьте сеть и доступ к геокодеру Cesium ion.'}
    signal.throwIfAborted()
    if(!online.value||query.value)return 'Поиск места прерван.'
  }
  if(!results.length)return 'Место не найдено. Уточните город и адрес.'
  if(online.value&&(local||!ion.value.model&&!googleKey.value)){
    googleKey.value=''
    ion.value={...ion.value,model:local&&ion.value.model===2521176?2521176:96188}
  }
  query.value=name
  await nextTick()
  signal.throwIfAborted()
  setLandmarks(results,local?'Останкино · Москва':'Google Maps · '+results.length)
  if(results.length>1)return 'Нашёл несколько мест. Выберите нужное справа.'
  focus(places.value[0])
  return 'Подлетаю к объекту. '+results[0].name+'.'+(online.value?'':' Сеть выключена, здания не загружены.')
}
async function showCity(name:string,signal:AbortSignal){
  visualOpen.value=false
  cams.reset()
  closeSky()
  following.value=false
  selected.value=''
  collapsed.value=false
  query.value=name
  catalog.value=true
  await nextTick()
  await search(true)
  signal.throwIfAborted()
  if(query.value!==name)return 'Поиск города прерван.'
  if(!places.value.length&&online.value)await search()
  signal.throwIfAborted()
  if(!places.value.length)return 'Город не найден. Уточните название в строке поиска.'
  if(places.value.length>1)return 'Нашёл несколько совпадений. Выберите город в списке.'
  focus(places.value[0])
  return 'Перехожу к городу. '+places.value[0].name.split(' · ')[0]+'.'
}
const familyStars=computed(()=>{
  const filter=requestedFamily.value
  if(!observation.value||(filter&&!filter.startsWith('starlink')))return []
  return star.nearby(observation.value.city).filter(t=>familyMatches(t.name,Number(t.identity?.NORAD),filter))
})
const skyCount=computed(()=>{
  const f=requestedFamily.value
  const total=f&& !f.startsWith('starlink')?0:starFrame.value?.items.filter(t=>!f||familyMatches(t.name,0,f)).length??0
  return total+(observation.value?.items.length??0)
})
let lastCity:Target|undefined
let waitingView:(()=>void)|undefined
function closeSky(){
  if(!observing.value)return
  selected.value=''
  following.value=false
  catalog.value=false
  observing.value=awaitingCity.value=false
  observation.value=undefined
  requestedFamily.value=''
  choices.value=[]
  if(pendingView===waitingView)pendingView=undefined
}
const sky=computed(()=>observation.value?
  aboveHorizon(observation.value.city,[...observation.value.items,...familyStars.value],now.value):[])
function skyView(wide:boolean){
  const city=observation.value?.city
  if(!city)return
  selected.value=''
  following.value=false
  center.value=city.point
  zoom.value=1
  // Place the distant group above the city, clear of the command dock.
  const farthest=wide?[...sky.value].sort((a,b)=>Math.hypot(...b.fixed)-Math.hypot(...a.fixed))[0]:undefined
  const reach=farthest?Math.hypot(...farthest.fixed):0
  const height=Math.min(135000000,Math.max(15000000,reach*2.85))
  const show=()=>earth.value?.fly(city.point,height,farthest?.bearing)
  if(ready.value)show()
  else if(!fallback.value)pendingView=waitingView=show
}
async function observe(input:string,signal:AbortSignal,picked?:Target,filter=awaitingCity.value?requestedFamily.value:''){
  visualOpen.value=false
  cams.reset()
  const selectedCity=current.value?.layer==='city'&&current.value.placeKind!=='country'?current.value:undefined
  closeSky()
  selected.value=''
  following.value=false
  collapsed.value=false
  query.value=''
  catalog.value=true
  observing.value=true
  requestedFamily.value=filter
  pageSize.value=100
  scroll.value?.scrollTo(0,0)
  if(!online.value)return 'Для расчёта нужен каталог CelesTrak. Включите сеть в Орбите и повторите вопрос.'
  const job=AbortSignal.any([signal,AbortSignal.timeout(70000)])
  let city=picked??(input?undefined:selectedCity??lastCity)
  if(!city){
    awaitingCity.value=true
    if(!input)return 'Для какого города рассчитать положение спутников? Назовите город или выберите его в списке.'
    const found=await resolveCity(input,job)
    job.throwIfAborted()
    if(!observing.value||!online.value)return ''
    if(found.length!==1){
      choices.value=found
      return found.length?'Есть несколько совпадений. Выберите город в списке.':'Город не найден. Назовите его в именительном падеже.'
    }
    city=found[0]
  }
  awaitingCity.value=false
  lastCity=city
  const site=city
  goLive()
  const wantStars=!filter||filter.startsWith('starlink')
  const starsReady=wantStars?star.load():Promise.resolve(false)
  const groups:Feed[]=!filter?['space','sat_weather','sat_science','geo','rassvet']:
    wantStars?[]:filter.startsWith('rassvet')?['rassvet']:['geo']
  const results=await Promise.allSettled(groups.map(key=>data[key]??layerRequests.get(key)??fetchLayer(key,site.point,job)))
  const gotStars=await starsReady
  job.throwIfAborted()
  if(!observing.value||!online.value)return ''
  const items=civilCatalogue(results.flatMap(r=>r.status==='fulfilled'?r.value.items:[]))
    .filter(t=>familyMatches(t.name,Number(t.identity?.NORAD),filter))
  if(!items.length&&(!gotStars||!star.frame.value?.items.some(t=>familyMatches(t.name,0,filter))))return 'Нет данных для расчёта. Повторите запрос после обновления каталога.'
  const partial=(wantStars&&!gotStars)||results.some(r=>r.status==='rejected'||!r.value.items.length)
  observation.value={city:site,items,partial,filter}
  skyView(true)
  return describeSky(site,sky.value,partial)
}
watch(online,on=>{if(!on)closeSky()})
// Keep initial globe landmarks only when no nearby GeoNames result represents them.
const cityMarkers=computed(()=>{
  const rows=[...places.value]
  const picked=pickedPlace.value
  if(picked?.id===selected.value&&!rows.some(t=>t.id===picked.id))rows.push(picked)
  return [...rows,...cities.filter(c=>!rows.some(p=>p.id===c.id))]
})
const targets=computed<Target[]>(()=>observing.value?
  (observation.value?[observation.value.city,...sky.value]:[]):[
    ...(pad.value?[pad.value]:[]),...stations.value,...flights.value,...ships.value,...quakes.value,
    ...cityMarkers.value,...(tvOnly.value?geo.value.filter(t=>broadcast(Number(t.identity?.NORAD))):geo.value),
    ...(starSelection.value?[starSelection.value]:[])
  ])
const current=computed(()=>targets.value.find(t=>t.id===selected.value))
const {object,loading:looking,partial,refresh,missingPhoto}=useOrbitRegistry(current,online,now)
function selectedBrief(){return object.value?objectBrief(object.value):undefined}
defineExpose({closeSatelliteView,openLocation,openVisual,setVisual,environmentCommand,frostCommand,airCommand,radioPanel,compareEarth,closeArchive,surfaceCommand,cameraCommand,showLandmark,showCity,showGroup,observe,awaitingCity,closeSky,observation,sceneCommand,go,far,selectedBrief})
const normalized=normalizeName
const starMatches=computed(()=>{
  if(!showStar.value||!starFrame.value||observing.value)return []
  const term=normalized(query.value)
  return term?starFrame.value.items.filter(t=>t.id.slice(1)===term||t.name.toLowerCase().replace('-','').includes(term)):starFrame.value.items
})
const matches=computed(()=>{
  const term=normalized(query.value)
  if(!term)return starMatches.value.length?[...targets.value,...starMatches.value]:targets.value
  const filter=familyFilter(query.value)
  if(places.value.length&&filter)return places.value
  const placeIds=new Set(places.value.map(t=>t.id))
  const exact:Target[]=[],names:Target[]=[],other:Target[]=[]
  for(const t of targets.value){
    if(t.placeKind==='country')continue
    if(t.id.startsWith('l')&&t.layer==='space')continue
    if(filter&&!places.value.length){
      if(t.sat&&familyMatches(t.name,Number(t.identity?.NORAD),filter))exact.push(t)
      continue
    }
    const name=normalized(t.name)
    if(name===term||t.id.slice(1)===term)exact.push(t)
    else if(name.startsWith(term))names.push(t)
    else if(placeIds.has(t.id)||name.includes(term)||normalized(t.family||'').includes(term)||
      t.search?.toLowerCase().includes(query.value.toLowerCase().trim()))other.push(t)
  }
  return [...exact,...starMatches.value,...names,...other]
})
function belt() {
  following.value=false
  selected.value=''
  earth.value?.belt()
}
const worlds=computed(()=>!fallback.value && query.value.trim()
  ? [...bodies,...destinations].filter(b=>b.name.toLowerCase().includes(query.value.trim().toLowerCase())):[])
function chooseFirst() {
  if(countryResults.value.length===1&&normalized(countryResults.value[0].name)===normalized(query.value))focus(countryResults.value[0])
  else if(worlds.value.length) go(worlds.value[0].id)
  else if(matches.value.length) focus(matches.value[0])
  else if(countryResults.value.length)focus(countryResults.value[0])
  else {catalog.value=true;void search()}
}
function focus(t:Target,useLocal=false) {
  visualOpen.value=false
  frost.tv=false
  cams.open([])
  if(!ready.value&&!fallback.value){pendingView=()=>focus(t,useLocal);return}
  if(t.id.startsWith('l')&&!t.sat)return pickStar(t.id)
  cancelLocation()
  if(t.placeKind||t.landmark)pickedPlace.value=t
  if(t.layer==='city'&&t.placeKind!=='country')lastCity=t
  localModel.value=useLocal
  collapsed.value=false
  scroll.value?.scrollTo(0,0)
  selected.value=t.id
  if(t.placeKind==='city'&&fallback.value)zoom.value=40
  if(t.placeKind==='country'){
    const height=Math.max(90000,Math.min(14000000,Math.sqrt(t.area||1)*3300))
    earth.value?.fly(t.point,height)
    if(fallback.value)zoom.value=Math.min(80,15000000/height)
  }else earth.value?.focus(t,false,useLocal)
  center.value=t.point
  following.value=!!t.sat || t.layer==='air'||t.layer==='ships'
  zoom.value=Math.max(zoom.value,t.layer==='air'?24:1.55)
}
watch(current,t=>{
  if(!t) { selected.value=''; following.value=false }
  else if(following.value) {
    center.value=t.point
    if(!t.sat) earth.value?.focus(t,true)
  }
})

onUnmounted(()=>{timers.forEach(id=>clearInterval(id)); pending.forEach(j=>j.abort())})

const topology=atlas as unknown as Topology
const countries=feature(topology,topology.objects.countries)
let borders:Promise<typeof countries>|undefined
function countryBoundaries(){
  return borders??=import('world-atlas/countries-50m.json').then(({default:data})=>{
    const world=data as unknown as Topology
    return feature(world,world.objects.countries)
  })
}
async function pickLocation(point:Point,height:number){
  if(observing.value||cams.projected||archiveCenter.value||far.value||online.value&&usesGoogle(ion.value))return
  cancelLocation()
  const {signal}=locationRequest=new AbortController()
  let target:Target|undefined
  if(height<1800000){
    try{target=await nearestPlace(point,Math.min(30,Math.max(3,height/40000)),signal)}
    catch{if(signal.aborted)return}
  }
  if(signal.aborted)return
  if(!target){
    const shapes=await countryBoundaries().catch(()=>countries)
    if(signal.aborted)return
    if(shapes.type==='FeatureCollection'){
      const shape=shapes.features.find(f=>geoContains(f,point))
      if(shape?.id!=null)target=countryByNumber(String(shape.id))
      else if(shape?.properties?.name==='Kosovo')target=countryTarget('XK')
    }
  }
  if(!target){if(current.value?.placeKind)selected.value='';return}
  frost.tv=false
  following.value=false
  pickedPlace.value=target
  selected.value=target.id
  if(target.placeKind==='city')lastCity=target
}
function pickFallback(e:MouseEvent){
  const svg=e.currentTarget as SVGSVGElement
  const matrix=svg.getScreenCTM()
  if(!matrix||moved)return
  const {x,y}=new DOMPoint(e.clientX,e.clientY).matrixTransform(matrix.inverse())
  if(Math.hypot(x-300,y-300)>264*zoom.value)return
  const point=projection.value.invert?.([x,y])
  if(point)void pickLocation(point,15500000/zoom.value)
}
const grid=geoGraticule10()
const projection=computed(()=>geoOrthographic().translate([300,300]).scale(264*zoom.value)
  .rotate([-center.value[0],-center.value[1]]).clipExtent([[0,0],[600,600]]).precision(.65))
const path=computed(()=>geoPath(projection.value))
const land=computed(()=>path.value(countries)||'')
const gridPath=computed(()=>path.value(grid)||'')
const radioMarker=computed(()=>{
  if(!fallback.value||!props.radio.current||cams.panel||observing.value)return
  const pin=props.radio.pins.find(s=>s.id===props.radio.current?.id)
  if(!pin||geoDistance(pin.point,center.value)>Math.PI/2)return
  const xy=projection.value(pin.point)
  if(xy)return {x:xy[0],y:xy[1],name:(pin.approximate?'≈ ':'')+pin.name}
})
const marks=computed(()=>targets.value.flatMap(t=>{
  if(geoDistance(t.point,center.value)>Math.PI/2) return []
  const p=projection.value(t.point)
  return p && p.every(v=>v>=0 && v<=600)?[{...t,x:p[0],y:p[1]}]:[]
}))
// The moving endpoint is updated by Cesium. Reuse the rest between samples.
const selectedSat=computed(()=>current.value?.sat)
const trailStep=computed(()=>current.value?.layer==='geo'?960000:30000)
const trailEpoch=computed(()=>Math.floor(now.value/15000)*15000)
const trajectory=computed(()=>{
  const sat=selectedSat.value
  if(!sat) return []
  const coordinates:NonNullable<ReturnType<typeof locate>>[]=[]
  for(let i=0;i<=90;i++) {
    const p=locate(sat,trailEpoch.value+i*trailStep.value)
    if(p) coordinates.push(p)
  }
  return coordinates
})
const trail=computed(()=>path.value({type:'LineString',coordinates:trajectory.value.map(p=>p.point)})||'')
const frostPath=computed(()=>frost.enabled?path.value({type:'LineString',coordinates:frost.route.stops.map(s=>s.point)})||'':'')
const frostStops=computed(()=>!frost.enabled?[]:frost.route.stops.flatMap(stop=>{
  if(stop.kind==='arrival'||geoDistance(stop.point,center.value)>Math.PI/2)return []
  const xy=projection.value(stop.point)
  return xy?[{name:stop.name,x:xy[0],y:xy[1],home:stop.kind==='departure'}]:[]
}))
const frostMarker=computed(()=>frost.enabled&&geoDistance(frost.frame.point,center.value)<=Math.PI/2?projection.value(frost.frame.point):null)
function scale(factor:number) {
  frost.tv=false
  if(earth.value) return earth.value.scale(factor)
  zoom.value=Math.min(80,Math.max(1,zoom.value*factor))
}
function pan(dx:number,dy:number) {
  frost.tv=false
  following.value=false
  center.value=[((center.value[0]+dx/zoom.value+540)%360+360)%360-180,
    Math.max(-90,Math.min(90,center.value[1]+dy/zoom.value))]
}
let moved=false
let drag:{x:number,y:number,id:number}|undefined
function start(e:PointerEvent) {
  frost.tv=false
  if(!e.isPrimary || e.button!==0) return
  ;(e.currentTarget as SVGSVGElement).setPointerCapture(e.pointerId)
  moved=false
  drag={x:e.clientX,y:e.clientY,id:e.pointerId}
}
function move(e:PointerEvent) {
  if(!drag||drag.id!==e.pointerId) return
  if(Math.hypot(e.clientX-drag.x,e.clientY-drag.y)>2)moved=true
  const step=145/(e.currentTarget as SVGSVGElement).clientWidth
  pan((drag.x-e.clientX)*step,(e.clientY-drag.y)*step)
  drag.x=e.clientX
  drag.y=e.clientY
}
</script>

<template>
  <div class="orbit" :class="{collapsed,inspecting:!!object&&!onboard}">
    <EarthArchive v-if="archiveCenter" ref="archiveView" :center="archiveCenter" :phase="phase" :speech-error="speechError" @close="closeArchive" @read="emit('archiveRead',$event)"/>
    <OrbitObjectCard v-if="object&&current&&!onboard" :key="object.id" :object="object" :loading="looking" :partial="partial" :phase="phase"
      @close="selected=''" @refresh="refresh" @missing="missingPhoto"
      @speak="emit('present',objectBrief(object),false)" @project="emit('present',objectBrief(object),true)">
        <div v-if="speechError" role="status">{{speechError}}</div>
        <button v-if="object.placeKind==='city'&&object.iso&&!observing" @click="selectCountry(object.iso)">Открыть карточку страны</button>
        <div v-if="current.sat && !fallback" class="viewpoints">
          <button class="view-from-sat" title="Вид на Землю с борта · 3D-симуляция" @click="setSatelliteView(current.layer==='geo'?'down':'forward')">Вид</button>
          <button @click="following=true;earth?.focus(current,true,localModel)">{{current.layer==='geo'?'Дрейф · 24 ч':'Орбита · 45 мин'}}</button>
          <button @click="focus(current)">Крупный план</button>
          <button v-if="current.layer==='geo'" @click="focus(current,!localModel)">{{localModel?'Ракурсы GEV':'3D'}}</button>
        </div>
        <small v-else-if="current.sat">Проекция на поверхность · {{current.layer==='geo'?'24 ч':'45 мин'}}</small>
        <button v-if="current.sat||current.layer==='air'||current.layer==='ships'" @click="following?following=false:focus(current,localModel)">{{following?'Открепить камеру':'Следить'}}</button>
    </OrbitObjectCard>
    <div class="stage" :class="{multiview:cams.opened.length>1}">
    <div class="scene" :class="{crt:visualPreset==='crt',vignette:visualScope}" :style="{'--visual-filter':renderFilter}">
      <svg class="visual-defs" width="0" height="0" aria-hidden="true" focusable="false"><defs>
        <filter id="orbit-ironbow" color-interpolation-filters="sRGB">
          <feComponentTransfer>
            <feFuncR type="table" tableValues="0 .3 .75 1 1"/>
            <feFuncG type="table" tableValues="0 .03 .13 .52 1"/>
            <feFuncB type="table" tableValues=".05 .45 .35 .02 .75"/>
          </feComponentTransfer>
        </filter>
      </defs></svg>
      <div class="stamp">М.А.Р.К &nbsp; / &nbsp; ОРБИТА<br>{{clock(now)}} UTC<br v-if="visualPreset!=='normal'||visualContrast!==100"/><span v-if="visualPreset!=='normal'||visualContrast!==100" class="style-status">{{visualPresets[visualPreset].name}} · цвета условные</span><br v-if="frost.enabled"/><span v-if="frost.enabled" style="color:var(--accent)">НОВОГОДНЯЯ СИМУЛЯЦИЯ</span></div>
      <Earth v-if="!fallback" ref="earth" :ion="ion" @ion-status="ionStatus=$event" :hud-target="onboard&&showHud?current:undefined" :lens-zoom="lensZoom" :constellation="showStar&&!observing?starFrame:undefined" @star="pickStar" :online="online" :clouds="clouds" :targets="targets" :selected="selected"
        :frost="frost.enabled?{route:frost.route,frame:frost.frame,tv:frost.tv}:undefined"
        :surface="surface.count&&!cams.projected&&cams.opened.length<2?surface.frame:undefined" @surface-fly="fly"
        :world="!cams.projected&&cams.opened.length<2&&!observing?world:undefined"
        :net="!cams.projected&&cams.opened.length<2&&!observing?net:undefined"
        :air-quality="!cams.projected&&cams.opened.length<2&&!observing?airQuality:undefined"
        :camera-live="live" :camera-preset="cams.previewPreset" :cameras="cams.enabled?cams.matching:undefined" :open-cameras="cams.opened.map(c=>c.id)"
        :projection="cams.projected&&cams.media&&!cams.expanded?{station:cams.opened[0],media:cams.media,...cams.calibration}:undefined"
        @road="openRoad" @cluster="(c,h)=>fly(c.point,h)"
        :mode="online?mapMode:'satellite'" :language="language" :archive="showArchive" v-model:report="report"
        :radios="!cams.panel&&!observing?radio.pins:[]" :station-id="radio.current?.id" @tune="s=>{radioPanel();radio.play(s)}"
        :radio-labels="radio.labels" :radio-track="radio.track" :radio-playing="radio.playing"
        :google-key="mapMode==='satellite'?googleKey:''" :weather="visibleWeather" :fronts="visibleFronts" :lights="lights" :epoch="now" :rate="rate" @google="googleStatus=$event"
        :frame="weatherFrame" @weather-state="(key,value)=>weatherState[key]=value"
        :paused="paused" @onboard="(mode,factor)=>{onboard=mode;lensZoom=factor??1}" @ready="sceneReady" @far="far=$event" @destination="place=$event;if($event)following=false"
        :trail="trajectory" :following="following" :colors="colors" @select="focus" @location="pickLocation" @manual="following=false;frost.tv=false"
        @view="(point,factor)=>{center=point;zoom=factor}" @fallback="useFallback"/>
      <svg v-else viewBox="0 0 600 600" tabindex="0" aria-label="Глобус. Вращение стрелками, масштаб кнопками плюс и минус"
        @click="pickFallback" @pointerdown="start" @pointermove="move" @lostpointercapture="drag=undefined"
        @wheel.prevent="scale($event.deltaY<0?1.2:1/1.2)"
        @keydown.left.prevent="pan(-12,0)" @keydown.right.prevent="pan(12,0)"
        @keydown.up.prevent="pan(0,12)" @keydown.down.prevent="pan(0,-12)">
        <defs>
          <radialGradient id="ocean" cx=".35" cy=".28" r=".75">
            <stop stop-color="#214354"/><stop offset="1" stop-color="#07111a"/>
          </radialGradient>
          <radialGradient id="limb">
            <stop offset=".78" stop-color="#000" stop-opacity="0"/>
            <stop offset=".98" stop-color="#04101c" stop-opacity=".68"/>
            <stop offset="1" stop-color="#89ddff" stop-opacity=".4"/>
          </radialGradient>
        </defs>
        <circle cx="300" cy="300" :r="264*zoom" fill="url(#ocean)"/>
        <path :d="land" fill="#466573" stroke="#9bbac6" stroke-width=".58"/>
        <path :d="gridPath" stroke="#bce9ff" stroke-opacity=".22" fill="none" stroke-width=".6"/>
        <circle cx="300" cy="300" :r="264*zoom" fill="url(#limb)" stroke="#93d4ec"/>
        <circle v-if="zoom===1" cx="300" cy="300" r="278" fill="none" stroke="#99baca" stroke-dasharray="1 9" stroke-width="5"/>
        <path :d="trail" fill="none" stroke="#fff300" stroke-dasharray="4 4"/>
        <path v-if="frost.enabled" :d="frostPath" stroke="#addfff" fill="none" stroke-width="1.5" stroke-dasharray="5 4"/>
        <image v-for="stop in frostStops" :key="stop.name" :x="stop.x-7" :y="stop.y-7" width="14" height="14"
          :href="symbolUrl(stop.home?'base':'stop',stop.home?'#fff300':'#ffffff')" pointer-events="none"/>
        <g v-if="frostMarker" :transform="'translate('+frostMarker[0]+' '+frostMarker[1]+')'" aria-label="Дед Мороз · симуляция">
          <image :href="symbolUrl('gift','#ffce74')" x="-12" y="-12" width="24" height="24"/>
          <text y="-15" text-anchor="middle" fill="#ffe0a2" stroke="#102436" paint-order="stroke" stroke-width="3" font-size="12">ДЕД МОРОЗ · СИМУЛЯЦИЯ</text>
        </g>
        <g v-for="m in marks" :key="m.id" :transform="'translate('+m.x+' '+m.y+')'" :fill="colors[m.layer]"
           @pointerdown.stop @click.stop="focus(m)" style="cursor:pointer">
          <title>{{m.name}}</title>
          <image :href="symbolUrl(targetSymbol(m),colors[m.layer],selected===m.id)" x="-10" y="-10" width="20" height="20"
            :transform="selected===m.id?'scale(1.4)':m.layer==='air'?'rotate('+(m.heading||0)+')':m.layer==='geo'?'scale(.62)':undefined"/>
          <text v-if="selected===m.id || m.name.startsWith('МКС')" y="-15" text-anchor="middle" stroke="#07111a" stroke-width="3" paint-order="stroke" font-size="12">{{m.name.slice(0,25)}}</text>
        </g>
        <g v-if="radioMarker" :transform="'translate('+radioMarker.x+' '+radioMarker.y+')'" pointer-events="none">
          <image :href="symbolUrl('radio','#71efd4',true)" x="-14" y="-14" width="28" height="28"/>
          <text v-if="radio.labels" y="-17" text-anchor="middle" fill="#71efd4" stroke="#07111a" stroke-width="3" paint-order="stroke" font-size="12">{{radioMarker.name}}</text>
        </g>
      </svg>
      <div v-if="visualPreset==='crt'||visualScope" class="visual-overlay" aria-hidden="true"></div>
      <div v-if="onboard&&current" class="sat-view" role="group" aria-label="Вид со спутника">
        <b>{{current.name}}</b>
        <small>3D-СИМУЛЯЦИЯ · {{current.telemetry?.['Высота']}} · {{lensZoom.toFixed(1)}}×</small>
        <div>
          <button :aria-pressed="onboard==='forward'" @click="setSatelliteView('forward')">По курсу</button>
          <button :aria-pressed="onboard==='down'" @click="setSatelliteView('down')">Вниз</button>
          <button :aria-pressed="showHud" title="Телеметрия и сетка · H" @click="showHud=!showHud">HUD</button>
          <button title="Вернуться к спутнику · Esc" @click="setSatelliteView()">Выйти</button>
        </div>
      </div>
      <details v-if="onboard" class="flight-help">
        <summary>Управление</summary>
        <p>Левая кнопка или стрелки — осмотр</p>
        <p>Правая кнопка — сдвиг</p>
        <p>W / S — вперёд и назад</p>
        <p>A / D — влево и вправо</p>
        <p>R / F — вверх и вниз</p>
        <p>Q / E — крен</p>
        <p>Колесо или щипок — масштаб</p>
        <p>0 или двойной клик — сброс</p>
      </details>
      <div class="controls">
        <button v-if="onboard" title="Сбросить положение, поворот и увеличение · 0" @click="earth?.resetCamera()">Сброс</button>
        <button @click="scale(.67)" aria-label="Отдалить">−</button>
        <button @click="zoom=1; following=false;frost.tv=false;earth?.home()" title="Весь глобус">{{onboard||far?'Земля':zoom.toFixed(1)+'×'}}</button>
        <button @click="scale(1.5)" aria-label="Приблизить">+</button>
      </div>
      <div v-if="!onboard||!showHud" class="position">{{far?(label||'Космос')+' · условный масштаб':coords(center)}} {{live?'':' · '+utc.slice(0,10)+' UTC'}}</div>
    </div>
    <OrbitCameraGrid v-if="cams.opened.length" :cams="cams" :now="now" :live="live"/>
    <div class="voice-dock"><slot :location-label="far?(label||'Космос'):coords(center)" :visual-label="visualPresets[visualPreset].name"/></div>
    </div>
    <button v-if="collapsed" class="restore" aria-label="Открыть панель Орбиты" @click="collapsed=false"><PanelRightOpen/></button>
    <section v-show="!collapsed" class="panel" aria-label="Управление Орбитой">
      <div class="topline">
        <Layers3/><b>ОРБИТА</b>
        <label class="network" :class="{active:online}" title="Поиск в интернете">
          <input type="checkbox" v-model="online" aria-label="Поиск в интернете"/>
          <i/>{{online?'В сети':'Локально'}}
        </label>
        <button aria-label="Свернуть панель" @click="collapsed=true"><PanelRightClose/></button>
      </div>
      <div class="panel-tabs" aria-label="Раздел правой панели">
        <button :aria-pressed="!visualOpen" @click="visualOpen=false">Данные</button>
        <button :aria-pressed="visualOpen" @click="visualOpen=true">Visual</button>
      </div>
      <div v-show="visualOpen" class="scroll">
        <OrbitVisualPanel v-model:preset="visualPreset" :map-mode="mapMode" @update:map-mode="switchMap" :ion-image="ion.image" v-model:language="language"
          v-model:clouds="clouds" v-model:lights="lights" v-model:scope="visualScope" v-model:contrast="visualContrast"
          :online="online" :fallback="fallback" :cloud-disabled="!!weatherFrame.observing">
          <IonControls v-if="online&&!fallback" v-model="ion" :status="ionMessage"/>
        </OrbitVisualPanel>
      </div>
      <div v-show="!visualOpen" class="data-panel">
      <div v-if="observing" class="sky-head">
        <b>{{observation?.city.name||'Гражданские спутники'}}</b>
        <button aria-label="Закрыть наблюдение" @click="closeSky();catalog=false"><X/></button>
      </div>
      <div v-else-if="cams.panel" class="find">
        <Search/><input v-model="cams.filter" type="search" placeholder="Город, станция, ракурс…" aria-label="Найти камеру"
          @keydown.enter="cams.ordered.length&&cams.pick(cams.ordered[0])"/>
        <button @click="cams.reset" aria-label="Выключить камеры"><X/></button>
      </div>
      <div v-else class="find">
        <Search/>
        <input ref="locationInput" v-model="query" type="search" maxlength="100" aria-label="Найти объект" placeholder="Город, страна, спутник, MMSI…" @keydown.enter="chooseFirst"/>
        <button :disabled="query.trim().length<2" @click="catalog=true;search()">Города</button>
      </div>
      <div v-if="!observing" class="switcher">
        <button :aria-pressed="!catalog&&!cams.panel" @click="cams.panel=false;catalog=false">Слои <span>{{online?keys.filter(k=>enabled[k]).length+Number(showStar)+surface.count+Number(airQuality.active)+net.count+world.count:0}}/{{keys.length+20}}</span></button>
        <button :aria-pressed="catalog&&!cams.panel" @click="cams.panel=false;catalog=true">Объекты <span>{{matches.length+worlds.length}}</span></button>
        <button :disabled="!online" :aria-pressed="cams.panel" title="Дорожные камеры · нужна сеть" @click="showCameraLayer">Камеры</button>
      </div>
      <details v-if="!observing" class="virtual">
        <summary>Часы UTC <b>{{utc.replace('T',' ')}}</b><span>{{live?'Сейчас':rate?rate+'×':'Пауза'}}</span></summary>
        <input aria-label="Дата и время UTC" type="datetime-local" step="1" :value="utc" @change="seek(Date.parse(($event.target as HTMLInputElement).value+'Z'))"/>
        <div class="rates">
          <button @click="seek(now-60000)">−1 мин</button>
          <button @click="seek(now-20000)">−20 с</button>
          <button @click="seek(now+20000)">+20 с</button>
          <button @click="seek(now+60000)">+1 мин</button>
        </div>
        <input aria-label="Шкала времени" type="range" min="-86400" max="86400" step="60" :value="(now-real)/1000" @input="seek(real+1000*Number(($event.target as HTMLInputElement).value))"/>
        <div class="rates">
          <button v-for="r in [-60,0,1,60,600]" :key="r" :aria-label="r?r+'×':'Пауза часов'" :aria-pressed="!live&&rate===r" @click="play(r)">{{r?r+'×':'Ⅱ'}}</button>
          <button @click="goLive">Сейчас</button>
        </div>
        <small>±24 ч · орбиты по расчёту. Транспорт — до 30 мин истории вкладки. Погода по доступным кадрам.</small>
      </details>
      <div class="scroll" ref="scroll">
      <FrostJourneyPanel v-if="!catalog&&!cams.panel&&!observing" :journey="frost" :comms="frostComms" @open="frostOpen" @close="frostClose"
        @fly="p=>{frost.tv=false;frostFly(p)}" @read="emit('frostRead',$event)"/>
      <div v-if="current&&!object" class="card">
        <button @click="selected=''" aria-label="Снять выбор"><X/></button>
        <b>{{current.name}}</b>
        <div>{{current.description}}</div>
        <small>{{coords(current.point)}}</small>
      </div>
      <OrbitCameraPanel v-if="cams.panel" :cams="cams" :live="live" :now="now" :fallback="fallback" @seek="seek" @current="goLive"/>
      <div v-else-if="observing" class="results observing">
        <template v-if="awaitingCity">
          <small>Назовите город или выберите из списка</small>
          <button v-for="city in choices.length?choices:cities" :key="city.id" @click="emit('observe',city)">
            <MapPin/>{{city.name}}
          </button>
        </template>
        <template v-else-if="observation">
          <small v-if="observation.filter">{{observation.filter==='tv'?'Спутники ТВ':observation.filter==='rassvet'?'Рассвет':observation.filter.toUpperCase()}}</small>
          <small>Над горизонтом · {{sky.length}} из {{skyCount}} · {{clock(now)}} UTC</small>
          <small v-if="!sky.length">Сейчас над горизонтом нет объектов из выбранных миссий.</small>
          <small v-if="observation.partial">Доступна часть каталога</small>
          <SkyChart :sky="sky" @select="focus"/>
          <div v-if="!fallback" class="sky-actions">
            <button @click="skyView(true)">Общий план</button>
            <button @click="skyView(false)">К городу</button>
          </div>
          <small>CelesTrak · SGP4 · высота над горизонтом</small>
          <small>Видимость глазом зависит от освещения, яркости и погоды.</small>
          <button v-for="t in sky.slice(0,pageSize)" :key="t.id" :aria-pressed="selected===t.id" @click="focus(t)">
            <Satellite/><span style="flex:1">{{t.name}}</span>{{t.altitude.toFixed(1)}}°
          </button>
          <button v-if="sky.length>pageSize" @click="pageSize+=100">Ещё · {{sky.length-pageSize}}</button>
        </template>
        <small v-else>Для расчёта нужны город и подключение к каталогу CelesTrak.</small>
      </div>
      <div v-else-if="catalog" class="results">
        <small v-if="showStar&&starStatus">{{starStatus}}</small>
        <small v-if="placeStatus">{{placeStatus}}</small>
        <button v-for="country in countryResults" :key="country.id" :aria-pressed="selected===country.id" @click="focus(country)">
          <MapPin/><span>{{country.name}} · страна / территория</span><ChevronRight/>
        </button>
        <button v-for="b in worlds" :key="b.id" @click="go(b.id)"><OrbitIcon/> {{b.name}}</button>
        <button v-for="t in matches.slice(0,pageSize)" :key="t.id" :aria-pressed="selected===t.id" @click="focus(t)">
          <component :is="icons[t.layer]" :style="{color:colors[t.layer]}"/><span>{{t.name}}</span><ChevronRight/>
        </button>
        <button v-if="matches.length>pageSize" @click="pageSize+=100">Показать ещё · {{matches.length-pageSize}}</button>
        <small v-if="!matches.length && !worlds.length && !countryResults.length">Нет совпадений</small>
      </div>

      <div v-show="!catalog&&!cams.panel">
        <OrbitRadioPanel v-if="online" :r="radio" :center="center" @open="radioPanel();radio.show()"/>
        <WorldControls v-if="online&&!fallback" :world="world" :live="live" @fly="fly"/>
        <NetworkControls v-if="online&&!fallback" :net="net" :live="live" @fly="fly"/>
        <AirControls v-if="online&&!fallback" :air="airQuality" :live="live" @fly="fly"/>
        <div v-if="!fallback" class="group cartography">
          <h3><MapPin/>Карта и подписи</h3>
          <template v-if="online">
            <IonControls v-model="ion" :status="ionMessage"/>
            <div class="choices" aria-label="Вид карты">
              <button v-for="(title,key) in modes" :key="key" :aria-pressed="!ion.image&&mapMode===key" @click="switchMap(key)">{{title}}</button>
            </div>
            <template v-if="mapMode!=='satellite'">
              <div class="choices" aria-label="Язык подписей">
                <button v-for="(title,key) in languages" :key="key" :aria-pressed="language===key" @click="language=key">{{title}}</button>
              </div>
              <small><i/> Спорные границы по данным OSM. Улицы и номера домов появляются при приближении.</small>
            </template>
            <small v-else-if="!ion.image">Для подписей поверх снимков выберите «Гибрид».</small>
          </template>
          <small v-else>Для карт OpenStreetMap включите интернет.</small>
          <button v-if="online" class="area" @click="openArchive">Архив снимков · До / После</button>
          <label><input type="checkbox" v-model="showArchive" @change="toggleArchive"/>Архив ударов · Россия и Украина</label>
          <template v-if="showArchive">
            <small>Выборка событий 2022–2023. Метки указывают центры городов. Часы Орбиты на архив не влияют.</small>
            <div v-for="(entry,i) in archive" :key="entry.date">
              <button class="entry" :aria-pressed="report===i" @click="report=i;fly(entry.center,320000)">{{entry.city}} · {{entry.date}}</button>
              <div v-if="report===i" class="info">{{entry.event}} {{entry.equipment}}
                <a :href="entry.link" target="_blank" rel="noopener noreferrer">{{entry.source}} ↗</a>
              </div>
            </div>
          </template>
        </div>
        <div v-if="online&&!fallback" ref="surfacePanel"><SurfaceControls :s="surface" :live="live" @fly="fly"/></div>
        <div v-if="online" class="group">
          <h3>Отслеживание</h3>
          <div class="layer-row" :class="{on:showStar}" style="--signal:#8cc7f9">
            <label><Satellite/><span>Starlink · SpaceX <b v-if="starFrame">{{starFrame.items.length}}</b></span>
              <small>{{starStatus||'CelesTrak · обновление 10 с'}}</small>
              <input type="checkbox" v-model="showStar" aria-label="Starlink · SpaceX"/>
            </label>
            <button class="refresh" @click="showStar=true;star.load()" title="Загрузить Starlink"><RefreshCw/></button>
          </div>
          <label class="cloud"><Satellite/> Только ТВ в GEO<input type="checkbox" v-model="tvOnly"/></label>
          <small v-if="!live">На шкале · {{flights.length}} бортов, {{ships.length}} судов, {{quakes.length}} событий</small>
          <div v-for="key in keys" :key="key" class="layer-row" :class="{on:enabled[key]}" :style="{'--signal':colors[feedIcon(key)]}">
            <label>
              <component :is="icons[feedIcon(key)]"/>
              <span>{{feeds[key].title}} <b v-if="data[key]">{{count(key)}}</b></span>
              <small>{{feeds[key].source}}</small>
              <input type="checkbox" v-model="enabled[key]" :aria-label="feeds[key].title"/>
            </label>
            <button v-if="enabled[key]" class="refresh" :disabled="status[key]==='Приём…'" :aria-label="'Обновить · '+feeds[key].title" :title="status[key] || (data[key]?clock(data[key]!.time)+' UTC':'Обновить')" @click="update(key)">
              <RefreshCw />
            </button>
            <small v-if="status[key]==='Нет связи'" class="failed">Нет связи</small>
          </div>
          <button v-if="geo.length && !fallback" class="area" @click="belt"><OrbitIcon/> Весь пояс GEO <ChevronRight/></button>
          <button v-if="enabled.air" class="area" @click="scan">Искать вокруг центра · {{coords(region)}}</button>
          <small v-else class="notice-air">При включении авиации ADSB.lol получит центр карты.</small>
        </div>
        <small v-else class="notice-air">Локальный поиск GeoNames · 12 стран. Для сетевых слоёв включите поиск в интернете вверху панели.</small>
        <div v-if="!fallback" class="group">
          <h3>Земля</h3>
          <label class="cloud"><Cloud/> Облака <small>{{weatherFrame.observing?'Фон скрыт':'Статичные'}}</small>
            <input type="checkbox" :checked="clouds&&!weatherFrame.observing" :disabled="weatherFrame.observing" @change="clouds=!clouds"/>
          </label>
      <details v-if="!fallback" class="atlas">
        <summary><Sun/>Освещение</summary>
        <label><input type="checkbox" v-model="lights"/> Огни городов</label>
        <small>Освещение следует за часами UTC вверху панели.</small>
      </details>
      <details class="atlas" v-if="online&&!fallback&&!ion.model&&!ion.image">
        <summary><Building2/>Здания Google 3D Tiles</summary>
        <small>Сначала выберите город. Карта Google Maps использует ключ Map Tiles API из этой вкладки. Запросы могут тарифицироваться.</small>
        <input type="password" v-model="keyInput" autocomplete="off" placeholder="Ключ Map Tiles API" aria-label="Ключ Map Tiles API"/>
        <button :disabled="!keyInput.trim()" @click="mapMode='satellite';googleKey=keyInput.trim();keyInput='';fly([...center],4600)">Включить 3D здесь</button>
        <small>{{googleStatus}}</small>
        <button v-if="googleKey" @click="googleKey=''">Отключить и вернуть поиск городов</button>
      </details>
      <details class="atlas" v-if="online&&!fallback" ref="weatherPanel">
        <summary><CloudRain/>Погода и фронты</summary>
        <WeatherControls ref="weatherControls" :epoch="live?undefined:now" :state="weatherState" @frame="weatherFrame=$event" @fly="fly"/>
        <small v-if="!live">Для Open-Meteo и фронтов верните часы в режим «Сейчас».</small>
        <small>Open-Meteo · 25 точек вокруг центра карты. Белый — облачность, синий — осадки, стрелка — направление ветра.</small>
        <button :disabled="!live" @click="weatherHere">Погода в центре карты</button>
        <small>{{meteoStatus}}</small>
        <button v-if="weather.length" @click="clearWeather">Убрать погоду</button>
        <button :disabled="!live" @click="forecast();fly([-99,39],6200000)">Фронты NOAA · Северная Америка</button>
        <small v-if="frontStatus">{{frontStatus}} · холодный — синий, тёплый — красный, окклюзия — фиолетовый, стационарный — жёлтый</small>
        <button v-if="fronts.length" @click="clearFronts">Убрать фронты</button>
      </details>
      <details class="atlas" v-if="online&&!fallback">
        <summary><Ship/>Морской трафик</summary>
        <button @click="enabled.ships=true;fly([24.65,59.86],215000)">Финский залив · Fintraffic</button>
        <button @click="marine">AISStream · район центра карты</button>
        <small>{{seaStatus || 'Поток по выбранному району требует ключ AISStream. Для Финляндии ключ не нужен.'}}</small>
        <button v-if="seaStatus" @click="stopSea">Отключить поток</button>
      </details>

        </div>
        <div v-if="online||!fallback" class="group">
          <h3>Космос</h3>
          <small v-if="online&&!live">Календарь запусков привязан к реальному времени.</small>
          <LaunchCalendar v-if="online" :now="real" @pad="showPad"/>
      <div v-if="!fallback" class="cosmos">
        <button v-for="d in destinations" :key="d.id" :aria-pressed="place===d.id" @click="go(d.id)">{{d.name}}</button>
        <select aria-label="Небесное тело" :value="place||'earth_daymap'" @change="go(($event.target as HTMLSelectElement).value)">
          <option v-if="destinations.some(d=>d.id===place)" :value="place" disabled>Выбрать планету</option>
          <option v-for="b in bodies" :key="b.id" :value="b.id">{{b.name}}</option>
        </select>
        <button :aria-pressed="paused" @click="paused=!paused">{{paused?'Пуск':'Пауза'}}</button>
      </div>

        </div>
      </div>
      </div>
      </div>
      <div class="readout"><Crosshair/>{{coords(center)}}<span>{{fallback?'2D':clock(now)+' UTC'}}</span></div>
    </section>
  </div>
</template>

<style scoped>
.sky-head{display:flex;align-items:center;justify-content:space-between;padding:12px var(--gutter);font-size:14px;color:var(--accent)}

.virtual{padding:10px var(--gutter);border-bottom:1px solid var(--line);font:11px var(--mono);max-height:40%;overflow:auto}
.virtual summary{display:flex;cursor:pointer;align-items:center;justify-content:space-between}
.virtual span{color:var(--accent)}
.virtual input{width:100%;margin:8px 0;accent-color:var(--accent)}
.rates{display:flex;gap:4px;margin-bottom:8px}
.rates button{background:#242424;padding:6px 2px;flex:1}

.orbit{display:grid;grid-template-columns:minmax(0,1fr) clamp(322px,23vw,370px);min-height:0;flex:1;position:relative;background:#080b0f}
.scene{position:relative;display:grid;place-items:center;min-height:0;overflow:hidden;background:radial-gradient(circle,#16303d 0%,transparent 68%),radial-gradient(#9fb9ce44 .65px,transparent 1px) 0 0/37px 37px}
.scene svg{position:absolute;width:min(100%,100cqh);aspect-ratio:1;touch-action:none;cursor:grab}
.multiview .scene{position:absolute;inset:0;visibility:hidden}
.voice-dock{flex:none;padding:4px 12px 10px;display:flex;justify-content:center;background:var(--bg);z-index:3;min-width:0}
.voice-dock :deep(.command){width:min(560px,100%);margin:0 auto;flex:none}
.voice-dock :deep(.console){max-height:min(35cqh,280px);overflow:auto}
.data-panel{display:flex;flex-direction:column;flex:1;min-height:0}
.panel-tabs{display:grid;grid-template-columns:1fr 1fr;gap:4px;padding:0 var(--gutter) 8px;border-bottom:1px solid var(--line)}
.panel-tabs button{font:700 12px var(--body);padding:8px;border:1px solid var(--line);background:#151515;color:#aaa}
.panel-tabs button[aria-pressed=true]{color:var(--accent);border-color:var(--accent)}

.stage{position:relative;container-type:size;display:flex;flex-direction:column;min-height:0}
.scene{container-type:size;flex:1}
.scene svg:active{cursor:grabbing}
.scene>svg:not(.visual-defs),.scene :deep(.earth canvas),.scene :deep(canvas.sky){filter:var(--visual-filter)}
.scene>.visual-defs{position:absolute;width:0;height:0;pointer-events:none}
.visual-overlay{position:absolute;inset:0;pointer-events:none;z-index:0}
.scene.crt .visual-overlay{background:repeating-linear-gradient(transparent 0 3px,#0004 3px 4px)}
.scene.vignette .visual-overlay:before{content:'';position:absolute;inset:0;background:radial-gradient(ellipse at center,transparent 35%,#000a 100%)}

.stamp,.position,.controls{position:absolute;font:12px/1.7 var(--mono);letter-spacing:.08em;z-index:1;text-shadow:0 1px 4px #000}
.stamp,.position{left:18px;pointer-events:none}
.stamp{top:14px;color:var(--accent)}
.style-status{font-size:10px;color:#ddd}
.position,.controls{bottom:14px}
.flight-help{position:absolute;bottom:58px;right:14px;background:#090909eb;border:1px solid #444;border-radius:4px;padding:7px 10px;font:600 11px var(--mono);z-index:3;max-height:70%;overflow:auto}
.flight-help summary{cursor:pointer;color:var(--accent)}
.flight-help p{margin:8px 0 0}
.controls{right:14px;display:flex;gap:4px}
.controls button{background:#101010ed;border:1px solid #444;padding:6px 11px}
button[aria-pressed=true],.card b,.card button{color:var(--accent)}
.orbit.collapsed{grid-template-columns:1fr;grid-template-rows:1fr}
.restore{position:absolute;right:14px;top:50px;z-index:2;background:#101010;border:1px solid #444;padding:10px;color:var(--accent)}
.panel{display:flex;flex-direction:column;min-height:0;min-width:0;background:#0d0d0d;border-left:1px solid var(--line);font-size:13px;--gutter:18px}
.panel :deep(.lucide){width:17px;height:17px}
.topline,.find,.switcher,.readout,.network,.cloud,.area,.results button,.refresh,.atlas summary{display:flex;align-items:center}
.topline{padding:16px var(--gutter);gap:10px}
.topline>svg,.topline b{color:var(--accent)}
.topline b{letter-spacing:.13em;font-weight:800;font-size:15px}
.topline button{padding:5px;color:#bbb}
.network{margin-left:auto;position:relative;cursor:pointer;gap:6px;border:1px solid var(--line);border-radius:3px;padding:4px 8px;color:#bbb;font:11px var(--mono)}
.network input{position:absolute;opacity:0;inset:0;width:100%;height:100%;margin:0;cursor:pointer}
.network:focus-within,.find:focus-within{outline:1px solid var(--accent)}
.network i{width:6px;height:6px;border-radius:50%;background:currentColor}
.network.active i{color:var(--accent);box-shadow:0 0 7px #fff30066}
.find{margin:0 var(--gutter);border:1px solid #333;border-radius:4px;background:#171717;padding:0 10px;gap:9px;color:#aaa}
.find input{flex:1;outline:none;height:39px;color:white}
.find button{font-weight:700;font-size:12px;padding-left:9px;border-left:1px solid #444}
.find button:enabled{color:var(--accent)}
.switcher{padding:6px var(--gutter) 0;border-bottom:1px solid var(--line);gap:8px}
.cartography{display:grid;gap:8px;padding:12px var(--gutter)}
.cartography label,.cartography h3{display:flex;align-items:center;gap:6px}
.cartography small,.info{color:#babfc3;line-height:1.55;font-size:11px}
.cartography i{display:inline-block;width:22px;border-top:2px dashed #ff835f;vertical-align:middle}
.choices{display:flex;gap:3px;background:#090b0c;padding:3px;border-radius:6px}
.choices button{flex:1;padding:7px 0;font-size:12px;border-radius:4px}
.choices button[aria-pressed=true]{color:#111;background:var(--accent);font-weight:800}
.entry[aria-pressed=true],.info a{color:var(--accent)}
.info a{display:block}
.switcher button{white-space:nowrap;font-size:12px}
.switcher button:disabled{opacity:.45}
.switcher button{flex:1;font-weight:800;padding:11px 0;border-bottom:2px solid transparent;border-radius:0;color:#aaa}
.switcher button[aria-pressed=true]{color:var(--accent);border-color:currentColor}
.switcher span{font:11px var(--mono);margin-left:5px}
.scroll{overflow:auto;min-height:0;flex:1;scrollbar-width:thin;scrollbar-color:#454545 transparent;overscroll-behavior:contain}
.group{padding:0 var(--gutter) 10px}
.group+.group{border-top:1px solid var(--line)}
h3{display:flex;align-items:center;gap:8px;font:500 11px var(--mono);text-transform:uppercase;letter-spacing:.14em;color:#aaa;margin:16px 0 6px}
h3:before{content:'';width:12px;height:2px;background:var(--accent)}
.layer-row{position:relative}
.layer-row label{display:grid;grid-template-columns:25px 1fr 36px;grid-template-rows:auto auto;align-items:center;padding:9px 0;cursor:pointer}
.layer-row+.layer-row,.atlas,.panel :deep(.calendar){border-top:1px solid #222}
.layer-row svg,.layer-row input{grid-row:1/3}
.layer-row label>svg{color:#999}
.layer-row.on label>svg,.layer-row b{color:var(--signal)}
.layer-row span,.cloud,.atlas summary{font-weight:700}
.layer-row b{font:500 11px var(--mono);padding-left:4px}
small,.readout{font:11px/1.45 var(--mono);color:var(--muted);letter-spacing:0}
.layer-row small{grid-column:2;padding-right:34px}
.layer-row input,.cloud input{appearance:none;grid-column:3;width:32px;height:18px;border-radius:12px;margin:0 0 0 auto;background:#363636;padding:3px;cursor:pointer}
.layer-row input:before,.cloud input:before{content:'';display:block;width:12px;height:12px;border-radius:50%;background:#aaa;transition:transform .16s}
.layer-row input:checked,.cloud input:checked{background:var(--accent)}
.layer-row input:checked:before,.cloud input:checked:before{background:#111;transform:translateX(14px)}
.refresh{position:absolute;right:39px;top:calc(50% - 15px);padding:8px;color:#999}
.refresh svg.lucide{width:14px;height:14px}
.layer-row .failed{padding:0;position:absolute;right:70px;bottom:9px;color:#ff9579;background:#0d0d0d}
.area,.atlas button,.atlas input:not([type=checkbox],[type=range]),.cosmos>*,.card button:not(:first-child),.viewpoints button{background:#1c1c1c;border:1px solid #333;font:700 12px var(--body);padding:8px;border-radius:4px}
.area{width:100%;gap:8px;margin-top:5px}
.area svg:last-child,.results svg:last-child:not(:first-child){margin-left:auto;color:#888}
.notice-air{display:block;margin:9px 0 3px}
.scroll>.notice-air,.scroll>div>.notice-air{margin:12px var(--gutter)}
.cloud,.atlas summary,.panel :deep(.calendar summary){gap:9px;min-height:40px;cursor:pointer}
.cloud svg,.atlas summary svg{color:#aaa}
.cloud small{margin-left:auto}
.cloud input{margin-left:4px}
.atlas summary{list-style:none}
.atlas summary:after,.panel :deep(.calendar summary:after){content:'';margin-left:auto;width:6px;height:6px;transform:rotate(45deg);border-right:1px solid #aaa;border-bottom:1px solid #aaa;margin-right:5px}
.atlas[open] summary:after,.panel :deep(.calendar[open] summary:after){transform:rotate(225deg)}
.atlas[open]{padding-bottom:10px}
.atlas[open]>*:not(summary){display:block;width:100%;margin:6px 0;accent-color:var(--accent)}
.atlas input{accent-color:var(--accent)}
.atlas input[type=range]{width:100%}
.cosmos{display:grid;grid-template-columns:repeat(3,1fr);gap:5px;margin:6px 0}
.cosmos select{grid-column:span 2;color:var(--accent)}
.card{background:#191919;border-left:2px solid var(--accent);padding:12px;margin:12px var(--gutter);overflow-wrap:anywhere;line-height:1.75}
.card>button:first-child{float:right;padding:3px}
.sat-view{position:absolute;z-index:2;left:50%;top:16px;transform:translateX(-50%);width:min(346px,95%);padding:10px 12px;border:1px solid #fff30080;border-radius:6px;background:#090909eb;text-align:center;font:700 12px var(--mono)}
.sat-view b{display:block;color:var(--accent);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.sat-view small{display:block;margin:6px 0 9px;color:#ddd;letter-spacing:.06em}
.sat-view div{display:flex;gap:5px}
.sat-view button{white-space:nowrap;min-width:0;background:#222;border:1px solid #414141;border-radius:3px;padding:7px;flex:1}
.sat-view button[aria-pressed=true],.viewpoints .view-from-sat{color:#090909;background:var(--accent);font-weight:800}
@container(max-width:680px){.sat-view{top:58px}}
@container(max-height:460px){
  .sat-view{padding:5px 7px;top:52px}
  .sat-view b{font-size:10px}
  .sat-view small{margin:2px 0 4px;font-size:9px}
  .sat-view button{padding:4px 2px;font-size:11px}
}
@container(max-height:335px){.sat-view b{display:none}.sat-view{top:44px}}
.viewpoints{display:flex;gap:5px;flex-wrap:wrap;margin:7px 0}
.card>button:last-child{display:block;margin-top:6px}
.results{padding:8px var(--gutter)}
.results button{width:100%;gap:10px;text-align:left;padding:10px 0;border-bottom:1px solid #222}
.results span{overflow-wrap:anywhere}
.observing small{display:block;line-height:1.55;margin-bottom:6px}
.sky-actions{display:flex;gap:8px;margin:12px 0}
.sky-actions button{border:1px solid var(--line);justify-content:center;padding:6px}
.readout{justify-content:space-between;gap:7px;border-top:1px solid var(--line);padding:11px var(--gutter);background:#121212}
.readout span{margin-left:auto}
.readout svg{color:var(--accent)}
.panel :is(button:enabled,summary,.layer-row label,.cloud):hover{color:var(--accent)}
@media(max-width:800px){
.orbit{grid-template-columns:1fr;grid-template-rows:46% 54%}
.panel{--gutter:14px;border:0;border-top:1px solid #333}
.topline{padding:7px var(--gutter)}
.switcher{padding-top:0}
.switcher button{padding:7px 0}
.readout{display:none}
.position{top:14px;right:12px;left:auto;bottom:auto}
.stamp,.position{font-size:10px}
.controls{bottom:10px;right:6px}
.voice-dock{padding:4px 8px}
.voice-dock :deep(.console){max-height:34cqh;padding:6px 8px;gap:5px}
}
@media(max-height:560px) and (max-width:800px){
.orbit:not(.collapsed){grid-template-columns:minmax(0,1fr) min(320px,50%);grid-template-rows:1fr}
}
@media(min-width:1060px){
  .orbit.inspecting{grid-template-columns:clamp(320px,23vw,375px) minmax(0,1fr) clamp(322px,23vw,370px)}
  .orbit.inspecting.collapsed{grid-template-columns:clamp(320px,23vw,375px) minmax(0,1fr)}
}
@media(max-width:1059px){
  .orbit.inspecting .intel{position:absolute;inset:0 auto 0 0;width:min(330px,90%);z-index:4;box-shadow:8px 0 36px #0007}
}
@media(max-width:800px) and (min-height:561px){
  .orbit:not(.collapsed){grid-template-rows:62% 38%}
  .orbit.inspecting .intel{inset:62% 0 0;width:100%;border-top:1px solid var(--line)}
}
@container (min-width:960px) and (min-height:580px){
  .stage:not(.multiview)>.voice-dock{position:absolute;inset:auto 0 0;background:none;pointer-events:none}
}
</style>
