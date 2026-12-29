/** A fictional New Year journey: no real tracking data, no external service. */
export type FrostPoint=[number,number]
type City=[name:string,lon:number,lat:number,offsetMinutes:number,minute:number]
const cities:City[]=[
  ['Киритимати',-157.4,1.9,840,0],
  ['Окленд',174.76,-36.85,780,0],
  ['Сидней',151.21,-33.87,660,0],
  ['Владивосток',131.89,43.12,600,0],
  ['Токио',139.69,35.68,540,-8],
  ['Якутск',129.73,62.03,540,8],
  ['Сеул',126.98,37.57,540,18],
  ['Пекин',116.4,39.9,480,-8],
  ['Иркутск',104.28,52.29,480,8],
  ['Бангкок',100.5,13.76,420,-8],
  ['Красноярск',92.87,56.02,420,8],
  ['Дакка',90.41,23.81,360,0],
  ['Нью-Дели',77.21,28.61,330,0],
  ['Алматы',76.89,43.24,300,-8],
  ['Екатеринбург',60.6,56.84,300,8],
  ['Дубай',55.27,25.2,240,0],
  ['Москва',37.62,55.75,180,-8],
  ['Санкт-Петербург',30.31,59.94,180,8],
  ['Хельсинки',24.94,60.17,120,-6],
  ['Киев',30.52,50.45,120,6],
  ['Афины',23.73,37.98,120,16],
  ['Берлин',13.4,52.52,60,-10],
  ['Париж',2.35,48.86,60,8],
  ['Лондон',-0.13,51.51,0,0],
  ['Рейкьявик',-21.94,64.15,0,18],
  ['Прая',-23.51,14.93,-60,0],
  ['Ресифи',-34.88,-8.05,-180,-8],
  ['Буэнос-Айрес',-58.38,-34.6,-180,8],
  ['Галифакс',-63.57,44.65,-240,0],
  ['Нью-Йорк',-74,40.71,-300,-8],
  ['Торонто',-79.38,43.65,-300,8],
  ['Чикаго',-87.63,41.88,-360,0],
  ['Денвер',-104.99,39.74,-420,0],
  ['Лос-Анджелес',-118.24,34.05,-480,0],
  ['Анкоридж',-149.9,61.22,-540,0],
  ['Гонолулу',-157.86,21.31,-600,0],
]
const home:FrostPoint=[46.31,60.76] // Великий Устюг
export const FROST_GIFTS_PER_STOP=10000 // invented game score, not a population estimate
export type FrostStop={name:string,point:FrostPoint,time:number,offset:number,kind:'departure'|'city'|'arrival'}
export type FrostRoute={year:number,start:number,end:number,stops:FrostStop[]}
export type FrostFrame={point:FrostPoint,bearing:number,height:number,index:number,visited:number,gifts:number,progress:number,phase:'waiting'|'flying'|'home',last:FrostStop,next?:FrostStop}
export function frostSeason(epoch:number){
  const d=new Date(epoch)
  return d.getUTCMonth()===0&&d.getUTCDate()<=2?d.getUTCFullYear()-1:d.getUTCFullYear()
}
export function frostRoute(year:number):FrostRoute{
  const midnight=Date.UTC(year+1,0,1)
  const start=midnight-16*3600000,end=midnight+12*3600000
  const stops:FrostStop[]=[
    {name:'Великий Устюг',point:[...home],time:start,offset:180,kind:'departure'},
    ...cities.map(([name,lon,lat,offset,minute]):FrostStop=>({name,point:[lon,lat],time:midnight+(minute-offset)*60000,offset,kind:'city'})).sort((a,b)=>a.time-b.time),
    {name:'Великий Устюг',point:[...home],time:end,offset:180,kind:'arrival'}
  ]
  return {year,start,end,stops}
}
const rad=Math.PI/180
const vector=([lon,lat]:FrostPoint)=>[Math.cos(lat*rad)*Math.cos(lon*rad),Math.cos(lat*rad)*Math.sin(lon*rad),Math.sin(lat*rad)]
export function frostInterpolate(a:FrostPoint,b:FrostPoint,fraction:number):FrostPoint{
  const t=Math.max(0,Math.min(1,fraction))
  if(t===0)return [...a]
  if(t===1)return [...b]
  const u=vector(a),v=vector(b)
  const dot=Math.max(-1,Math.min(1,u.reduce((n,x,i)=>n+x*v[i],0)))
  const angle=Math.acos(dot),sin=Math.sin(angle)
  if(angle<1e-8)return [...a]
  if(Math.abs(sin)<1e-8)return [((a[0]+(((b[0]-a[0]+540)%360)-180)*t+540)%360)-180,a[1]+(b[1]-a[1])*t]
  const p=u.map((x,i)=>(Math.sin((1-t)*angle)*x+Math.sin(t*angle)*v[i])/sin)
  return [Math.atan2(p[1],p[0])/rad,Math.atan2(p[2],Math.hypot(p[0],p[1]))/rad]
}
function heading(a:FrostPoint,b:FrostPoint){
  const d=(b[0]-a[0])*rad,x=Math.sin(d)*Math.cos(b[1]*rad)
  const y=Math.cos(a[1]*rad)*Math.sin(b[1]*rad)-Math.sin(a[1]*rad)*Math.cos(b[1]*rad)*Math.cos(d)
  return (Math.atan2(x,y)/rad+360)%360
}
export function frostFrame(route:FrostRoute,epoch:number):FrostFrame{
  const t=Math.max(route.start,Math.min(route.end,Number.isFinite(epoch)?epoch:route.start))
  let index=0
  while(index+1<route.stops.length&&route.stops[index+1].time<=t)index++
  const last=route.stops[index],next=route.stops[index+1]
  const f=next?(t-last.time)/(next.time-last.time):0
  const point=next?frostInterpolate(last.point,next.point,f):[...last.point] as FrostPoint
  const ahead=next?frostInterpolate(last.point,next.point,Math.min(1,f+.002)):point
  const visited=Math.min(route.stops.length-2,index)
  return {point,bearing:heading(point,ahead),height:next&&epoch>=route.start?18000+Math.sin(Math.PI*f)*42000:5000,index,visited,
    gifts:visited*FROST_GIFTS_PER_STOP,progress:(t-route.start)/(route.end-route.start),
    phase:epoch<route.start?'waiting':epoch>=route.end?'home':'flying',last,next}
}
export const frostTime=(time:number)=>new Date(time).toISOString().slice(0,16).replace('T',' ')+' UTC'
export const frostLocal=(stop:FrostStop)=>new Date(stop.time+stop.offset*60000).toISOString().slice(11,16)
export type FrostAction='open'|'close'|'status'|'replay'|'live'|'tv'|'pause'|'radioOn'|'radioOff'|'radioRepeat'
export function frostIntent(phrase:string):FrostAction|undefined{
  if(/^(?:включи|открой) (?:рацию|переговоры|радиопереговоры) деда мороза$/.test(phrase))return 'radioOn'
  if(/^(?:выключи|закрой|останови) (?:рацию|переговоры|радиопереговоры) деда мороза$/.test(phrase))return 'radioOff'
  if(/^повтори (?:переговоры|радиопереговоры) деда мороза$/.test(phrase))return 'radioRepeat'
  const name='(?:деда мороза|дед мороз|дедушку мороза|санта клауса|санту|новогоднее путешествие|путешествие деда мороза|новогодний трекер)'
  if(new RegExp('^(?:покажи|открой|включи|найди) (?:мне )?'+name+'$').test(phrase))return 'open'
  if(/^(?:где (?:сейчас )?дед мороз|сколько подарков (?:доставил|раздал) дед мороз|сводка деда мороза)$/.test(phrase))return 'status'
  if(new RegExp('^(?:закрой|выключи|скрой) '+name+'$').test(phrase))return 'close'
  if(/^(?:повтори|запусти|покажи) (?:демо|повтор|полет|маршрут) деда мороза$/.test(phrase))return 'replay'
  if(/^(?:реальное время|текущее время) деда мороза$/.test(phrase))return 'live'
  if(/^(?:включи (?:тв|tv) режим деда мороза|следи за дедом морозом)$/.test(phrase))return 'tv'
  if(/^(?:пауза путешествия деда мороза|останови повтор деда мороза)$/.test(phrase))return 'pause'
}
