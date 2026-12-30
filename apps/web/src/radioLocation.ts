import type {Station} from './useRadioPlayer'
import type {Point} from './orbit'
import {countryTarget, type Place} from './orbitPlaces'

export type RadioLocation={point:Point,height:number,label:string,approximate?:boolean,overview?:boolean}

export function validPoint(p:unknown):p is Point{
  return Array.isArray(p)&&p.length===2&&p.every(Number.isFinite)&&Math.abs(p[0])<=180&&Math.abs(p[1])<=90&&!!(p[0]||p[1])
}

export function hasCoordinates(s:Station):s is Station&{point:Point}{
  return validPoint(s.point)
}

// A relay with the same name is only a hint. Never select between different sites.
export function matchRadio(s:Station,others:Station[]):RadioLocation|undefined{
  const fresh=others.find(r=>r.id===s.id&&hasCoordinates(r))
  if(fresh?.point)return {point:fresh.point,height:145000,label:'Обновлённые координаты каталога'}
  const norm=(value:string)=>value?.trim().toLowerCase().replace(/\s+/g,' ')
  const matches=others.filter(hasCoordinates).filter(r=>r.id!==s.id&&norm(r.name)===norm(s.name)
    &&r.code===s.code&&(!s.region||!r.region||norm(r.region)===norm(s.region)))
  if(!s.code||!matches.length||matches.some(r=>r.point.join()!==matches[0].point.join()))return
  return {point:matches[0].point,height:180000,label:'≈ Одноимённый поток в той же стране · Radio Browser',approximate:true}
}

export async function locateRadio(s:Station,signal:AbortSignal):Promise<RadioLocation|undefined>{
  if(!s.approximate&&hasCoordinates(s))return {point:s.point,height:145000,label:'Координаты из каталога'}
  const code=s.code?.trim().toUpperCase()
  if(s.sdr)return
  // https://wavefarm.org/art-park/visit — centre of Acra, not the antenna.
  if(s.id==='aed219ac-09a6-42ff-a2e8-10ca9dd6807d'&&code==='US')
    return {point:[-74.05528,42.31083],height:85000,label:'≈ Акра (Acra), штат Нью-Йорк · Wave Farm',approximate:true}
  const region=s.region?.trim()
  if(region?.length>=2&&region.length<=100){
    try{
      const response=await fetch('/api/orbit/places?q='+encodeURIComponent(region),
        {headers:{'X-Etherion':'web'},signal:AbortSignal.any([signal,AbortSignal.timeout(2500)])})
      if(response.ok){
        const {rows}:{rows:Place[]}=await response.json()
        const matches=rows.filter(p=>p.exact&&p.country_code===code)
        if(matches.length===1){
          const city=matches[0]
          return {point:[city.longitude,city.latitude],height:240000,approximate:true,
            label:'≈ Ориентир по региону · '+city.name+' · GeoNames'}
        }
      }
    }catch{if(signal.aborted)return}
  }
  if(signal.aborted)return
  if(s.name.trim().length>=3&&s.name.length<=90){
    try{
      const params=new URLSearchParams({name:s.name,geo:'1'})
      if(code)params.set('country',code)
      const res=await fetch('/api/radio/search?'+params,
        {headers:{'X-Etherion':'web'},signal:AbortSignal.any([signal,AbortSignal.timeout(3500)])})
      if(res.ok){
        const found=matchRadio(s,(await res.json()).items)
        if(found)return found
      }
    }catch{if(signal.aborted)return}
  }
  if(!/^[A-Z]{2}$/.test(code))return
  const country=countryTarget(code)
  if(country)return {point:country.point,height:Math.max(90000,Math.min(14000000,Math.sqrt(country.area||1)*3300)),
    label:'Обзор страны · '+country.name+'. Координат станции нет.',overview:true}
}
