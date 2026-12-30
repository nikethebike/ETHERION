import {computed,reactive,ref,shallowRef,watch,type Ref} from 'vue'
import type {Point} from './orbit'

export const layers={
  cables:['Подводные кабели','#4edfe7','TeleGeography · схема'],
  ioda:['Сбои интернета','#ff9559','IODA · 24 ч'],
  radar:['Сбои по странам','#ff657d','Cloudflare Radar · 24 ч'],
  bgp:['Аномалии BGP','#c19bff','IODA / RIPE RIS · час'],
  news:['Новости на карте','#86e6ab','GDELT 2.0 + RSS России и Украины']
}
export type Layer=keyof typeof layers
export const keys=Object.keys(layers) as Layer[]
type Peers={ris_peers_seeing:number,total_ris_peers:number}
type Entry={point:Point,country?:string,name?:string,source:string,url?:string,start?:number,duration?:number,count?:number,
  region?:string,snapshot?:string,visibility?:Record<string,Peers>,links?:{url:string,title:string,publisher:string,published?:number}[],stamp?:string}
type NetworkData={ip:string,prefix:string|null,asns:string[],country:string|null,point:Point|null}
type Trace=NetworkData & {query:string,location:string,summary:string}
type EventRow=Entry & ({layer:Layer}|{layer:'network',trace:Trace})
export type Pin={point:Point,id:string,name:string,events:EventRow[]}
type Feature={geometry:{coordinates:Point},properties:Entry}
export type Cable={properties:{name:string,id:string},geometry:{coordinates:Point[][]}}
export function utc(t:number){return new Date(t*1000).toISOString().slice(5,16).replace('T',' ')+' UTC'}
const names=new Intl.DisplayNames(['ru'],{type:'region'})
const headers={'X-Etherion':'web'}
const api='/api/orbit/connectivity/'
function state(){
  return reactive({enabled:false,busy:false,error:'',fetched:0,rows:shallowRef<Entry[]>([])})
}
export function useConnectivity(online:Ref<boolean>,live:Ref<boolean>){
  const feeds={cables:state(),ioda:state(),radar:state(),bgp:state(),news:state()}
  const regional=state(),coverage=ref(''),region=ref('')
  const newsRows=computed(()=>region.value
    ? regional.rows.filter(r=>r.region===region.value)
    : [...regional.rows,...feeds.news.rows])
  const cables=shallowRef<Cable[]>([]),labels=ref(true),selected=ref('')
  const trace=shallowRef<Trace>()
  watch(online,on=>{if(!on)trace.value=undefined})
  for(const key of [...keys,'regional'] as const){
    const rss=key==='regional'
    const s=rss?regional:feeds[key]
    watch(()=>(rss?feeds.news.enabled:s.enabled)&&online.value&&(key==='cables'||live.value),(active,_,cleanup)=>{
      const controller=new AbortController(),signal=controller.signal
      if(rss)coverage.value=''
      s.rows=[]
      s.error=''
      s.busy=false
      s.fetched=0
      if(key==='cables')cables.value=[]
      if(!active)return
      async function load(){
        if(s.busy||signal.aborted)return
        s.busy=true
        try{
          const r=await fetch(api+key,{headers,signal})
          if(!r.ok)throw Error()
          const {data,fetched}=await r.json()
          if(signal.aborted)return
          if(key==='cables')cables.value=data.features
          else if(rss||key==='news'){
            s.rows=data.features.map((f:Feature)=>({...f.properties,point:f.geometry.coordinates,source:rss?'RSS':'GDELT 2.0'}))
            if(rss)coverage.value=data.feeds+'/'+data.total
          }else s.rows=data
          s.fetched=fetched
          s.error=''
        }catch{
          if(!signal.aborted)s.error=rss?'Региональные ленты недоступны':key==='news'?'GDELT недоступен':key==='radar'?'Radar недоступен. Проверьте серверный токен.':'Нет свежих данных'
        }finally{if(!signal.aborted)s.busy=false}
      }
      void load()
      const timer=setInterval(()=>{if(!document.hidden)void load()},key==='cables'?86400000:rss?910000:310000)
      cleanup(()=>{clearInterval(timer);controller.abort()})
    })
  }
  const pins=computed(()=>{
    const groups=new Map<string,Pin>()
    const result=trace.value
    if(result?.point){
      const point=result.point,id=point.join(',')
      groups.set(id,{point,id,name:result.query,events:[{layer:'network',source:'RIPEstat',point,trace:result}]})
    }
    for(const layer of keys)for(const e of (layer==='news'?newsRows.value:feeds[layer].rows)){
      const id=e.point.join(',')
      if(!groups.has(id))groups.set(id,{point:e.point,id,name:e.country?names.of(e.country)||e.country:e.name||id,events:[]})
      const pin=groups.get(id)!
      if(layer==='news'&&!pin.events.some(item=>item.layer==='network'||item.layer==='news'))pin.events.unshift({...e,layer})
      else pin.events.push({...e,layer})
    }
    return [...groups.values()]
  })
  watch(pins,rows=>{if(!rows.some(p=>p.id===selected.value))selected.value=''})
  const count=computed(()=>keys.filter(k=>feeds[k].enabled&&(live.value||k==='cables')&&online.value).length)
  return reactive({feeds,regional,region,coverage,newsRows,cables,labels,selected,pins,count,trace})
}
export type Connectivity=ReturnType<typeof useConnectivity>
export async function lookup(q:string,signal:AbortSignal){
  const r=await fetch(api+'network?q='+encodeURIComponent(q),{headers,signal})
  if(!r.ok)throw Error()
  const {data}:{data:NetworkData}=await r.json()
  const location=data.country&&data.point?names.of(data.country)||data.country:''
  const summary=[data.ip,data.prefix,...data.asns.map(n=>'AS'+n)].filter(Boolean).join(' · ')
  return {...data,query:q,location,summary}
}
