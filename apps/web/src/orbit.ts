import { degreesLat, degreesLong, eciToGeodetic, eciToEcf, gstime, json2satrec, propagate, type SatRec } from 'satellite.js'

export type Point = [number, number]
export type Fixed = [number,number,number]
export type Layer = 'space'|'geo'|'air'|'seismic'|'city'|'ships'
export interface Target {
  id:string
  name:string
  layer:Layer
  point:Point
  detail:string
  sat?:SatRec
  fixed?:Fixed
  heading?:number
  elevation?:number
}
export const cities:Target[] = [
  ['Москва',37.62,55.75],['Санкт-Петербург',30.32,59.94],['Казань',49.12,55.79],
  ['Екатеринбург',60.6,56.84],['Новосибирск',82.92,55.03],['Владивосток',131.88,43.12],
  ['Лондон',-.13,51.51],['Париж',2.35,48.86],['Нью-Йорк',-74,40.71],
  ['Лос-Анджелес',-118.24,34.05],['Токио',139.69,35.68],['Пекин',116.4,39.9],
  ['Дубай',55.27,25.2],['Сидней',151.21,-33.87],['Кейптаун',18.42,-33.93],
  ['Рио-де-Жанейро',-43.17,-22.91],['Сингапур',103.82,1.35]
].map(([name,x,y])=>({name:String(name),id:String(name),layer:'city',point:[+x,+y],detail:'Город'}))

export function locate(sat:SatRec, time:number) {
  const date=new Date(time)
  const state=propagate(sat,date)
  if(!state?.position) return
  const sidereal=gstime(date)
  const p=eciToGeodetic(state.position,sidereal)
  if(!Number.isFinite(p.height) || p.height<0) return
  const point:Point=[degreesLong(p.longitude),degreesLat(p.latitude)]
  const {x,y,z}=eciToEcf(state.position,sidereal)
  const fixed:Fixed=[x*1000,y*1000,z*1000]
  return {point,fixed,detail:'Расчётная высота '+Math.round(p.height)+' км'}
}

export interface Vessel {
  mmsi:number, name?:string, lon:number, lat:number, sog:number, cog:number, timestampExternal:number
}
export function vessel(r:Vessel):Target|undefined {
  if(!(Math.abs(r.lat)<=90&&Math.abs(r.lon)<=180&&r.mmsi>0&&r.timestampExternal>Date.now()-3600000)) return
  const speed=r.sog>=0&&r.sog<102.3?r.sog+' уз.':'Скорость неизвестна'
  return {id:'m'+r.mmsi,name:[r.name?.trim(),'MMSI '+r.mmsi].filter(Boolean).join(' · '),
    layer:'ships',point:[r.lon,r.lat],heading:r.cog,
    detail:speed+(r.cog>=0&&r.cog<360?' · '+r.cog+'°':'')+' · '+new Date(r.timestampExternal).toISOString().slice(11,19)+' UTC'}
}
export async function fetchLayer(layer:Exclude<Layer,'city'>, [lon,lat]:Point, signal:AbortSignal) {
  const q=layer==='air'?'?lat='+lat.toFixed(2)+'&lon='+lon.toFixed(2):''
  const r=await fetch('/api/orbit/'+layer+q,{signal,headers:{'X-Etherion':'web'}})
  if(!r.ok) throw Error()
  const {time,rows}=await r.json()
  const items:Target[]=[]
  for(const row of rows) {
    if(layer==='space'||layer==='geo') {
      try {
        const sat=json2satrec(row)
        const loc=locate(sat,Date.now())
        if(loc) items.push({...loc,layer,sat,id:(layer==='geo'?'g':'s')+row.NORAD_CAT_ID,
          name:(row.NORAD_CAT_ID==25544?'МКС · ':row.NORAD_CAT_ID==48274?'Тяньгун · ':'')+row.OBJECT_NAME})
      } catch { continue }
    } else if(layer==='ships') {
      const [lon,lat]=row.geometry.coordinates
      const t=vessel({...row.properties,lon,lat})
      if(t)items.push(t)
    } else if(layer==='air') {
      if(!Number.isFinite(row.lon)||!Number.isFinite(row.lat)||row.seen_pos>90) continue
      items.push({layer,id:'a'+row.hex,point:[row.lon,row.lat],heading:row.track,
        name:row.flight?.trim()||row.r||row.hex,
        detail:(row.t||'Борт')+' · '+(Number.isFinite(row.alt_baro)?Math.round(row.alt_baro*.3048)+' м':
          row.alt_baro==='ground'?'На земле':'Высота неизвестна')})
    } else {
      const [x,y,depth]=row.geometry.coordinates
      const p=row.properties
      items.push({layer,id:'q'+row.id,point:[x,y],name:'M'+p.mag+' · '+p.place,
        detail:'Глубина '+Math.round(depth)+' км · '+new Date(p.time).toLocaleString('ru')})
    }
  }
  return {time,items}
}
