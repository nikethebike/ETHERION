import countries from './orbitCountries.json' with {type:'json'}
import landmarks from './orbitLandmarks.json' with {type:'json'}
import type {Target,Point,Fields} from './orbit'

export interface Place {
  id:number,name:string,admin1?:string,country?:string,country_code?:string,
  latitude:number,longitude:number,elevation?:number,population?:number,timezone?:string,
  exact?:boolean,feature_code?:string,updated?:string,distance?:number
}
const region=new Intl.DisplayNames(['ru'],{type:'region'})
const currencies=new Intl.DisplayNames(['ru'],{type:'currency'})
const list=Object.entries(countries)
const countryName=(code:string)=>region.of(code)||code
const number=(n?:number)=>n&&n>0?n.toLocaleString('ru-RU'):undefined
const link=(id:string|number)=>({name:'GeoNames · запись '+id,url:'https://www.geonames.org/'+id+'/'})
const aliases:Record<string,string>={'сша':'US','великобритания':'GB','рф':'RU','оаэ':'AE','кнр':'CN','юар':'ZA','корея':'KR'}
export function countryTarget(code:string):Target|undefined{
  const c=countries[code as keyof typeof countries]
  if(!c)return
  const name=countryName(code)
  const capital=landmarks.find(r=>r.country_code===code&&r.feature_code==='PPLC')?.name||c.capital
  return {id:'country-'+code,layer:'city',placeKind:'country',iso:code,name,area:c.area,
    point:[c.point[0],c.point[1]],description:'Страна или территория · GeoNames',
    identity:{'Столица':capital,'Население':number(c.population),'Площадь':c.area?number(c.area)+' км²':undefined},
    metadata:{'Название на английском':c.name,'Код ISO':code+' · '+c.iso3,
      'Валюта':/^[A-Z]{3}$/.test(c.currency)?currencies.of(c.currency)+' · '+c.currency:undefined,
      'Телефонный код':c.phone?'+'+c.phone:undefined,'Домен':c.domain},
    sources:[link(c.id),{name:'GeoNames · страны',url:'https://www.geonames.org/countries/'}]}
}
export function countryMatches(query:string){
  const q=query.trim().toLowerCase()
  if(q.length<2)return []
  return list.filter(([code,c])=>aliases[q]===code||[code,c.iso3,c.name,countryName(code)].some(s=>
    s.toLowerCase()===q||q.length>=3&&s.toLowerCase().startsWith(q)))
    .map(([code])=>countryTarget(code)!)
}
export function countryByNumber(id:string){
  const code=list.find(([,c])=>c.numeric===id.padStart(3,'0'))?.[0]
  return code?countryTarget(code):undefined
}
export function placeTarget(c:Place,local=true):Target{
  const iso=c.country_code||list.find(([code])=>countryName(code)===c.country)?.[0]
  const country=iso?countryName(iso):c.country
  const source=local?'GeoNames · локальный справочник':'Open-Meteo · GeoNames'
  const metadata:Fields={'Часовой пояс':c.timezone,'Высота местности':Number.isFinite(c.elevation)?c.elevation+' м':undefined,
    'Обновление записи':c.updated,'Статус':c.feature_code==='PPLC'?'Столица':c.feature_code==='PPLA'?'Административный центр':undefined,
    'До выбранной точки':c.distance!=null?c.distance.toLocaleString('ru-RU')+' км':undefined}
  return {id:'city-'+c.id,layer:'city',placeKind:'city',iso,point:[c.longitude,c.latitude],elevation:c.elevation,
    name:[...new Set([c.name,c.admin1,country].filter(Boolean))].join(' · '),description:source,
    identity:{'Население':number(c.population),'Регион':c.admin1,'Страна':country},metadata,
    sources:local?[link(c.id)]:[link(c.id),{name:source,url:'https://open-meteo.com/en/docs/geocoding-api'}]}
}
export async function nearestPlace([lon,lat]:Point,radius:number,signal:AbortSignal){
  const response=await fetch('/api/orbit/places?'+new URLSearchParams({lat:String(lat),lon:String(lon),radius:String(radius)}),
    {headers:{'X-Etherion':'web'},signal})
  if(!response.ok)throw Error()
  const row:Place|undefined=(await response.json()).rows[0]
  return row?placeTarget(row):undefined
}
