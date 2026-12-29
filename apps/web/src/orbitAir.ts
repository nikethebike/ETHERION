import {computed,onBeforeUnmount,reactive,ref,shallowRef,watch,type Ref} from 'vue'
import type {Point} from './orbit'

export const pollutants={pm25:'PM2.5',pm10:'PM10',no2:'NO₂',o3:'O₃',so2:'SO₂',co:'CO'}
export type Scale='us'|'european'
export type AirPoint={
  id:string,name:string,point:Point,time:number,source:string,
  indices:Partial<Record<Scale,number>>,
  readings:{key:keyof typeof pollutants,value:number,unit:string,time:number}[]
}
const messages={
  missing:'OpenAQ · ключ не настроен. Доступна модель Open-Meteo.',
  ready:'OpenAQ · выберите центр карты для поиска станций.',
  error:'OpenAQ · проверьте доступ, ключ и квоту.',
  partial:'OpenAQ · часть станций недоступна.',
  empty:'OpenAQ · нет доступных замеров за последние сутки в выборке.',
  ok:'OpenAQ · замеры станций в радиусе 25 км.'
}
type Result={rows:AirPoint[],openaq:keyof typeof messages,model:boolean}
const colors=['#67e2a8','#ffe169','#ff9e50','#ff615d','#db91ff','#ef629e']
export function legend(scale:Scale){
  const us=scale==='us'
  const names=us?['Хорошо','Умеренно','Риск для чувствительных групп','Вредно','Очень вредно','Опасно']:
    ['Хорошо','Приемлемо','Умеренно','Плохо','Очень плохо','Крайне плохо']
  return (us?[50,100,150,200,300,Infinity]:[20,40,60,80,100,Infinity]).map((max,i,all)=>({
    color:colors[i],name:names[i],max,range:(i?all[i-1]+1:0)+(isFinite(max)?'–'+max:'+')
  }))
}
export function badge(s:AirPoint,scale:Scale){
  const value=s.indices[scale]
  if(value!==undefined){
    const level=legend(scale).find(l=>value<=l.max)!
    return {text:'AQI '+value,color:level.color,caption:level.name}
  }
  const r=s.readings.find(r=>r.key==='pm25')||s.readings[0]
  return {text:r?pollutants[r.key]+' '+r.value.toLocaleString('ru')+' '+r.unit:'Нет данных',
    color:'#86dfff',caption:s.source.startsWith('OpenAQ')?'Замер OpenAQ':'Нет индекса'}
}
export function airTime(t:number){
  const d=new Date(t*1000)
  return d.toLocaleDateString('ru',{day:'2-digit',month:'2-digit',timeZone:'UTC'})+' · '+d.toISOString().slice(11,16)+' UTC'
}
export function useAirQuality(online:Ref<boolean>,live:Ref<boolean>,center:Ref<Point>){
  const enabled=ref(false),labels=ref(true),scale=ref<Scale>('us'),selected=ref('')
  const frame=shallowRef<Result>()
  const area=shallowRef<Point>()
  const busy=ref(false),error=ref('')
  const active=computed(()=>enabled.value&&online.value&&live.value)
  const rows=computed(()=>active.value?frame.value?.rows||[]:[])
  const chosen=computed(()=>rows.value.find(s=>s.id===selected.value))
  const status=computed(()=>frame.value?messages[frame.value.openaq]:'')
  let pending:AbortController|undefined
  let timer=0
  async function load(refresh=false){
    pending?.abort()
    if(!refresh){
      frame.value=undefined
      selected.value=''
    }
    error.value=''
    busy.value=false
    if(!active.value)return
    const signal=(pending=new AbortController()).signal
    busy.value=true
    const query=area.value?'?lon='+area.value[0].toFixed(4)+'&lat='+area.value[1].toFixed(4):''
    try{
      const response=await fetch('/api/orbit/air-quality'+query,{headers:{'X-Etherion':'web'},signal})
      if(!response.ok)throw Error()
      const data:Result=await response.json()
      if(signal.aborted)return
      frame.value=data
      if(!data.model)error.value='Модель Open-Meteo недоступна.'
      if(selected.value&&!chosen.value)selected.value=''
    }catch{
      if(!signal.aborted){
        frame.value=undefined
        error.value='Не удалось обновить качество воздуха.'
      }
    }finally{if(!signal.aborted)busy.value=false}
  }
  function focus(local:boolean){
    area.value=local?[...center.value]:undefined
    if(!enabled.value)enabled.value=true
    else void load()
  }
  watch(active,on=>{
    clearInterval(timer)
    if(!on)area.value=undefined
    void load()
    if(on)timer=window.setInterval(()=>void load(true),15*60*1000)
  })
  onBeforeUnmount(()=>{clearInterval(timer);pending?.abort()})
  return reactive({enabled,active,labels,scale,selected,area,rows,chosen,busy,status,error,focus,load})
}
export type AirQuality=ReturnType<typeof useAirQuality>
