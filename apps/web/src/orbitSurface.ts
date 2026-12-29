import {computed,ref,shallowRef,watch,onUnmounted,type Ref} from 'vue'
import {useRoads,type Sensor,type Port} from './orbitRoads'
import type {Point} from './orbit'
import {geoDistance} from 'd3-geo'
import {fetchWeather} from './weatherFields'

export type Fire=[lon:number,lat:number,mw:number,time:number,confidence:string]
export type Signal=[lon:number,lat:number,id:number,kind:string]
export type Perimeter={name:string,time:number,acres:number|null,out:boolean,rings:Point[][]}
export type SurfaceFrame={sensors:Sensor[],ports:Port[],measured:number,fires:Fire[],signals:Signal[],heat:boolean,points:boolean,labels:boolean,contours:boolean,borders:Perimeter[]}
export function fireView(f:Perimeter):[Point,number]{
  let west=180,east=-180,south=90,north=-90
  for(const ring of f.rings)for(const [x,y] of ring){
    west=Math.min(west,x);east=Math.max(east,x);south=Math.min(south,y);north=Math.max(north,y)
  }
  return [[(west+east)/2,(south+north)/2],Math.max(3000,Math.max(east-west,north-south)*210000)]
}
export function fireArea(fire:Fire,rows:Fire[]){
  const origin:Point=[fire[0],fire[1]]
  let count=0,peak=0,latest=0
  for(const [lon,lat,mw,time] of rows){
    if(Math.abs(lat-fire[1])>.046||geoDistance(origin,[lon,lat])*6371>5)continue
    count++
    peak=Math.max(peak,mw)
    latest=Math.max(latest,time)
  }
  return {count,peak,latest}
}
export const surfaceTime=(t:number)=>new Date(t).toISOString().slice(5,16).replace('T',' ')+' UTC'
export const ramp=['#db3930','#ff6334','#ff9d28','#ffca4b','#fff7ad']
export const fireColor=(mw:number)=>ramp[mw>=200?4:mw>=50?3:mw>=10?2:mw>=3?1:0]

async function request(path:string,signal:AbortSignal){
  const r=await fetch('/api/orbit/surface/'+path,{headers:{'X-Etherion':'web'},signal})
  if(r.status===429)throw Error('Повторите через несколько секунд')
  if(!r.ok)throw Error('Источник временно недоступен')
  return r.json()
}

export function useSurface(online:Ref<boolean>,center:Ref<Point>,now:Ref<number>,live:Ref<boolean>){
  const roads=useRoads(online,live)
  const points=ref(false),heat=ref(false),lights=ref(false),labels=ref(true)
  const contours=ref(true),perimeters=ref(false),perimeterStatus=ref('')
  const borders=shallowRef<Perimeter[]>([])
  let perimeterJob:AbortController|undefined
  async function loadPerimeters(){
    perimeterJob?.abort()
    if(!online.value||!live.value||!perimeters.value){
      borders.value=[]
      perimeterStatus.value=''
      return
    }
    const job=perimeterJob=new AbortController()
    perimeterStatus.value='Загрузка NIFC…'
    try{
      const rows:Perimeter[]=await (await fetchWeather('perimeters',job.signal)).json()
      if(job.signal.aborted)return
      borders.value=rows.sort((a,b)=>(b.acres??0)-(a.acres??0))
      perimeterStatus.value=rows.length?'':'Свежих периметров нет'
    }catch{if(!job.signal.aborted){borders.value=[];perimeterStatus.value='NIFC недоступен'}}
  }
  watch([online,live,perimeters],loadPerimeters)
  const hours=ref(24),minimum=ref(0),reliable=ref(false)
  const records=shallowRef<Fire[]>([]),signals=shallowRef<Signal[]>([])
  const area=ref<Point>(),limited=ref(false),latest=ref(0)
  const fireStatus=ref(''),signalStatus=ref('')
  const active=computed(()=>points.value||heat.value)
  const count=computed(()=>Number(points.value)+Number(heat.value)+Number(perimeters.value&&live.value)+Number(lights.value)+Number(roads.traffic.enabled.value)+Number(roads.borders.enabled.value))
  const minute=computed(()=>Math.floor(now.value/60000)*60000)
  const fires=computed(()=>{
    const end=minute.value,start=end-hours.value*3600000
    return records.value.filter(f=>f[3]<=end&&f[3]>start&&f[2]>=minimum.value&&(!reliable.value||f[4]==='high'))
  })
  const frame=computed<SurfaceFrame>(()=>({sensors:roads.sensors.value,ports:roads.ports.value,measured:roads.traffic.time.value,points:points.value,heat:heat.value,labels:labels.value,fires:active.value?fires.value:[],signals:signals.value,contours:contours.value,borders:borders.value}))
  let fireJob:AbortController|undefined,roadJob:AbortController|undefined
  async function load(){
    if(!online.value||!active.value)return
    fireJob?.abort()
    const job=fireJob=new AbortController()
    fireStatus.value='Загрузка FIRMS…'
    try{
      const data=await request('fires',job.signal)
      if(job.signal.aborted)return
      records.value=data.rows
      latest.value=data.latest
      fireStatus.value=''
    }catch(e){if(!job.signal.aborted)fireStatus.value=(e as Error).message}
  }
  async function scan(){
    if(!online.value||!lights.value)return
    roadJob?.abort()
    const job=roadJob=new AbortController()
    signalStatus.value='Запрос OpenStreetMap…'
    signals.value=[]
    area.value=undefined
    const [lon,lat]=center.value
    try{
      const data=await request('signals?lon='+lon.toFixed(4)+'&lat='+lat.toFixed(4),job.signal)
      if(job.signal.aborted)return
      signals.value=data.rows
      area.value=data.center
      limited.value=data.limited
      signalStatus.value=''
    }catch(e){if(!job.signal.aborted)signalStatus.value=(e as Error).message}
  }
  watch(active,on=>{
    if(on)void load()
    else{fireJob?.abort();records.value=[];latest.value=0}
  })
  watch(lights,on=>{
    if(on)void scan()
    else{roadJob?.abort();signals.value=[];area.value=undefined}
  })
  watch(online,on=>{if(!on)points.value=heat.value=lights.value=perimeters.value=false})
  const timer=window.setInterval(()=>{
    if(document.hidden)return
    if(active.value)void load()
    if(perimeters.value)void loadPerimeters()
  },900000)
  onUnmounted(()=>{clearInterval(timer);fireJob?.abort();roadJob?.abort();perimeterJob?.abort()})
  return {roads,points,heat,lights,labels,hours,minimum,reliable,fires,signals,area,limited,latest,active,count,
    contours,perimeters,perimeterStatus,borders,loadPerimeters,frame,fireStatus,signalStatus,load,scan}
}
