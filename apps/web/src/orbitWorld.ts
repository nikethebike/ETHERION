import {useHydro} from './useHydro'
import {computed,reactive,ref,shallowRef,watch,type Ref} from 'vue'
import type {Point} from './orbit'
import stadiums from './stadiums.json'
import storks from './storks.json'

export const groups={
  nuclear:['Ядерная генерация','#ffe56e'],
  hydro:['Паводки и ледовые заторы','#54baff'],
  masts:['Вышки сотовой связи','#67e3dc'],
  rail:['Железные дороги','#ebebeb'],
  trains:['Пригородные поезда','#80d7ff'],
  birds:['Миграции животных','#8af1bf'],
  venues:['Места массовых событий','#ffab85']
}
export type Layer=keyof typeof groups
export const keys=Object.keys(groups) as Layer[]
export type Place={color?:string,id:string,name:string,point:Point,kind:Layer,label:string,lines:string[],url:string,source:string}
type Site={id:string,name:string,country:string,point:Point,mw:number|null,units:number,annual?:{year:string,gwh:number,share:number}}
type Train={id:string,name:string,route:string,point:Point,stamp:number,speed:number|null}
const names=new Intl.DisplayNames(['ru'],{type:'region'})
const num=(n:number)=>n.toLocaleString('ru-RU')
function plant(s:Site):Place{
  const c=s.country?names.of(s.country):'Страна не определена',a=s.annual
  return {id:s.id,name:s.name,kind:'nuclear',point:s.point,label:s.mw===null?'АЭС':'АЭС · '+num(s.mw)+' МВт',
    lines:[c+' · блоков в эксплуатации по GEM — '+s.units,'Мощность по каталогу GEM · 08.2026',
      ...(a?['IAEA PRIS · вся страна · '+a.year,'Атомная выработка · '+num(a.gwh/1000)+' ТВт·ч','Доля в генерации · '+num(a.share)+' %']:['Нет годовых данных PRIS'])],
    url:'https://globalenergymonitor.org/projects/global-nuclear-power-tracker/',source:'Global Energy Monitor'}
}
function train(t:Train):Place{
  return {id:'mbta-'+t.id,name:'Поезд '+t.name,kind:'trains',point:t.point,label:'MBTA · '+t.route,
    lines:['Пригородная сеть Бостона',new Date(t.stamp*1000).toISOString().slice(0,19).replace('T',' ')+' UTC',
      t.speed==null?'Скорость неизвестна':t.speed+' км/ч'],url:'https://www.mbta.com/schedules/commuter-rail',source:'MassDOT / MBTA · GTFS-RT'}
}
const venues:Place[]=stadiums.map(s=>({id:s.url,name:s.name,kind:'venues',point:s.point as Point,label:'Стадион',
  lines:s.capacity?['Вместимость по OSM · '+num(Number(s.capacity))]:[],url:s.url,source:'OpenStreetMap'}))
function venue(name:string,label:string,point:Point,relation:number){
  const url='https://www.openstreetmap.org/relation/'+relation
  venues.push({id:url,name,label,point,url,kind:'venues',lines:[],source:'OpenStreetMap'})
}
venue('Мекка · Аль-Харам','Паломничество',[39.824,21.4247],1472531)
venue('Сантьяго-де-Компостела','Паломничество',[-8.5446,42.8804],5386197)
venue('Лурд · Святилище','Паломничество',[-.0605,43.0974],14380523)
venue('Октоберфест · Мюнхен','Фестиваль',[11.5523,48.1358],2117137)
venue('Coachella · Индио','Фестиваль',[-116.2378,33.68],13287003)
for(const v of venues)v.lines.push('Площадка · OSM 29.12.2026','Данных о текущей посещаемости нет.')

export const tracks=Object.entries(storks).map(([id,path],i)=>({
  color:i?'#8af1bf':'#ffb25e',
  id,name:'Белый аист · '+id.split('_')[1],samples:path.map(([date,x,y])=>({date:String(date),point:[+x,+y] as Point}))
}))
type Mast={id:string,point:Point,mobile:boolean,name?:string,operator?:string,height?:string,purpose?:string}
function mast(m:Mast):Place{
  const lines=[m.mobile?'Сотовая связь указана в OSM':'Сотовая связь не подтверждена']
  if(m.operator)lines.push('Оператор · '+m.operator)
  if(m.height)lines.push('Высота · '+m.height+(/^\d+(?:\.\d+)?$/.test(m.height)?' м':''))
  if(m.purpose)lines.push('tower:type · '+m.purpose)
  return {id:'osm-'+m.id,point:m.point,kind:'masts',color:m.mobile?groups.masts[1]:'#a8a8a8',name:m.name||m.operator||'Мачта №'+m.id.split('/')[1],
    label:m.mobile?'Сотовая связь':'Мачта · без отметки',lines,url:'https://www.openstreetmap.org/'+m.id,source:'© OpenStreetMap'}
}
export function useWorld(online:Ref<boolean>,live:Ref<boolean>,center:Ref<Point>){
  const enabled=reactive({nuclear:false,hydro:false,masts:false,rail:false,trains:false,birds:false,venues:false})
  const hydro=useHydro(computed(()=>online.value&&enabled.hydro&&live.value))
  const labels=ref(true),selected=ref(''),railError=ref(false)
  const status=reactive({nuclear:'',trains:''})
  const sites=shallowRef<Place[]>([]),vehicles=shallowRef<Place[]>([])
  const mastCenter=shallowRef<Point>(),onlyMobile=ref(false),mastBusy=ref(false),mastStatus=ref('')
  const masts=shallowRef<Mast[]>([])
  const mastRows=computed(()=>masts.value.filter(m=>!onlyMobile.value||m.mobile).map(mast))
  function scanMasts(){mastCenter.value=[...center.value]}
  watch(()=>online.value&&enabled.masts,on=>{if(on)scanMasts();else mastCenter.value=undefined})
  watch(mastCenter,async(point,_,cleanup)=>{
    masts.value=[]
    mastStatus.value=''
    mastBusy.value=!!point
    if(!point)return
    const controller=new AbortController(),signal=controller.signal
    cleanup(()=>controller.abort())
    try{
      const r=await fetch('/api/orbit/surface/masts?lon='+point[0].toFixed(4)+'&lat='+point[1].toFixed(4),{headers:{'X-Etherion':'web'},signal})
      if(!r.ok){
        if(!signal.aborted)mastStatus.value=r.status===429?'Подождите несколько секунд и повторите поиск.':'OSM недоступен. Повторите поиск позже.'
        return
      }
      const data=await r.json()
      if(signal.aborted)return
      masts.value=data.rows
      const n=masts.value.filter(m=>m.mobile).length
      mastStatus.value='Сотовая связь указана у '+n+' из '+masts.value.length+(data.limited?' · выборка ограничена 500 объектами':'')
    }catch{if(!signal.aborted)mastStatus.value='Не удалось получить данные OSM.'}
    finally{if(!signal.aborted)mastBusy.value=false}
  })
  const progress=ref(100)
  const birds=computed(()=>enabled.birds?tracks.map<Place>(t=>{
    const i=Math.round((t.samples.length-1)*progress.value/100),sample=t.samples[i]
    return {id:t.id,name:t.name,kind:'birds',point:sample.point,label:sample.date.slice(0,10)+' · архив',
      lines:[t.id,sample.date+' UTC','Замер '+(i+1)+' / '+t.samples.length,'Acácio et al. · юг Португалии — Мали'],
      url:'https://doi.org/10.5441/001/1.137cn005',source:'Movebank · 2020'}
  }):[])
  for(const key of ['nuclear','trains'] as const){
    const target=key==='trains'?vehicles:sites
    watch(()=>online.value&&enabled[key]&&(key!=='trains'||live.value),(active,_,cleanup)=>{
      target.value=[]
      status[key]=''
      if(!active)return
      const controller=new AbortController(),signal=controller.signal
      let timer=0
      async function load(){
        if(!target.value.length)status[key]='Загрузка…'
        try{
          const r=await fetch('/api/orbit/world/'+key,{headers:{'X-Etherion':'web'},signal})
          if(!r.ok)throw Error()
          const data=await r.json()
          if(signal.aborted)return
          target.value=key==='trains'?data.map(train):data.map(plant)
          status[key]=target.value.length?'':key==='trains'?'Нет позиций за последние 3 минуты':'Нет данных'
        }catch{
          if(signal.aborted)return
          target.value=[]
          status[key]='Источник недоступен'
        }
        if(key==='trains')timer=window.setTimeout(load,30000)
      }
      void load()
      cleanup(()=>{controller.abort();clearTimeout(timer)})
    })
  }
  const rows=computed(()=>[...hydro.results.pins,...birds.value,...vehicles.value,...mastRows.value,...(enabled.venues?venues:[]),...sites.value])
  const count=computed(()=>online.value?keys.filter(k=>enabled[k]&&(!['hydro','trains'].includes(k)||live.value)).length:0)
  watch(rows,items=>{if(!items.some(x=>x.id===selected.value))selected.value=''})
  return reactive({hydro,enabled,labels,selected,count,rows,progress,status,railError,mastCenter,mastBusy,mastStatus,onlyMobile,scanMasts})
}
export type World=ReturnType<typeof useWorld>
