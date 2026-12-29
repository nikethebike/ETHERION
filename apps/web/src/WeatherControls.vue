<script setup lang="ts">
import {computed,ref,watch,reactive,onBeforeUnmount} from 'vue'
import {Wind,Cloud,Radar,Tornado,Play,Pause,RefreshCw,Zap} from '@lucide/vue'
import {fields,type Field,type LightningFrame} from './weatherRaster'
import {fetchWeather,type LayerState,type StormPoint,type WeatherFrame} from './weatherFields'
const props=defineProps<{state:LayerState,epoch?:number}>()
const emit=defineEmits<{frame:[value:WeatherFrame],fly:[point:[number,number],height:number]}>()
const field=ref<Field|''>(''),opacity=ref(.62)
const lightning=ref<LightningFrame[]>([])
const options=[
  {id:'wind',title:'Ветер на высоте 10 м',icon:Wind},
  {id:'lightning',title:'Молнии · GOES',icon:Zap},
  {id:'radar',title:'Радар осадков',icon:Radar},
  {id:'clouds',title:'Спутниковые облака',icon:Cloud},
  {id:'storms',title:'Циклоны',icon:Tornado}
] as const
const enabled=reactive({wind:false,radar:false,clouds:false,storms:false,lightning:false})
type Kind=keyof typeof enabled
const status=reactive<Record<Kind,string>>({wind:'',clouds:'',radar:'',storms:'',lightning:''})
const radar=ref<{time:number,path:string}[]>([]),clouds=ref<number[]>([]),tracks=ref<StormPoint[][]>([])
const jobs=new Map<Kind,AbortController>()
const now=ref(Math.floor(Date.now()/1000)),cursor=ref<number>(),play=ref(false)
const step=10800
const retry=ref(0)
const base=computed(()=>Math.floor(now.value/step)*step)
const winds=computed(()=>Array.from({length:7},(_,i)=>base.value+(i-2)*step))
const frames=computed(()=>[...new Set([...(enabled.wind||field.value?winds.value:[]),...clouds.value,
  ...radar.value.map(r=>r.time)])].sort((a,b)=>a-b))
const latest=computed(()=>frames.value.filter(t=>t<=now.value).at(-1))
const index=computed(()=>Math.max(0,frames.value.indexOf(cursor.value??latest.value??0)))
const time=computed(()=>props.epoch==null?frames.value[index.value]:Math.floor(props.epoch/1000))
watch(()=>props.epoch!=null,()=>live())
const stamp=(t:number)=>new Date(t*1000).toLocaleString('ru-RU',{timeZone:'UTC',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'})+' UTC'
const frame=computed<WeatherFrame>(()=>{
  const t=time.value
  const w=winds.value.filter(x=>x<=t).at(-1)
  const c=clouds.value.filter(x=>x<=t).at(-1)
  const r=radar.value.filter(x=>x.time<=t).at(-1)
  return {
    field:field.value||undefined,valid:field.value&&w&&t-w<step?w:undefined,opacity:opacity.value,
    lightning:enabled.lightning&&props.epoch==null&&cursor.value===undefined?lightning.value:undefined,
    wind:enabled.wind&&w&&t-w<step?w:undefined,
    observing:enabled.clouds||enabled.radar||!!field.value,
    retry:retry.value,
    cloud:c&&t<=now.value&&t-c<7200?c:undefined,
    radar:r&&t-r.time<600?r.path:undefined,
    storms:enabled.storms?tracks.value:undefined
  }
})
watch(frame,f=>emit('frame',f),{immediate:true})
function describe(k:Kind){
  if(k==='lightning'&&(props.epoch!=null||cursor.value!==undefined))return 'Только в режиме «Сейчас»'
  if(status[k])return status[k]
  if(k==='lightning')return lightning.value.map(f=>'G'+f.satellite+' · '+f.points.length+' · '+new Date(f.time*1000).toISOString().slice(11,19)+' UTC').join(' / ')+(lightning.value.length===1?' · неполное покрытие':'')
  if(k==='storms')return 'Сводка Esri · '+(tracks.value.length?'систем '+tracks.value.length:'активных систем нет')
  const name=k==='clouds'?'cloud':k
  const date=k==='radar'?radar.value.find(r=>r.path===frame.value.radar)?.time:frame.value[name as 'wind'|'cloud']
  return props.state[name]||(date?stamp(date):'Вне интервала')
}
async function load(k:Kind){
  jobs.get(k)?.abort()
  if(k==='wind')return
  if(!enabled[k]){
    if(k==='lightning')lightning.value=[]
    if(k==='clouds')clouds.value=[]
    if(k==='radar')radar.value=[]
    if(k==='storms')tracks.value=[]
    status[k]=''
    return
  }
  const job=new AbortController()
  jobs.set(k,job)
  status[k]='Загрузка…'
  try{
    const rows=await (await fetchWeather(k,job.signal)).json()
    if(job.signal.aborted)return
    if(k==='radar')radar.value=rows
    if(k==='lightning')lightning.value=rows
    if(k==='clouds')clouds.value=rows
    if(k==='storms'){
      const systems=new Map<string,StormPoint[]>()
      for(const row of rows as StormPoint[]){
        if(!row.geometry?.coordinates)continue
        const id=row.properties.BASIN+'-'+row.properties.STORMNUM
        if(!systems.has(id))systems.set(id,[])
        systems.get(id)!.push(row)
      }
      tracks.value=Array.from(systems.values(),tr=>tr.sort((a,b)=>a.properties.TAU-b.properties.TAU))
    }
    status[k]=''
  }catch{if(!job.signal.aborted){
    if(k==='lightning')lightning.value=[]
    status[k]='Источник недоступен'
  }}
}
function live(){
  cursor.value=undefined
  play.value=false
  now.value=Math.floor(Date.now()/1000)
}
function refresh(){
  live()
  if(Object.values(props.state).some(s=>s&&s!=='Загрузка…'))retry.value++
  for(const {id} of options)if(enabled[id])void load(id)
}
function toggle(k:Kind){
  enabled[k]=!enabled[k]
  live()
  void load(k)
}
function setLayer(layer:Field|'lightning',on:boolean){
  if(layer==='lightning'){
    enabled.lightning=on
    void load('lightning')
  }else field.value=on?layer:''
  live()
}
defineExpose({setLayer})
const controls=ref<HTMLElement>()
const tick=window.setInterval(()=>{
  if(!play.value||document.hidden||Object.values(props.state).includes('Загрузка…'))return
  if(!controls.value?.getClientRects().length){play.value=false;return}
  cursor.value=frames.value[(index.value+1)%frames.value.length]
},1800)
const poll=window.setInterval(()=>{if(!document.hidden&&!play.value&&cursor.value===undefined&&(field.value||Object.values(enabled).some(Boolean)))refresh()},300000)
const flashPoll=window.setInterval(()=>{if(enabled.lightning&&!document.hidden&&props.epoch==null&&cursor.value===undefined)void load('lightning')},60000)
onBeforeUnmount(()=>{
  clearInterval(tick);clearInterval(poll);clearInterval(flashPoll)
  jobs.forEach(j=>j.abort())
  emit('frame',{})
})
</script>
<template>
  <div class="observations" ref="controls">
    <select aria-label="Погодное поле" v-model="field" @change="live">
      <option value="">Погодные поля · выкл.</option>
      <option v-for="(f,id) in fields" :key="id" :value="id">{{f.title}}</option>
    </select>
    <div v-if="field">
      <small>NOAA GFS · 1° · {{state.field||(frame.valid?stamp(frame.valid):'Вне интервала')}}</small>
      <div class="gradient" :style="{background:'linear-gradient(90deg,'+fields[field].colors.join(',')+')'}"/>
      <div class="bar">
        <span>{{fields[field].min}}</span>
        <span>{{(fields[field].min+fields[field].max)/2}} {{fields[field].unit}}</span>
        <span>{{fields[field].max}}{{field==='humidity'?' %':'+'}}</span>
      </div>
      <small>Непрозрачность · {{Math.round(opacity*100)}} %</small>
      <input type="range" min=".15" max=".95" step=".05" v-model.number="opacity" aria-label="Непрозрачность поля"/>
    </div>
    <button v-for="o in options" :key="o.id" class="layer" :aria-pressed="enabled[o.id]" @click="toggle(o.id)">
      <component :is="o.icon"/><span>{{o.title}}<small v-if="enabled[o.id]">{{describe(o.id)}}</small></span><i/>
    </button>
    <small v-if="!enabled.radar">При включении радара RainViewer получит район карты.</small>
    <template v-if="enabled.lightning">
      <small>NOAA GLM · Америка и прилегающие океаны. Последние кадры по 20 с, обновление раз в минуту. Зоны обзора пересекаются.</small>
      <button v-if="frame.lightning?.some(f=>f.points.length)" @click="emit('fly',frame.lightning.find(f=>f.points.length)!.points[0],3200000)">К зарегистрированной вспышке ↗</button>
    </template>
    <div v-if="field||Object.values(enabled).some(Boolean)" class="timeline">
      <div class="bar">
        <button v-if="frames.length>1&&epoch==null" :aria-label="play?'Пауза кадров':'Воспроизвести кадры'" @click="play=!play"><Pause v-if="play"/><Play v-else/></button>
        <b>{{time?stamp(time):'Текущая сводка'}}</b>
        <button aria-label="Обновить погоду" @click="refresh"><RefreshCw/></button>
      </div>
      <template v-if="frames.length>1">
        <input aria-label="Время погодных слоёв" type="range" min="0" :max="frames.length-1" :value="index"
          @input="play=false;cursor=frames[Number(($event.target as HTMLInputElement).value)]"/>
        <div class="bar"><small>{{index+1}} / {{frames.length}}</small><button @click="live">Сейчас</button></div>
      </template>
      <small v-if="epoch!=null">По часам Орбиты</small>
      <small v-if="enabled.wind">NOAA GFS · прогноз, шаг 3 ч<br>
        <span class="scale"/> 0 · 5 · 10 · 20+ м/с</small>
      <small v-if="enabled.radar"><a href="https://www.rainviewer.com/" target="_blank" rel="noopener noreferrer">RainViewer</a> · 2 ч, шаг 10 мин. Только зоны покрытия. Сервис получает район карты.</small>
      <small v-if="enabled.clouds">NOAA nowCOAST · ИК-мозаика, шаг 1 ч. Ярче — холоднее.</small>
      <small v-if="enabled.storms">Циклоны по последней сводке, пунктир — прогноз. Время шкалы на них не влияет.</small>
      <button v-for="track in tracks" :key="track[0].properties.BASIN+track[0].properties.STORMNUM"
        @click="emit('fly',track[0].geometry.coordinates,3200000)">
        {{track[0].properties.STORMNAME}} · {{Math.round(track[0].properties.MAXWIND*.51444)}} м/с ↗
      </button>
    </div>
  </div>
</template>
<style scoped>
select{display:block;width:100%;background:#242729;color:#eee;border:1px solid #444;border-radius:4px;padding:8px;font:12px var(--body)}
.gradient{height:6px;border-radius:2px;margin:9px 0 5px}
button.layer,.bar{display:flex;align-items:center;gap:9px;width:100%;text-align:left}
.layer{padding:8px 0;font-weight:700}
.layer i{margin-left:auto;width:12px;height:12px;border:1px solid #666;border-radius:2px}
.layer[aria-pressed=true] i{background:var(--accent);border-color:var(--accent)}
.layer[aria-pressed=true] svg,a,.bar b{color:var(--accent)}
.timeline{background:#171717;border:1px solid #333;border-radius:4px;padding:9px}
.bar{justify-content:space-between;font:11px var(--mono)}
.bar button{padding:5px}
input{width:100%;accent-color:var(--accent)}
small{display:block;color:#bbb;font:11px/1.45 var(--mono);letter-spacing:0;margin-top:4px}
.scale{display:inline-block;width:90px;height:5px;background:linear-gradient(90deg,#a6d8ff,#56ffe4,#fff275,#ff764e)}
</style>
