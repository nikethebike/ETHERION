import {degreesToRadians,ecfToLookAngles,radiansToDegrees} from 'satellite.js'
import {cities,locate,type Target} from './orbit'
import {broadcast} from './satelliteFamilies'
import {findPlaces} from './atlasLayers'

// Check mission IDs and dedicated civil constellation feeds. Mixed feeds are not trusted as a whole.
const missions=new Set([
  25544,48274, // ISS, Tiangong
  28912,38552,40732,54743,64723,100530,38771,43689,65159, // Meteosat, MTG, Metop
  40267,41836,41866,43226,51850,60133,43013,54234, // Himawari, GOES, NOAA
  41335,43437,41884,41885,41886,41887,41888,41890,41891, // Sentinel-3 and CYGNSS
  20580,25867,25989,26998,27858,29479,33053,36395,36508,38358,39197,
  39451,39452,39453,40059,40482,40483,40484,40485,40930,49954
])
export function civilCatalogue(items:Target[]){
  const allowed=new Map<number,Target>()
  for(const t of items){
    const id=Number(t.identity?.NORAD)
    if(t.sat&&(missions.has(id)||broadcast(id)||(/^b\d+$/.test(t.id)&&/^RASSVET-\d+ \d+$/.test(t.name)))&&!allowed.has(id))allowed.set(id,t)
  }
  return [...allowed.values()]
}
export function aboveHorizon(city:Target,items:Target[],time:number){
  const [lon,lat]=city.point
  const observer={longitude:degreesToRadians(lon),latitude:degreesToRadians(lat),height:(city.elevation??0)/1000}
  return items.flatMap(t=>{
    if(!t.sat)return []
    const position=locate(t.sat,time)
    if(!position)return []
    const [x,y,z]=position.fixed
    const angles=ecfToLookAngles(observer,{x:x/1000,y:y/1000,z:z/1000})
    if(!(angles.elevation>0))return []
    const altitude=radiansToDegrees(angles.elevation)
    const bearing=radiansToDegrees(angles.azimuth)
    return [{...t,...position,altitude,bearing,telemetry:{...position.telemetry,
      'Над горизонтом':altitude.toFixed(1)+'°','Азимут':Math.round(bearing)+'°'}}]
  }).sort((a,b)=>b.altitude-a.altitude)
}

const norm=(s:string)=>s.toLowerCase().replace(/ё/g,'е').replace(/[- ]/g,'')
function cityForms(city:Target){
  const name=norm(city.name.split(' · ')[0])
  return [name,name.replace(/а$/,'ой'),name.replace(/а$/,'е'),name.replace(/ь$/,'ью'),
    name.replace(/ь$/,'и'),name.replace(/й$/,'ем'),name+'ом',name+'е',name+'а']
}
export async function resolveCity(input:string,signal:AbortSignal){
  const local=cities.filter(c=>cityForms(c).includes(norm(input)))
  if(local.length)return local
  const direct=await findPlaces(input,signal,'local')
  const candidates=[...direct]
  for(const [suffix,base] of [['ом',''],['ой','а'],['ью','ь'],['ем','й'],['е',''],['е','а']]){
    if(!input.endsWith(suffix)||input.length<=suffix.length+1)continue
    candidates.push(...await findPlaces(input.slice(0,-suffix.length)+base,signal,'local'))
  }
  const matches=candidates.filter(c=>cityForms(c).includes(norm(input)))
  if(matches.length)return [...new Map(matches.map(c=>[c.id,c])).values()]
  const results=await findPlaces(input,signal)
  return results.filter(c=>c.point.every(Number.isFinite))
}
export type Observation={filter:string,city:Target,items:Target[],partial:boolean}
export function describeSky(city:Target,sky:ReturnType<typeof aboveHorizon>,partial:boolean){
  const best=sky[0]
  const lead='Город '+city.name.split(' · ')[0]+'. '
  const count=best?'Сейчас над горизонтом гражданских объектов: '+sky.length+'. Выше всех — '+
    best.name.split(' (')[0]+', около '+Math.round(best.altitude)+' градусов над горизонтом.':
    'Сейчас в проверенном каталоге нет гражданских объектов выше горизонта.'
  return lead+count+(partial?' Часть каталога недоступна.':'')+
    (best?' Это расчёт положения. Увидеть объект глазами можно не всегда.':'')
}
