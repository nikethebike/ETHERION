<script setup lang="ts">
import {computed, onUnmounted, reactive, ref, shallowReactive, watch} from 'vue'
import {geoDistance, geoGraticule10, geoOrthographic, geoPath} from 'd3-geo'
import {feature} from 'topojson-client'
import type {Topology} from 'topojson-specification'
import atlas from 'world-atlas/countries-110m.json'
import Earth from './Earth.vue'
const earth=ref<InstanceType<typeof Earth>>()
const fallback=ref(false)
import {cities, fetchLayer, locate, type Point, type Target, type Layer} from './orbit'

const online=defineModel<boolean>('online',{required:true})
const feeds={
  space:{title:'Станции',source:'CelesTrak · SGP4',interval:7200},
  seismic:{title:'Землетрясения',source:'USGS · M2.5+ / 24 ч',interval:300},
  air:{title:'Авиация',source:'ADSB.lol · 278 км',interval:20}
}
type Feed=keyof typeof feeds
const keys=Object.keys(feeds) as Feed[]
const colors:Record<Layer,string>={space:'#fff300',air:'#68eaff',seismic:'#ff8056',city:'#dde7ee'}
const enabled=reactive({air:false,space:true,seismic:true})
const data=shallowReactive<Partial<Record<Feed,Awaited<ReturnType<typeof fetchLayer>>>>>({})
const status=reactive<Partial<Record<Feed,string>>>({})
const pending=new Map<Feed,AbortController>()
const now=ref(Date.now())
const center=ref<Point>([37.62,48])
const zoom=ref(1)
const region=ref<Point>([...center.value])
const selected=ref('')
const query=ref('')
const following=ref(false)
const night=ref(false)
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
const targets=computed(()=>[...stations.value,...data.air?.items||[],...data.seismic?.items||[],...cities])
const current=computed(()=>targets.value.find(t=>t.id===selected.value))
const matches=computed(()=>targets.value.filter(t=>t.name.toLowerCase().includes(query.value.trim().toLowerCase())))
function focus(t:Target) {
  selected.value=t.id
  earth.value?.focus(t)
  center.value=t.point
  following.value=!!t.sat || t.layer==='air'
  zoom.value=Math.max(zoom.value,t.layer==='air'?24:1.55)
}
watch(current,t=>{
  if(!t) { selected.value=''; following.value=false }
  else if(following.value) {
    center.value=t.point
    earth.value?.focus(t,true)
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
  const coordinates:Point[]=[]
  for(let i=0;i<=90;i++) {
    const p=locate(sat,now.value+i*30000)
    if(p) coordinates.push(p.point)
  }
  return coordinates
})
const trail=computed(()=>path.value({type:'LineString',coordinates:trajectory.value})||'')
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
      <Earth v-if="!fallback" ref="earth" :online="online" :targets="targets" :selected="selected"
        :trail="trajectory" :colors="colors" @select="focus" @manual="following=false"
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
        <button @click="zoom=1; following=false;earth?.home()" title="Весь глобус">{{zoom.toFixed(1)}}×</button>
        <button @click="scale(1.5)" aria-label="Приблизить">+</button>
        <button :aria-pressed="night" @click="night=!night">ПНВ</button>
      </div>
      <div class="position">{{coords(center)}}</div>
    </div>
    <div class="panel">
      <label class="online"><input type="checkbox" v-model="online"/>Поиск в интернете</label>
      <div v-if="!online" class="hint">Локальная карта · {{cities.length}} городов</div>
      <template v-else>
        <div v-for="key in keys" :key="key" class="row">
          <label :style="{color:colors[key]}"><input type="checkbox" v-model="enabled[key]"/> {{feeds[key].title}} · {{data[key]?.items.length??'—'}}</label>
          <small>{{feeds[key].source}}</small>
          <button v-if="enabled[key]" :disabled="status[key]==='Приём…'" @click="update(key)">
            {{status[key] || (data[key]?clock(data[key]!.time):'')}} ↻
          </button>
        </div>
        <button v-if="enabled.air" class="area" @click="scan">Искать вокруг центра · сейчас {{coords(region)}}</button>
        <small v-else>При включении авиации ADSB.lol получит центр карты.</small>
      </template>
      <div v-if="current" class="card">
        <button @click="selected=''" aria-label="Снять выбор">×</button>
        <b>{{current.name}}</b>
        <div>{{current.detail}}</div>
        <small>{{coords(current.point)}}</small>
        <div v-if="current.sat">Пунктир · прогноз на 45 мин</div>
        <button v-if="current.sat||current.layer==='air'" @click="following?following=false:focus(current)">{{following?'Открепить камеру':'Следить'}}</button>
      </div>
      <input v-model="query" type="search" aria-label="Найти объект" placeholder="Город, МКС, рейс…" @keydown.enter="matches.length && focus(matches[0])"/>
      <div class="results">
        <button v-for="t in matches" :key="t.id" :aria-pressed="selected===t.id" @click="focus(t)">
          <span :style="{color:colors[t.layer]}">●</span> {{t.name}}
        </button>
        <small v-if="!matches.length">Нет совпадений</small>
      </div>
      <small>{{fallback?'Резервная карта · 3D недоступно':'CesiumJS'}} · ПНВ — цветовой фильтр</small>
    </div>
  </div>
</template>

<style scoped>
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
