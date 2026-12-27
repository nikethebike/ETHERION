<script setup lang="ts">
import {computed, onUnmounted, reactive, ref, shallowReactive, watch} from 'vue'
import {geoDistance, geoGraticule10, geoOrthographic, geoPath} from 'd3-geo'
import {feature} from 'topojson-client'
import type {Topology} from 'topojson-specification'
import atlas from 'world-atlas/countries-110m.json'
import Earth from './Earth.vue'
import LaunchCalendar from './LaunchCalendar.vue'
import {bodies} from './space'
import {useAtlas} from './useAtlas'
import {satelliteClass} from './satelliteArt'
const localModel=ref(false)
const destinations=[{id:'system',name:'Система'},{id:'galaxy',name:'Галактика'},{id:'universe',name:'Вселенная'}]
const far=ref(false)
const paused=ref(matchMedia('(prefers-reduced-motion: reduce)').matches)
const place=ref('')
const label=computed(()=>[...destinations,...bodies].find(b=>b.id===place.value)?.name)
function go(id:string) {
  following.value=false
  selected.value=''
  earth.value?.go(id)
}
defineExpose({go,far})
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
import {cities, fetchLayer, locate, type Point, type Target, type Layer} from './orbit'

const online=defineModel<boolean>('online',{required:true})
const feeds={
  space:{title:'Станции',source:'CelesTrak · SGP4',interval:7200},
  geo:{title:'Спутники GEO',source:'CelesTrak · GEO',interval:7200},
  seismic:{title:'Землетрясения',source:'USGS · M2.5+ / 24 ч',interval:300},
  air:{title:'Авиация',source:'ADSB.lol · 278 км',interval:20},
  ships:{title:'Суда AIS',source:'Fintraffic · Финляндия',interval:30}
}
type Feed=keyof typeof feeds
const keys=Object.keys(feeds) as Feed[]
const colors:Record<Layer,string>={space:'#fff300',geo:'#80efc8',air:'#68eaff',seismic:'#ff8056',city:'#dde7ee',ships:'#53aeff'}
const enabled=reactive({air:false,space:true,geo:true,seismic:true,ships:false})
const data=shallowReactive<Partial<Record<Feed,Awaited<ReturnType<typeof fetchLayer>>>>>({})
const status=reactive<Partial<Record<Feed,string>>>({})
const pending=new Map<Feed,AbortController>()
const now=ref(Date.now())
const center=ref<Point>([29,9])
const zoom=ref(1)
const region=ref<Point>([...center.value])
const selected=ref('')
const query=ref('')
const following=ref(false)
const night=ref(false)
const clouds=ref(true)
const hours=ref(0),lights=ref(true)
const {googleKey,googleStatus,keyInput,weather,fronts,traffic,places,placeStatus,search,
  conditions,meteoStatus,forecast,frontStatus,marine,seaStatus,stopSea,clearWeather,clearFronts}=useAtlas(online,center,query)
function fly(p:Point,h:number){
  if(!ready.value){pendingView=()=>fly(p,h);return}
  selected.value=''
  following.value=false
  earth.value?.fly(p,h)
}
function weatherHere(){
  const point:Point=[...center.value]
  conditions()
  fly(point,1030000)
}
const coords=([lon,lat]:Point)=>lat.toFixed(2)+'° / '+lon.toFixed(2)+'°'
const clock=(time:number)=>new Date(time).toISOString().slice(11,19)
async function update(key:Feed) {
  if(!online.value || !enabled[key] || pending.has(key)) return
  const job=new AbortController()
  pending.set(key,job)
  status[key]='Приём…'
  try {
    const result=await fetchLayer(key,region.value,job.signal)
    if(job.signal.aborted) return
    data[key]=result
    status[key]=''
  } catch {
    if(!job.signal.aborted) status[key]='Нет связи'
  } finally { if(pending.get(key)===job) pending.delete(key) }
}
function reset(key:Feed) {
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
const stations=computed(()=> (data.space?.items||[]).flatMap(item=>{
  const loc=locate(item.sat!,now.value)
  return loc?[{...item,...loc}]:[]
}))
// GEO moves slowly in the Earth-fixed frame. Recompute the full group once per minute.
const geoTime=ref(Date.now())
timers.push(window.setInterval(()=>{if(!document.hidden)geoTime.value=Date.now()},60000))
const geo=computed(()=> (data.geo?.items||[]).flatMap(item=>{
  const loc=locate(item.sat!,geoTime.value)
  return loc?[{...item,...loc}]:[]
}).sort((a,b)=>a.name.localeCompare(b.name)))
const ships=computed(()=>[...new Map([...(data.ships?.items||[]),...traffic.value].map(t=>[t.id,t])).values()])
const pad=ref<Target>()
function showPad(target:Target){
  pad.value=target
  focus(target)
}
watch(online,on=>{if(!on)pad.value=undefined})
const targets=computed(()=>[...(pad.value?[pad.value]:[]),...places.value,...stations.value,...data.air?.items||[],...ships.value,...data.seismic?.items||[],...cities,...geo.value])
const current=computed(()=>targets.value.find(t=>t.id===selected.value))
const normalized=(value:string)=>value.toLowerCase().replace(/[\s-]+/g,'')
const matches=computed(()=>{
  const term=normalized(query.value)
  return targets.value.filter(t=>t.id.startsWith('city-')||normalized(t.name).includes(term)||(t.sat&&t.id.slice(1)===term))
})
function belt() {
  following.value=false
  selected.value=''
  earth.value?.belt()
}
const worlds=computed(()=>!fallback.value && query.value.trim()
  ? [...bodies,...destinations].filter(b=>b.name.toLowerCase().includes(query.value.trim().toLowerCase())):[])
function chooseFirst() {
  if(worlds.value.length) go(worlds.value[0].id)
  else if(matches.value.length) focus(matches.value[0])
  else search()
}
function focus(t:Target,useLocal=false) {
  if(!ready.value&&!fallback.value){pendingView=()=>focus(t,useLocal);return}
  localModel.value=useLocal
  selected.value=t.id
  earth.value?.focus(t,false,useLocal)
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
timers.push(window.setInterval(()=>{if(!document.hidden) now.value=Date.now()},1000))
onUnmounted(()=>{timers.forEach(id=>clearInterval(id)); pending.forEach(j=>j.abort())})

const world=atlas as unknown as Topology
const countries=feature(world,world.objects.countries)
const grid=geoGraticule10()
const projection=computed(()=>geoOrthographic().translate([300,300]).scale(264*zoom.value)
  .rotate([-center.value[0],-center.value[1]]).clipExtent([[0,0],[600,600]]).precision(.65))
const path=computed(()=>geoPath(projection.value))
const land=computed(()=>path.value(countries)||'')
const net=computed(()=>path.value(grid)||'')
const marks=computed(()=>targets.value.flatMap(t=>{
  if(geoDistance(t.point,center.value)>Math.PI/2) return []
  const p=projection.value(t.point)
  return p && p.every(v=>v>=0 && v<=600)?[{...t,x:p[0],y:p[1]}]:[]
}))
const trajectory=computed(()=>{
  const sat=current.value?.sat
  if(!sat) return []
  const coordinates:NonNullable<ReturnType<typeof locate>>[]=[]
  for(let i=0;i<=90;i++) {
    const p=locate(sat,now.value+i*(current.value?.layer==='geo'?960000:30000))
    if(p) coordinates.push(p)
  }
  return coordinates
})
const trail=computed(()=>path.value({type:'LineString',coordinates:trajectory.value.map(p=>p.point)})||'')
function scale(factor:number) {
  if(earth.value) return earth.value.scale(factor)
  zoom.value=Math.min(80,Math.max(1,zoom.value*factor))
}
function pan(dx:number,dy:number) {
  following.value=false
  center.value=[((center.value[0]+dx/zoom.value+540)%360+360)%360-180,
    Math.max(-90,Math.min(90,center.value[1]+dy/zoom.value))]
}
let drag:{x:number,y:number,id:number}|undefined
function start(e:PointerEvent) {
  if(!e.isPrimary || e.button!==0) return
  ;(e.currentTarget as SVGSVGElement).setPointerCapture(e.pointerId)
  drag={x:e.clientX,y:e.clientY,id:e.pointerId}
}
function move(e:PointerEvent) {
  if(!drag||drag.id!==e.pointerId) return
  const step=145/(e.currentTarget as SVGSVGElement).clientWidth
  pan((drag.x-e.clientX)*step,(e.clientY-drag.y)*step)
  drag.x=e.clientX
  drag.y=e.clientY
}
</script>

<template>
  <div class="orbit">
    <div class="scene" :class="{night}">
      <div class="stamp">М.А.Р.К &nbsp; / &nbsp; ОРБИТА<br>{{clock(now)}} UTC</div>
      <Earth v-if="!fallback" ref="earth" :online="online" :clouds="clouds" :targets="targets" :selected="selected"
        :google-key="googleKey" :weather="weather" :fronts="fronts" :lights="lights" :hours="hours" @google="googleStatus=$event"
        :paused="paused" @ready="sceneReady" @far="far=$event" @destination="place=$event;if($event)following=false"
        :trail="trajectory" :following="following" :colors="colors" @select="focus" @manual="following=false"
        @view="(point,factor)=>{center=point;zoom=factor}" @fallback="fallback=true;zoom=1"/>
      <svg v-else viewBox="0 0 600 600" tabindex="0" aria-label="Глобус. Вращение стрелками, масштаб кнопками плюс и минус"
        @pointerdown="start" @pointermove="move" @lostpointercapture="drag=undefined"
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
        <path :d="net" stroke="#bce9ff" stroke-opacity=".22" fill="none" stroke-width=".6"/>
        <circle cx="300" cy="300" :r="264*zoom" fill="url(#limb)" stroke="#93d4ec"/>
        <circle v-if="zoom===1" cx="300" cy="300" r="278" fill="none" stroke="#99baca" stroke-dasharray="1 9" stroke-width="5"/>
        <path :d="trail" fill="none" stroke="#fff300" stroke-dasharray="4 4"/>
        <g v-for="m in marks" :key="m.id" :transform="'translate('+m.x+' '+m.y+')'" :fill="colors[m.layer]"
           @pointerdown.stop @click="focus(m)" style="cursor:pointer">
          <title>{{m.name}}</title>
          <circle r="8" fill="transparent"/>
          <circle v-if="selected===m.id" r="10" stroke="currentColor" fill="none"/>
          <path v-if="m.layer==='air'" d="M0 -7L2 -1L7 3L1 2L0 6L-1 2L-7 3L-2 -1Z" :transform="'rotate('+(m.heading||0)+')'"/>
          <rect v-else-if="m.sat" x="-4" y="-4" width="8" height="8" transform="rotate(45)" stroke="#262000"/>
          <circle v-else :r="m.layer==='city'?2:4" stroke="#15272b"/>
          <text v-if="selected===m.id || m.name.startsWith('МКС')" y="-15" text-anchor="middle" stroke="#07111a" stroke-width="3" paint-order="stroke" font-size="12">{{m.name.slice(0,25)}}</text>
        </g>
      </svg>
      <div class="controls">
        <button @click="scale(.67)" aria-label="Отдалить">−</button>
        <button @click="zoom=1; following=false;earth?.home()" title="Весь глобус">{{far?'Земля':zoom.toFixed(1)+'×'}}</button>
        <button @click="scale(1.5)" aria-label="Приблизить">+</button>
        <button :aria-pressed="night" @click="night=!night">ПНВ</button>
      </div>
      <div class="position">{{far?(label||'Космос')+' · условный масштаб':coords(center)}} {{hours?' · Свет '+(hours>0?'+':'')+hours+' ч':''}}</div>
    </div>
    <div class="panel">
      <div v-if="!fallback" class="cosmos">
        <button v-for="d in destinations" :key="d.id" :aria-pressed="place===d.id" @click="go(d.id)">{{d.name}}</button>
        <select aria-label="Небесное тело" :value="place||'earth_daymap'" @change="go(($event.target as HTMLSelectElement).value)">
          <option v-if="destinations.some(d=>d.id===place)" :value="place" disabled>Выбрать планету</option>
          <option v-for="b in bodies" :key="b.id" :value="b.id">{{b.name}}</option>
        </select>
        <button :aria-pressed="paused" @click="paused=!paused">{{paused?'Пуск':'Пауза'}}</button>
      </div>
      <label class="online"><input type="checkbox" v-model="online"/>Поиск в интернете</label>
      <div class="find">
        <input v-model="query" type="search" maxlength="100" aria-label="Найти объект" placeholder="Город, спутник, MMSI…" @keydown.enter="chooseFirst"/>
        <button v-if="online&&!googleKey" :disabled="query.trim().length<2" @click="search">Города</button>
      </div>
      <small v-if="placeStatus">{{placeStatus}}</small>
      <div v-if="places.length" class="places">
        <button v-for="city in places" :key="city.id" @click="focus(city)">{{city.name}}</button>
      </div>
      <LaunchCalendar v-if="online" :now="now" @pad="showPad"/>
      <details v-if="!fallback" class="atlas">
        <summary>Свет и время</summary>
        <label><input type="checkbox" v-model="lights"/> Огни городов</label>
        <label>Смещение освещения · {{hours}} ч
          <input type="range" min="-12" max="12" v-model.number="hours"/>
        </label>
        <button @click="hours=0">Текущее время</button>
        <small>Позиции объектов и погода остаются текущими.</small>
      </details>
      <details class="atlas" v-if="online&&!fallback">
        <summary>Здания Google 3D Tiles</summary>
        <small>Сначала выберите город. Карта Google Maps использует ключ Map Tiles API из этой вкладки. Запросы могут тарифицироваться.</small>
        <input type="password" v-model="keyInput" autocomplete="off" placeholder="Ключ Map Tiles API" aria-label="Ключ Map Tiles API"/>
        <button :disabled="!keyInput.trim()" @click="googleKey=keyInput.trim();keyInput='';fly([...center],4600)">Включить 3D здесь</button>
        <small>{{googleStatus}}</small>
        <button v-if="googleKey" @click="googleKey=''">Отключить и вернуть поиск городов</button>
      </details>
      <details class="atlas" v-if="online&&!fallback">
        <summary>Погода и фронты</summary>
        <small>Open-Meteo · 25 точек вокруг центра карты. Белый — облачность, синий — осадки, стрелка — направление ветра.</small>
        <button @click="weatherHere">Погода в центре карты</button>
        <small>{{meteoStatus}}</small>
        <button v-if="weather.length" @click="clearWeather">Убрать погоду</button>
        <button @click="forecast();fly([-99,39],6200000)">Фронты NOAA · Северная Америка</button>
        <small v-if="frontStatus">{{frontStatus}} · холодный — синий, тёплый — красный, окклюзия — фиолетовый, стационарный — жёлтый</small>
        <button v-if="fronts.length" @click="clearFronts">Убрать фронты</button>
      </details>
      <details class="atlas" v-if="online&&!fallback">
        <summary>Морской трафик</summary>
        <button @click="enabled.ships=true;fly([24.65,59.86],215000)">Финский залив · Fintraffic</button>
        <button @click="marine">AISStream · район центра карты</button>
        <small>{{seaStatus || 'Поток по выбранному району требует ключ AISStream. Для Финляндии ключ не нужен.'}}</small>
        <button v-if="seaStatus" @click="stopSea">Отключить поток</button>
      </details>
      <label v-if="!fallback" class="online"><input type="checkbox" v-model="clouds"/>Облака · статичный слой</label>
      <div v-if="!online" class="hint">Локальная карта · {{cities.length}} городов</div>
      <template v-else>
        <div v-for="key in keys" :key="key" class="row">
          <label :style="{color:colors[key]}"><input type="checkbox" v-model="enabled[key]"/> {{feeds[key].title}} · {{data[key]?.items.length??'—'}}</label>
          <small>{{feeds[key].source}}</small>
          <button v-if="enabled[key]" :disabled="status[key]==='Приём…'" @click="update(key)">
            {{status[key] || (data[key]?clock(data[key]!.time):'')}} ↻
          </button>
        </div>
        <button v-if="geo.length && !fallback" class="area" @click="belt">Весь пояс GEO · {{geo.length}}</button>
        <button v-if="enabled.air" class="area" @click="scan">Искать вокруг центра · сейчас {{coords(region)}}</button>
        <small v-else>При включении авиации ADSB.lol получит центр карты.</small>
      </template>
      <div v-if="current" class="card">
        <button @click="selected=''" aria-label="Снять выбор">×</button>
        <b>{{current.name}}</b>
        <div v-if="current.sat">NORAD {{current.id.slice(1)}}</div>
        <small v-if="current.layer==='geo' && !fallback">{{localModel?'Условная 3D-модель ETHERION':"God’s Eye View · "+(satelliteClass(current)==='imaging'?'наблюдение':'связь')}}</small>
        <div>{{current.detail}}</div>
        <small>{{coords(current.point)}}</small>
        <div v-if="current.sat && !fallback" class="viewpoints">
          <button @click="following=true;earth?.focus(current,true,localModel)">{{current.layer==='geo'?'Дрейф · 24 ч':'Орбита · 45 мин'}}</button>
          <button @click="focus(current)">Крупный план</button>
          <button v-if="current.layer==='geo'" @click="focus(current,!localModel)">{{localModel?'Ракурсы GEV':'3D'}}</button>
        </div>
        <small v-else-if="current.sat">Проекция на поверхность · {{current.layer==='geo'?'24 ч':'45 мин'}}</small>
        <button v-if="current.sat||current.layer==='air'||current.layer==='ships'" @click="following?following=false:focus(current,localModel)">{{following?'Открепить камеру':'Следить'}}</button>
      </div>
      <div class="results">
        <button v-for="b in worlds" :key="b.id" @click="go(b.id)">✦ {{b.name}}</button>
        <button v-for="t in matches" :key="t.id" :aria-pressed="selected===t.id" @click="focus(t)">
          <span :style="{color:colors[t.layer]}">●</span> {{t.name}}
        </button>
        <small v-if="!matches.length && !worlds.length">Нет совпадений</small>
      </div>
      <small>{{fallback?'Резервная карта · 3D недоступно':'CesiumJS'}} · ПНВ — цветовой фильтр</small>
    </div>
  </div>
</template>

<style scoped>
.find{display:flex;gap:6px}
.find input{flex:1}
.atlas,.places{border:1px solid #333d45;background:#11171c;padding:9px}
.atlas summary{cursor:pointer;font-weight:700}
.atlas[open]>*:not(summary){display:block;width:100%;margin-top:8px}
.places{display:grid;gap:8px}
.atlas :is(button,input),.find button,.places button{background:#202a31;padding:7px;border-radius:4px}
.atlas input:not([type=checkbox]){width:100%}
.atlas input[type=range]{accent-color:var(--accent)}
.places{max-height:160px;overflow:auto;flex-shrink:0}
.places button{text-align:left}
.find button:disabled{opacity:.5}
.cosmos{display:grid;grid-template-columns:repeat(3,1fr);gap:5px}
.cosmos>*{padding:8px 3px;border:1px solid #353d49;background:#161c23;font:600 12px var(--body);border-radius:3px}
.cosmos select{grid-column:span 2;color:var(--accent)}
.cosmos button[aria-pressed=true]{border-color:#968f30}
.orbit{display:grid;grid-template-columns:1fr 320px;min-height:0;flex:1;background:#080b0f}
.scene{position:relative;display:grid;place-items:center;min-height:0;overflow:hidden;background:radial-gradient(circle,#16303d 0%,transparent 68%),radial-gradient(#9fb9ce44 .65px,transparent 1px) 0 0/37px 37px}
.scene svg{position:absolute;width:min(100%,100cqh);aspect-ratio:1;touch-action:none;cursor:grab}
.scene{container-type:size}
.scene svg:active{cursor:grabbing}
.night svg,.night :deep(canvas){filter:grayscale(1) sepia(1) hue-rotate(70deg) saturate(3) brightness(1.35)}
.stamp,.position,.controls{position:absolute;font:12px/1.7 var(--mono);letter-spacing:.08em;z-index:1;text-shadow:0 1px 4px #000}
.stamp,.position{left:18px;pointer-events:none}
.stamp{top:14px;color:var(--accent)}
.position,.controls{bottom:36px}
.controls{right:14px;display:flex;gap:4px}
.controls button,.area{background:#12191fdf;border:1px solid #33434b;padding:6px 11px}
button[aria-pressed=true],.card b,.card button{color:var(--accent)}
.panel{display:flex;flex-direction:column;gap:12px;padding:20px;overflow:auto;background:#101214;border-left:1px solid var(--line);font-size:13px}
.row{display:grid;grid-template-columns:1fr auto;border-top:1px solid var(--line);padding-top:10px}
.row button{grid-column:2;grid-row:1/3;font:11px var(--mono)}
small,.hint{color:#a1b0ba;font:11px/1.45 var(--mono)}
input{accent-color:var(--accent)}
input[type=search],.card{padding:10px;background:#1a2025;border:1px solid #354047}
.card button:first-child{float:right;font-size:18px}
.card .viewpoints{display:flex;gap:6px;flex-wrap:wrap;margin:8px 0}
.card .viewpoints button{font-size:12px;border:1px solid #494935;padding:5px}
.results{overflow:auto;min-height:120px;flex:1}
.results button{display:block;width:100%;text-align:left;padding:7px;border-bottom:1px solid var(--line)}
.results button:hover{background:#1d252b}
@media(max-width:800px){
.orbit{grid-template-columns:1fr;grid-template-rows:48% 52%}
.panel{padding:12px;gap:8px}
.position{top:14px;right:12px;left:auto;bottom:auto}
.stamp,.position{font-size:10px}
.controls{bottom:32px;right:6px}
}
</style>
