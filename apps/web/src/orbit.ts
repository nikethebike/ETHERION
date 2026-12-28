import { degreesLat, degreesLong, eciToGeodetic, eciToEcf, gstime, json2satrec, propagate, type SatRec } from 'satellite.js'

export type Point = [number, number]
export type Fixed = [number,number,number]
export type Layer = 'space'|'geo'|'air'|'seismic'|'city'|'ships'
import {broadcast} from './satelliteFamilies'
export const categories={rassvet:'Рассвет · Бюро 1440',sat_weather:'Метеоспутники',sat_science:'Наука',sat_resource:'Наблюдение Земли',sat_galileo:'Навигация Galileo'}
export type Feed=Exclude<Layer,'city'>|keyof typeof categories|'worldair'
export type Fields=Record<string,string|undefined>
export type Source={name:string,url:string}
export type Portrait={src:string,source:string,author:string,license:string,licenseUrl:string}
export interface Target {
  id:string
  name:string
  layer:Layer
  point:Point
  description?:string
  identity?:Fields
  metadata?:Fields
  telemetry?:Fields
  media?:Portrait
  sources?:Source[]
  sat?:SatRec
  fixed?:Fixed
  heading?:number
  elevation?:number
  altitude?:number
  observed?:number
  flight?:string
  model?:string
  search?:string
  family?:string
}
export const cities:Target[] = [
  ['Москва',37.62,55.75],['Санкт-Петербург',30.32,59.94],['Казань',49.12,55.79],
  ['Екатеринбург',60.6,56.84],['Новосибирск',82.92,55.03],['Владивосток',131.88,43.12],
  ['Лондон',-.13,51.51],['Париж',2.35,48.86],['Нью-Йорк',-74,40.71],
  ['Лос-Анджелес',-118.24,34.05],['Токио',139.69,35.68],['Пекин',116.4,39.9],
  ['Дубай',55.27,25.2],['Сидней',151.21,-33.87],['Кейптаун',18.42,-33.93],
  ['Рио-де-Жанейро',-43.17,-22.91],['Сингапур',103.82,1.35]
].map(([name,x,y])=>({name:String(name),id:String(name),layer:'city',point:[+x,+y],description:'Город'}))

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
  const v=state.velocity
  return {point,fixed,telemetry:{'Высота':Math.round(p.height)+' км',
    'Скорость':Math.hypot(v.x,v.y,v.z).toFixed(2)+' км/с'}}
}

export interface Vessel {
  imo?:number,shipType?:number,callSign?:string,destination?:string,referencePointA?:number,referencePointB?:number,referencePointC?:number,referencePointD?:number
  mmsi:number, name?:string, lon:number, lat:number, sog:number, cog:number, timestampExternal:number
}
export function vessel(r:Vessel,stream=false):Target|undefined {
  if(!(Math.abs(r.lat)<=90&&Math.abs(r.lon)<=180&&r.mmsi>0&&r.timestampExternal>Date.now()-3600000)) return
  const speed=r.sog!=null&&r.sog>=0&&r.sog<102.3?r.sog+' уз.':undefined
  const type=Math.floor((r.shipType||0)/10)
  const family=({6:'Пассажирское',7:'Грузовое',8:'Танкер'} as Record<number,string>)[type]||
    (r.shipType===52?'Буксир':r.shipType===30?'Рыболовное':'Судно')
  const length=(r.referencePointA||0)+(r.referencePointB||0)
  const width=(r.referencePointC||0)+(r.referencePointD||0)
  return {id:'m'+r.mmsi,name:[r.name?.trim(),'MMSI '+r.mmsi].filter(Boolean).join(' · '),
    layer:'ships',point:[r.lon,r.lat],heading:r.cog,observed:r.timestampExternal,family,
    model:type===8?'tanker':type===7?'cargo':type===6?'ferry':'vessel',
    search:[r.callSign,r.imo,r.destination,family].filter(Boolean).join(' '),
    identity:{MMSI:String(r.mmsi),IMO:r.imo?String(r.imo):undefined,'Позывной':r.callSign},
    metadata:{'Тип':family,'Длина':length?length+' м':undefined,'Ширина':width?width+' м':undefined,'Пункт назначения':r.destination},
    telemetry:{'Скорость':speed,'Курс':r.cog!=null&&r.cog>=0&&r.cog<360?r.cog+'°':undefined},
    sources:[stream?{name:'AISStream',url:'https://aisstream.io/'}:{name:'Fintraffic · AIS',url:'https://www.digitraffic.fi/en/marine-traffic/'}]}
}
export async function fetchLayer(feed:Feed, [lon,lat]:Point, signal:AbortSignal) {
  const group=feed in categories?feed as keyof typeof categories:undefined
  const layer:Layer=group?'space':feed==='worldair'?'air':feed as Layer
  const q=feed==='air'?'?lat='+lat.toFixed(2)+'&lon='+lon.toFixed(2):''
  const r=await fetch('/api/orbit/'+feed+q,{signal,headers:{'X-Etherion':'web'}})
  if(!r.ok) throw Error()
  const {time,rows}=await r.json()
  const items:Target[]=[]
  for(const row of rows) {
    if(layer==='space'||layer==='geo') {
      try {
        if(group&&/^(DMSP|USA |COSMOS|YAOGAN|NROL|OFEQ|SAR-LUPE)/i.test(row.OBJECT_NAME))continue
        const tv=broadcast(Number(row.NORAD_CAT_ID))
        const sat=json2satrec(row)
        const loc=locate(sat,Date.now())
        if(loc) items.push({...loc,layer,sat,family:group?categories[group]:tv,search:tv,id:(group?({rassvet:'b',sat_weather:'w',sat_resource:'r',sat_science:'n',sat_galileo:'e'})[group]:layer==='geo'?'g':'s')+row.NORAD_CAT_ID,
          identity:{NORAD:String(row.NORAD_CAT_ID),COSPAR:row.OBJECT_ID},
          metadata:{...(tv?{'Семейство ТВ':tv.split(' ')[0]}:{}),...(row.NORAD_CAT_ID==32299?{'Прежнее название':'Sirius 4'}:{}),
            'Категория':group?categories[group]:layer==='geo'?'Геосинхронные':'Орбитальные станции',
            'Орбита':layer==='geo'?'Геосинхронная':row.ECCENTRICITY>.25?'Высокоэллиптическая':
              row.MEAN_MOTION>11.25?'Низкая околоземная':row.MEAN_MOTION>1.01?'Средняя околоземная':'Высокая околоземная',
            'Наклонение':row.INCLINATION+'°','Период':(1440/row.MEAN_MOTION).toFixed(1)+' мин'},
          sources:[{name:'CelesTrak · SGP4',url:'https://celestrak.org/satcat/table-satcat.php?CATNR='+row.NORAD_CAT_ID}],
          name:(row.NORAD_CAT_ID==25544?'МКС · ':row.NORAD_CAT_ID==48274?'Тяньгун · ':'')+row.OBJECT_NAME})
      } catch { continue }
    } else if(layer==='ships') {
      const [lon,lat]=row.geometry.coordinates
      const t=vessel({...row.properties,lon,lat})
      if(t)items.push(t)
    } else if(layer==='air') {
      if(!Number.isFinite(row.lon)||!Number.isFinite(row.lat)||row.seen_pos>90) continue
      if((row.dbFlags&1)!==0)continue
      const flight=row.flight?.trim()||''
      const elevation=row.meters??(Number.isFinite(row.alt_geom)?row.alt_geom*.3048:
        Number.isFinite(row.alt_baro)?row.alt_baro*.3048:undefined)
      const kmh=row.velocity!=null?row.velocity*3.6:row.gs*1.852
      const climb=row.climb??row.baro_rate*.00508
      const family=/^(B7[478]|A3[358])/.test(row.t)?'wide':/^(AT|DH8|SF3|C17)/.test(row.t)?'prop':'jet'
      items.push({layer,id:'a'+row.hex,point:[row.lon,row.lat],heading:row.track,elevation,flight,
        observed:row.observed??time-(row.seen_pos||0)*1000,model:family,
        name:flight||row.r||row.hex,search:[row.hex,row.r,row.t,row.country].filter(Boolean).join(' '),
        identity:{'ICAO 24':row.hex.toUpperCase(),'Регистрация':row.r,'Позывной':flight},
        metadata:{'Тип ICAO':row.t,'Страна регистрации':row.country},
        telemetry:{'Высота':elevation==null?undefined:Math.round(elevation)+' м',
          'Скорость':Number.isFinite(kmh)?Math.round(kmh)+' км/ч':undefined,'Курс':Number.isFinite(row.track)?Math.round(row.track)+'°':undefined,
          'Вертикальная скорость':Number.isFinite(climb)?climb.toFixed(1)+' м/с':undefined,
          'Положение':row.alt_baro==='ground'?'На земле':elevation!=null?'В полёте':undefined},
        sources:[feed==='worldair'?{name:'OpenSky',url:'https://opensky-network.org/'}:{name:'ADSB.lol',url:'https://www.adsb.lol/'}]})
    } else {
      const [x,y,depth]=row.geometry.coordinates
      const p=row.properties
      items.push({layer,id:'q'+row.id,observed:p.time,point:[x,y],name:'M'+p.mag+' · '+p.place,
        description:'Глубина '+Math.round(depth)+' км · '+new Date(p.time).toLocaleString('ru')})
    }
  }
  return {time,items}
}
