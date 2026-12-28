<script setup lang="ts">
import {computed,onUnmounted,ref,shallowRef} from 'vue'
import {CalendarDays} from '@lucide/vue'
import type {Target} from './orbit'

interface Launch {
  id:string
  name:string
  net:string
  precision:string|null
  status:'Go'|'TBC'|'TBD'|'Hold'
  kind:string
  provider:string|null
  location:string|null
  pad:string|null
  lat:number|null
  lon:number|null
}
const props=defineProps<{now:number}>()
const emit=defineEmits<{pad:[target:Target]}>()
const status={Go:'Готов к старту',TBC:'Ждёт подтверждения',TBD:'Уточняется',Hold:'Приостановлен'}
const types:Record<string,string>={
  Communications:'Связь','Earth Science':'Исследование Земли','Human Exploration':'Пилотируемый полёт',
  'Test Flight':'Испытательный полёт',Technology:'Технологии',Astrophysics:'Астрофизика',
  'Dedicated Rideshare':'Групповой запуск',Navigation:'Навигация','Lunar Exploration':'Исследование Луны',
  'Robotic Exploration':'Автоматическая станция','Planetary Science':'Планетология',
  'Space Situational Awareness':'Мониторинг космоса',Resupply:'Снабжение', 'Solar Science':'Исследование Солнца'
}
const launches=shallowRef<Launch[]>([])
const updated=ref(0),loading=ref(false),error=ref(false)
const month=ref(''),day=ref(''),tentative=ref(false)
let controller:AbortController|undefined
let timer:number|undefined
const monthName=new Intl.DateTimeFormat('ru',{month:'long',year:'numeric',timeZone:'UTC'})
const dateName=new Intl.DateTimeFormat('ru',{day:'numeric',month:'short',timeZone:'UTC'})
const timed=(l:Launch)=>['SEC','MIN','HR'].includes(l.precision||'')
const dated=(l:Launch)=>timed(l)||l.precision==='DAY'
const upcoming=computed(()=>launches.value.filter(l=>{
  const start=Date.parse(l.net)
  if(!Number.isFinite(start))return false
  if(!dated(l))return true
  const span={DAY:86400000,HR:3600000,MIN:60000,SEC:1000}[l.precision as 'DAY'|'HR'|'MIN'|'SEC']
  return (Math.floor(start/span)+1)*span>props.now
}))
const dates=computed(()=>upcoming.value.filter(dated))
const estimates=computed(()=>upcoming.value.filter(l=>!dated(l)))
const months=computed(()=>Array.from(new Set(dates.value.map(l=>l.net.slice(0,7)))))
const active=computed(()=>months.value.includes(month.value)?month.value:months.value[0])
const first=computed(()=>new Date(active.value+'-01T00:00:00Z'))
const days=computed(()=>new Date(Date.UTC(first.value.getUTCFullYear(),first.value.getUTCMonth()+1,0)).getUTCDate())
const key=(n:number)=>active.value+'-'+String(n).padStart(2,'0')
const marked=computed(()=>new Set(dates.value.map(l=>l.net.slice(0,10))))
const showEstimates=computed(()=>tentative.value||!dates.value.length)
const listed=computed(()=>showEstimates.value?estimates.value:dates.value.filter(l=>l.net.startsWith(
  day.value&&marked.value.has(day.value)?day.value:active.value)))
function date(l:Launch){
  const d=new Date(l.net)
  if(!dated(l)){
    if(l.precision==='M')return monthName.format(d)
    if(/^Q[1-4]$/.test(l.precision||''))return l.precision?.slice(1)+' квартал '+d.getUTCFullYear()
    return d.getUTCFullYear()+' · срок уточняется'
  }
  const time=l.precision==='HR'?l.net.slice(11,13)+' ч':l.net.slice(11,l.precision==='SEC'?19:16)
  return dateName.format(d)+(timed(l)?' · '+time+' UTC':' · время уточняется')
}
function countdown(l:Launch){
  const s=Math.floor((Date.parse(l.net)-props.now)/1000)
  if(l.status!=='Go'||!['MIN','SEC'].includes(l.precision||'')||s<0)return ''
  return 'T− '+Math.floor(s/86400)+' д '+[Math.floor(s/3600)%24,Math.floor(s/60)%60,s%60]
    .map(n=>String(n).padStart(2,'0')).join(':')
}
function hasPad(l:Launch){
  return l.lat!=null&&l.lon!=null&&Math.abs(l.lat)<=90&&Math.abs(l.lon)<=180&&(l.lat!==0||l.lon!==0)
}
function locate(l:Launch){
  if(!hasPad(l))return
  emit('pad',{id:'pad-'+l.id,layer:'city',name:l.pad||l.location||l.name,
    point:[l.lon!,l.lat!],description:l.name+' · '+date(l)})
}
async function load(){
  if(loading.value||document.hidden)return
  const job=controller=new AbortController()
  loading.value=true
  error.value=false
  try {
    const r=await fetch('/api/orbit/launches',{headers:{'X-Etherion':'web'},signal:job.signal})
    if(!r.ok)throw Error()
    const data:{rows:Launch[],time:number}=await r.json()
    if(job.signal.aborted)return
    launches.value=data.rows.sort((a,b)=>a.net.localeCompare(b.net))
    updated.value=data.time
    if(!dates.value.length)tentative.value=true
    if(!estimates.value.length)tentative.value=false
  } catch {if(!job.signal.aborted)error.value=true}
  finally {if(controller===job)loading.value=false}
}
function stop(){
  clearInterval(timer)
  controller?.abort()
  loading.value=false
}
function toggle(e:Event){
  stop()
  if(!(e.target as HTMLDetailsElement).open)return
  void load()
  timer=window.setInterval(load,900000)
}
onUnmounted(stop)
</script>

<template>
  <details class="calendar" @toggle="toggle">
    <summary><CalendarDays/>Календарь гражданских запусков</summary>
    <small>Launch Library 2 · The Space Devs
      <template v-if="updated"> · {{new Date(updated).toISOString().slice(11,16)}} UTC</template>
    </small>
    <small v-if="loading" role="status">Загружаю расписание…</small>
    <small v-if="error" role="alert">Не удалось обновить календарь. {{updated?'Показаны сохранённые данные.':''}}
      <button @click="load">Повторить</button>
    </small>
    <small v-if="updated&&!upcoming.length">В ближайшей выборке нет подходящих запусков.</small>
    <template v-if="upcoming.length">
      <div class="tabs">
        <button :disabled="!dates.length" :aria-pressed="!showEstimates" @click="tentative=false">По дням · {{dates.length}}</button>
        <button :disabled="!estimates.length" :aria-pressed="showEstimates" @click="tentative=true">Без даты · {{estimates.length}}</button>
      </div>
      <template v-if="!tentative&&active">
        <select aria-label="Месяц запуска" :value="active" @change="month=($event.target as HTMLSelectElement).value;day=''">
          <option v-for="m in months" :key="m" :value="m">{{monthName.format(new Date(m+'-01T00:00:00Z'))}}</option>
        </select>
        <div class="grid">
          <span v-for="w in ['Пн','Вт','Ср','Чт','Пт','Сб','Вс']" :key="w">{{w}}</span>
          <button v-for="n in days" :key="n" :style="n===1?{gridColumnStart:(first.getUTCDay()+6)%7+1}:{}"
            :disabled="!marked.has(key(n))" :aria-pressed="day===key(n)"
            @click="day=day===key(n)?'':key(n)">{{n}}</button>
        </div>
      </template>
      <div class="agenda">
        <article v-for="l in listed" :key="l.id">
          <strong>{{date(l)}}</strong>
          <b>{{l.name}}</b>
          <small>{{[l.provider,types[l.kind]||l.kind,status[l.status]].filter(Boolean).join(' · ')}}</small>
          <output v-if="countdown(l)">{{countdown(l)}}</output>
          <small>{{[l.location,l.pad].filter(Boolean).join(' · ')}}</small>
          <button v-if="hasPad(l)" @click="locate(l)">Показать площадку ↗</button>
        </article>
      </div>
    </template>
    <small>Автоотбор из 50 ближайших записей по описанию, типу миссии и организациям. Возможны ошибки и переносы. Обновление каждые 15 минут.</small>
  </details>
</template>

<style scoped>
.calendar{min-width:0}
summary{display:flex;align-items:center;cursor:pointer;font-weight:700;list-style:none}
summary svg{color:#aaa}
small{display:block;color:var(--muted);font:11px/1.45 var(--mono);margin-top:5px}
button,select{background:#222;border-radius:4px;padding:6px;color:inherit;font-size:12px}
select{width:100%;margin:7px 0;text-transform:capitalize}
.tabs,.grid{display:grid;grid-template-columns:repeat(2,1fr);gap:3px;margin-top:8px}
.grid{grid-template-columns:repeat(7,1fr);text-align:center;color:#adbeca;font:11px var(--mono)}
.grid button:enabled,strong{color:var(--accent)}
button:disabled{opacity:.45;background:transparent}
.calendar button[aria-pressed=true]:enabled{background:var(--accent);color:#101214}
.agenda{max-height:340px;overflow:auto;overscroll-behavior:contain;margin-top:8px}
article{display:block;padding:9px 3px;border-top:1px solid #333d45;overflow-wrap:anywhere}
article b,output{display:block;margin-top:4px}
output{color:#80efc8;font:12px var(--mono)}
article button{margin-top:6px;width:100%}
button:enabled:hover{box-shadow:inset 0 0 0 1px var(--accent)}
</style>
