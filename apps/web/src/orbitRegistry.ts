import {computed,ref,watch,type Ref} from 'vue'
import {stationModel} from './station'
import type {Target,Fields,Source,Portrait} from './orbit'
import type {Brief} from './research'

interface Extra {identity?:Fields,metadata?:Fields,sources?:Source[],media?:Portrait}
export interface OrbitObject {
  placeKind?:Target['placeKind'],iso?:string,point?:Target['point'],
  id:string,name:string,kind:string,identity:Fields,metadata:Fields,telemetry:Fields,
  media:{photo?:Portrait,model:string,caption:string},sources:Source[],flag?:string
}

// Selected ITU maritime identification digits. A MID is not proof of registry.
const mids:Record<string,string>={}
for(const row of ['FI 230','SE 265 266','NO 257 258 259','DK 219 220','DE 211 218','NL 244 245 246',
  'GB 232 233 234 235','RU 273','EE 276','LV 275','LT 277','PL 261','UA 272','ES 224 225',
  'FR 226 227 228','IT 247','PT 204 255 263','GR 237 239 240 241','BE 205','IS 251','IE 250',
  'MT 215 229 248 249 256','CY 209 210 212','PA 351 352 353 354 355 356 357 370 371 372 373 374',
  'LR 636 637','MH 538','SG 563 564 565 566','HK 477','BS 308 309 311','AG 304 305',
  'US 303 338 366 367 368 369','CA 316','GI 236','BM 310','KY 319']){
  const [code,...digits]=row.split(' ')
  for(const d of digits)mids[d]=code
}
const region=new Intl.DisplayNames(['ru'],{type:'region'})
const english=new Intl.DisplayNames(['en'],{type:'region'})
const countryCodes:Record<string,string>={USA:'US',Russia:'RU',China:'CN','United States':'US','United Kingdom':'GB',
  France:'FR',Japan:'JP',India:'IN',Germany:'DE',Canada:'CA',Italy:'IT',Spain:'ES',Finland:'FI'}
for(const a of 'ABCDEFGHIJKLMNOPQRSTUVWXYZ')for(const b of 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'){
  const code=a+b
  const name=english.of(code)
  if(name&&name!==code){
    countryCodes[name]=code
    countryCodes[region.of(code)!]=code
  }
}
function clean(fields:Fields){
  return Object.fromEntries(Object.entries(fields).filter(([,v])=>v&&v!=='Unknown'&&v!=='N/A'))
}
function record(t:Target,extra:Extra,epoch:number):OrbitObject{
  const identity=clean({...extra.identity,...clean(t.identity||{})})
  const metadata=clean({...t.metadata,...clean(extra.metadata||{})})
  const sources=[...t.sources||[],...extra.sources||[]]
  const telemetry=clean({...t.telemetry})
  const code=mids[identity.MMSI?.slice(0,3)||'']
  if(code){
    metadata['Страна MMSI']=region.of(code)
    sources.push({name:'ITU · коды MID',url:'https://www.itu.int/gladapp/Allocation/MIDs'})
  }
  for(const key of ['Страна регистрации','Страна · UCS 2023']){
    const name=metadata[key]||''
    if(countryCodes[name])metadata[key]=region.of(countryCodes[name])
    else if(name==='Multinational')metadata[key]='Международная миссия'
  }
  const country=metadata['Флаг']||metadata['Страна регистрации']||metadata['Страна · UCS 2023']||metadata['Страна MMSI']
  const iso=t.iso||countryCodes[identity['Страна']||'']||countryCodes[country||'']
  const flags=import.meta.env.DEV?'/node_modules/flag-icons/flags/4x3/':'/assets/flags/'
  const flag=iso?flags+iso.toLowerCase()+'.svg':undefined
  if(t.observed){
    const age=Math.floor((epoch-t.observed)/1000)
    telemetry[t.layer==='air'?'Наблюдение':'Сообщение AIS']=new Date(t.observed).toISOString().slice(0,19).replace('T',' ')+' UTC'
    telemetry['Давность']=age<0?'После выбранного времени':age<60?age+' с':Math.floor(age/60)+' мин'
  }
  telemetry['Координаты']=t.point[1].toFixed(3)+'° / '+t.point[0].toFixed(3)+'°'
  if(t.placeKind){
    const zone=metadata['Часовой пояс']
    if(zone){
      try{telemetry['Местное время']=new Date(epoch).toLocaleString('ru-RU',{timeZone:zone,dateStyle:'short',timeStyle:'short'})}
      catch{ /* Unknown timezone on older systems. */ }
    }
    const kind=t.placeKind==='country'?'Страна / территория':'Населённый пункт'
    return {id:t.id,name:t.name.split(' · ')[0],kind,placeKind:t.placeKind,iso,point:t.point,
      identity,metadata,telemetry,sources,flag,media:{model:'',caption:t.description||'GeoNames'}}
  }
  const model=t.model||stationModel(t.id)||'geo'
  const caption=model==='iss'?'МКС · 3D-модель NASA':model==='tiangong'?'Тяньгун · схема ETHERION':'Условная 3D-модель · ETHERION'
  const name=t.name.replace(/ · MMSI \d+$/,'')
  return {id:t.id,name,kind:['s25544','s48274'].includes(t.id)?'Станция':t.sat?'Спутник':t.layer==='air'?'Самолёт':'Судно',
    identity,metadata,telemetry,sources,flag,media:{model,caption,photo:extra.media||undefined}}
}
export function useOrbitRegistry(current:Ref<Target|undefined>,online:Ref<boolean>,epoch:Ref<number>){
  const extra=ref<Extra>({}),loading=ref(false),partial=ref(false)
  const target=computed(()=>{
    const t=current.value
    if(t&&(t.placeKind||t.sat||t.layer==='air'||t.layer==='ships'))return t
  })
  const object=computed(()=>target.value?record(target.value,extra.value,epoch.value):undefined)
  const retry=ref(0)
  watch(()=>[target.value?.id,target.value?.flight,target.value?.identity?.IMO,target.value?.identity?.['Регистрация'],online.value,retry.value].join('|'),
    (_,__,cleanup)=>{
      extra.value={}
      partial.value=false
      const t=target.value
      loading.value=false
      if(!t||t.placeKind==='country'||!online.value)return
      const job=new AbortController()
      const signal=job.signal
      const id=t.id.slice(1)
      async function read(path:string){
        const res=await fetch('/api/orbit/'+path,{headers:{'X-Etherion':'web'},signal})
        if(!res.ok)throw Error()
        return res.json()
      }
      function merge(data:Extra){
        if(signal.aborted)return
        const old=extra.value
        extra.value={identity:{...old.identity,...data.identity},metadata:{...old.metadata,...data.metadata},
          sources:[...old.sources||[],...data.sources||[]],media:data.media||old.media}
      }
      async function lookup(provider:string,value=id,reg=''){
        const data=await read('registry/'+provider+'?'+new URLSearchParams({id:value,reg}))
        merge(data)
        return !!(data.sources?.length||data.media)
      }
      async function aircraft(){
        if(!/^[a-f0-9]{6}$/i.test(id))return
        const flight=t?.flight||''
        let reg=t?.identity?.['Регистрация']||''
        try{
          const info=(await read('aircraft?'+new URLSearchParams({hex:id,flight}))).rows[0]
          if(signal.aborted)return
          const a=info?.aircraft,r=info?.flightroute
          if(a?.registration&&reg&&a.registration!==reg)return
          reg=reg||a?.registration||''
          const airport=(p?:{name:string,iata_code?:string,icao_code?:string})=>p?.name?[p.iata_code||p.icao_code,p.name].filter(Boolean).join(' · '):undefined
          const match=r&&flight&&[r.callsign,r.callsign_icao,r.callsign_iata].includes(flight)
          if(a||match)merge({identity:{'Регистрация':reg,'Рейс':match?r.callsign_iata:undefined},
            metadata:{'Авиакомпания':match?r.airline?.name:undefined,'Владелец':a?.registered_owner,
              'Производитель':a?.manufacturer,'Модель':a?.type,'Тип ICAO':a?.icao_type,
              'Страна регистрации':a?.registered_owner_country_name||t?.metadata?.['Страна регистрации'],
              'Вылет · справочно':match?airport(r.origin):undefined,'Прилёт · справочно':match?airport(r.destination):undefined},
            sources:[{name:'adsbdb · борт и маршрут',url:'https://www.adsbdb.com/'}]})
        }catch{if(!signal.aborted)partial.value=true}
        if(signal.aborted)return
        const jobs=[lookup('plane',id,reg)]
        if(reg)jobs.push(lookup('P426',reg))
        const results=await Promise.allSettled(jobs)
        if(!signal.aborted&&results.some(r=>r.status==='rejected'))partial.value=true
      }
      async function ship(){
        const imo=t?.identity?.IMO
        if(imo&&/^\d{7}$/.test(imo)&&await lookup('P458',imo))return
        await lookup('P587')
      }
      async function conditions(city:Target){
        const [lon,lat]=city.point
        const data=await fetch('/api/radio/weather?'+new URLSearchParams({lat:String(lat),lon:String(lon)}),
          {headers:{'X-Etherion':'web'},signal}).then(res=>{if(!res.ok)throw Error();return res.json()})
        merge({metadata:data.fields,sources:[{name:'Open-Meteo · погода сейчас',url:'https://open-meteo.com/en/docs'}]})
      }
      loading.value=true
      const timer=window.setTimeout(async()=>{
        const tasks=t.placeKind?[conditions(t)]:t.sat?[lookup('ucs'),lookup('satcat'),lookup('P377')]:[t.layer==='air'?aircraft():ship()]
        const results=await Promise.allSettled(tasks)
        if(signal.aborted)return
        if(results.some(r=>r.status==='rejected'))partial.value=true
        loading.value=false
      },200)
      cleanup(()=>{clearTimeout(timer);job.abort()})
    },{immediate:true})
  function missingPhoto(){extra.value={...extra.value,media:undefined}}
  return {object,loading,partial,refresh:()=>retry.value++,missingPhoto}
}

export function objectBrief(o:OrbitObject):Brief{
  const m=o.metadata,i=o.identity,t=o.telemetry
  if(o.placeKind){
    const narration=[[o.name,i['Регион']!==o.name?i['Регион']:undefined,i['Страна']].filter(Boolean).join(', ')+'.',
      i['Столица']?'Столица — '+i['Столица']+'.':undefined,
      i['Население']?'По справочнику население — '+i['Население']+' человек.':undefined,
      m['Погода сейчас'],t['Местное время']?'Местное время '+t['Местное время'].split(', ').at(-1)+'.':undefined]
      .filter((line):line is string=>!!line)
    return {subject:o.name,timestamp:new Date().toISOString(),complete:true,failed:[],orbit:o,narration}
  }
  const lines=[
    [o.kind,o.name,i.NORAD?'номер NORAD '+i.NORAD:i['Регистрация']||''].filter(Boolean).join(' ')+'.',
    m['История миссии']||[m['Описание']||m['Тип']||m['Категория'],m['Орбита'],m['Авиакомпания'],m['Производитель'],m['Модель']].filter(Boolean).join('. '),
    [t['Высота']?'Высота '+t['Высота']:'',t['Скорость']?'Скорость '+t['Скорость']:'',t['Курс']?'Курс '+t['Курс']:''].filter(Boolean).join('. '),
    m['Оператор']?'Оператор — '+m['Оператор']:m['Пункт назначения']?'Пункт назначения — '+m['Пункт назначения']:
      m['Вылет · справочно']&&m['Прилёт · справочно']?'По справочнику, маршрут из '+m['Вылет · справочно']+' в '+m['Прилёт · справочно']:''
  ].filter((line):line is string=>!!line).map(s=>s.slice(0,270))
  return {subject:o.name,timestamp:new Date().toISOString(),complete:true,failed:[],orbit:o,
    photo:o.media.photo,narration:lines}
}
