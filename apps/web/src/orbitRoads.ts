import {computed,ref,shallowRef,watch,onUnmounted,type Ref} from 'vue'
import type {Point} from './orbit'

export type Sensor={id:string,point:Point,name:string,level:number,flow:number|null}
type Lane={closed:true}|{minutes:number,time:string}
export type Port={id:string,point:Point|null,name:string,border:string,open:boolean,report:string,
  hours:string,cars:Lane|null,trucks:Lane|null}
export const trafficLevels=['Свободно','Замедление','Затор','Пробка']
export const trafficColors=['#64d698','#ffd04d','#ff8c35','#ff475f']
export const country=(port:Port)=>port.border==='Mexican Border'?'Мексика':'Канада'
export const laneText=(lane:Lane)=>'closed' in lane?'полосы закрыты':lane.minutes+' мин · '+lane.time.replace(/^At /,'')
export const roadTime=(t:number)=>new Date(t).toISOString().slice(11,16)+' UTC'

function feed<T>(name:string,online:Ref<boolean>,live:Ref<boolean>){
  const enabled=ref(false),rows=shallowRef<T[]>([]),time=ref(0),status=ref('')
  let job:AbortController|undefined,expires=0,refreshAt=0
  function clear(){
    job?.abort()
    job=undefined
    rows.value=[]
    status.value=''
    time.value=expires=refreshAt=0
  }
  async function load(){
    if(!enabled.value||!online.value||!live.value||job)return
    const current=job=new AbortController()
    status.value='Загрузка…'
    try{
      const response=await fetch('/api/orbit/roads/'+name,{headers:{'X-Etherion':'web'},signal:current.signal})
      if(!response.ok)throw Error()
      const data=await response.json()
      if(current.signal.aborted)return
      if(!data.rows?.length||!(data.expires>Date.now()))throw Error()
      rows.value=data.rows
      time.value=data.observed??data.fetched
      expires=data.expires
      status.value=''
    }catch{
      if(!current.signal.aborted){
        rows.value=[]
        time.value=0
        status.value='Нет актуальной сводки'
      }
    }finally{
      if(job===current){job=undefined;refreshAt=Date.now()+300000}
    }
  }
  watch([enabled,online,live],([on,connected,current])=>{
    clear()
    if(!connected)enabled.value=false
    if(on&&connected&&current)void load()
  })
  function tick(){
    if(!enabled.value||!live.value||!online.value||document.hidden)return
    if(expires&&Date.now()>=expires){rows.value=[];time.value=expires=0}
    if(Date.now()>=refreshAt)void load()
  }
  const timer=window.setInterval(tick,15000)
  document.addEventListener('visibilitychange',tick)
  onUnmounted(()=>{clear();clearInterval(timer);document.removeEventListener('visibilitychange',tick)})
  return {enabled,rows,time,status,load}
}
export function useRoads(online:Ref<boolean>,live:Ref<boolean>){
  const traffic=feed<Sensor>('traffic',online,live),borders=feed<Port>('borders',online,live)
  const portSearch=ref(''),state=ref('all'),threshold=ref(2)
  const sensors=computed(()=>traffic.rows.value.filter(s=>s.level>=threshold.value))
  const ports=computed(()=>borders.rows.value.filter(p=>
    (state.value==='all'||p.open===(state.value==='open'))&&
    (country(p)+' '+p.name+' '+p.id).toLowerCase().includes(portSearch.value.trim().toLowerCase())))
  return {traffic,borders,portSearch,state,threshold,sensors,ports}
}
