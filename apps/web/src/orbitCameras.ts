import type {Point} from './orbit'

export const providers={
  fintraffic:{country:'Финляндия',name:'Fintraffic / Digitraffic',point:[26,64] as Point,height:2100000,
    url:'https://www.digitraffic.fi/en/road-traffic/#weather-cameras'},
  vegvesen:{country:'Норвегия',name:'Statens vegvesen',point:[13,65] as Point,height:2700000,
    url:'https://dataut.vegvesen.no/dataset/webkamera'},
  tfl:{country:'Великобритания',name:'Powered by TfL Open Data',point:[-.12,51.51] as Point,height:65000,
    url:'https://tfl.gov.uk/corporate/terms-and-conditions/transport-data-service'}
}
export type Provider=keyof typeof providers
export interface RoadCamera {
  id:string
  name:string
  point:Point
  views:string[]
  fault:boolean
  type:'snapshot'|'hls'
  heading?:number|null
  provider:Provider
}
export type CameraAction={provider?:Provider,hls?:boolean,mode:'project'|'list'|'grid'|'expand'|'past'|'now'|'close',term?:string,index?:number,hours?:number}
export type CameraState='live'|'fallback'|'loading'|'snapshot'|'archive'|'stale'|'unknown'|'unavailable'|'gap'
export const captions:Record<CameraState,string>={
  live:'Эфир · HLS',fallback:'Эфир недоступен · снимок',loading:'Загрузка',snapshot:'Снимок',archive:'Архив',stale:'Устаревший снимок',
  unknown:'Время неизвестно',unavailable:'Кадр недоступен',gap:'Нет кадра за это время'
}
export const cameraTime=(time:number)=>time?new Date(time).toISOString().slice(5,19).replace('T',' ')+' UTC':''
export async function camerasAPI(path:string,signal:AbortSignal){
  const r=await fetch('/api/orbit/cameras'+path,{signal,headers:{'X-Etherion':'web'}})
  if(!r.ok)throw Error('Камеры недоступны.')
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
  if(/проекц|спроецируй/.test(q))return {mode:'project'}
  if(/^(закрой|скрой|выключи|убери)/.test(q))return {mode:'close'}
  if(/(на весь экран|разверни|увеличь)/.test(q)){
    const index=['перв','втор','треть','четверт'].findIndex((s,i)=>q.includes(s)||q.includes(String(i+1)))
    return {mode:'expand',index:Math.max(index,0)}
  }
  if(/(сейчас|последн|свеж|реально[ем] врем)/.test(q))return {mode:'now'}
  if(!/^(покажи|включи|открой|найди|выведи)/.test(q))return
  const grid=/(четыре|4 |мультипросмотр)/.test(q)
  const hls=/hls|прямо(й|м) эфир|онлайн|трансляци/.test(q)
  const provider=/лондон|британ|англи/.test(q)?'tfl':/финлян|хе[лль]+синки/.test(q)?'fintraffic':
    /норвег|осло|берген|тронхейм/.test(q)||hls?'vegvesen':undefined
  const term=q.replace(/^.*?камер[а-я]*\s*/, '').replace(/^(в городе |в |из |города )/,'')
    .replace(/(?:в |из )?(?:норвегии?|великобритании?|финляндии?|англии?)|в прямом эфире|прямой эфир|онлайн|hls|с видом на город|пожалуйста|на карте|рядом со мной/g,'').trim()
  return {mode:grid?'grid':'list',term,provider,hls}
}
export function cameraQuery(text:string){
  return text.toLowerCase().trim().replace(/хельсинки|хелсинки/g,'helsinki').replace(/финляндии|финляндия/g,'')
    .replace(/лондоне?|осло|бергене?|тронхейме?/g,v=>v.startsWith('лонд')?'london':v==='осло'?'oslo':v.startsWith('бер')?'bergen':'trondheim')
    .replace(/тампере/g,'tampere').replace(/турку/g,'turku').replace(/эспоо/g,'espoo')
    .replace(/вантаа/g,'vantaa').replace(/оулу/g,'oulu').replace(/рованиеми/g,'rovaniemi')
    .normalize('NFD').replace(/\p{Diacritic}/gu,'')
}
