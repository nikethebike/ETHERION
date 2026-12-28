import type {Point} from './orbit'

export interface RoadCamera {
  id:string
  name:string
  point:Point
  views:string[]
  fault:boolean
  type:'snapshot'
  provider:'fintraffic'
}
export type CameraAction={mode:'list'|'grid'|'expand'|'past'|'now'|'close',term?:string,index?:number,hours?:number}
export type CameraState='loading'|'snapshot'|'archive'|'stale'|'unknown'|'unavailable'|'gap'
export const captions:Record<CameraState,string>={
  loading:'Загрузка',snapshot:'Снимок',archive:'Архив',stale:'Устаревший снимок',
  unknown:'Время неизвестно',unavailable:'Кадр недоступен',gap:'Нет кадра за это время'
}
export const cameraTime=(time:number)=>time?new Date(time).toISOString().slice(5,19).replace('T',' ')+' UTC':''
export async function camerasAPI(path:string,signal:AbortSignal){
  const r=await fetch('/api/orbit/cameras'+path,{signal,headers:{'X-Etherion':'web'}})
  if(!r.ok)throw Error('Камеры Fintraffic недоступны.')
  return r
}
export function cameraIntent(text:string):CameraAction|undefined{
  const q=text.toLowerCase().replace(/ё/g,'е').replace(/[,.:!?…]/g,' ').replace(/\s+/g,' ').trim()
    .replace(/^(марк|эфирион) /,'').replace(/^пожалуйста /,'')
  const history=q.match(/(?:камер|кадр|погод|снимок|здесь).*?(один|два|три|четыре|шесть|двенадцать|\d{1,2})? ?час(?:а|ов)? назад/)
  if(history){
    const words:Record<string,number>={один:1,два:2,три:3,четыре:4,шесть:6,двенадцать:12}
    return {mode:'past',hours:words[history[1]]||Number(history[1]||1)}
  }
  if(!/камер/.test(q))return
  if(/^(закрой|скрой|выключи|убери)/.test(q))return {mode:'close'}
  if(/(на весь экран|разверни|увеличь)/.test(q)){
    const index=['перв','втор','треть','четверт'].findIndex((s,i)=>q.includes(s)||q.includes(String(i+1)))
    return {mode:'expand',index:Math.max(index,0)}
  }
  if(/(сейчас|последн|свеж|реально[ем] врем)/.test(q))return {mode:'now'}
  if(!/^(покажи|включи|открой|найди|выведи)/.test(q))return
  const grid=/(четыре|4 |мультипросмотр)/.test(q)
  const term=q.replace(/^.*?камер[а-я]*\s*/, '').replace(/^(в городе |в |из |города )/,'')
    .replace(/с видом на город|пожалуйста|на карте|рядом со мной/g,'').trim()
  return {mode:grid?'grid':'list',term}
}
export function cameraQuery(text:string){
  return text.toLowerCase().trim().replace(/хельсинки|хелсинки/g,'helsinki').replace(/финляндии|финляндия/g,'')
    .replace(/тампере/g,'tampere').replace(/турку/g,'turku').replace(/эспоо/g,'espoo')
    .replace(/вантаа/g,'vantaa').replace(/оулу/g,'oulu').replace(/рованиеми/g,'rovaniemi')
    .normalize('NFD').replace(/\p{Diacritic}/gu,'')
}
