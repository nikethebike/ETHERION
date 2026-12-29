export type RadioQuery={name?:string,country?:string,genre?:string,city?:string,geo?:string}
export type RadioAction={kind:'radio',action:'play'|'search'|'resume'|'next'|'prev'|'down'|'up'|'track'|'save'|'timer'|'sdr'|'stop'|'globe'|'weather'|'weatherStop'|'weatherRepeat',query?:RadioQuery,minutes?:number}
const countries:Record<string,string>={японск:'JP',американск:'US',российск:'RU',русск:'RU',украинск:'UA',французск:'FR',немецк:'DE',британск:'GB',итальянск:'IT',испанск:'ES',канадск:'CA'}
const genres:Record<string,string>={джаз:'jazz',рок:'rock',поп:'pop',классическ:'classical',электронн:'electronic',новост:'news',блюз:'blues',метал:'metal'}
export function radioIntent(text:string,active=false):RadioAction|undefined{
  const phrase=text.replace(/-/g,' ').replace(/(?:какое нибудь|какую нибудь|мне) /g,'')
  if(/^(?:покажи|включи|открой) (?:sdr|сдр|киви сдр)(?: (?:приемники|на карте|радио))?$/.test(phrase))return {kind:'radio',action:'sdr'}
  if(/^(?:выключи|останови) (?:sdr|сдр)$/.test(phrase))return {kind:'radio',action:'stop'}
  const weather=phrase.match(/^(?:включи|открой|запусти) (?:погодное радио|метеорадио|радио погоды)(?: (?:в |во |для )?(.+))?$/)
  if(weather)return {kind:'radio',action:'weather',query:weather[1]?{city:weather[1]}:undefined}
  if(/^(?:выключи|останови) (?:погодное радио|метеорадио|радио погоды)$/.test(phrase))return {kind:'radio',action:'weatherStop'}
  if(/^(?:повтори сводку погоды|повтори погодную сводку)$/.test(phrase))return {kind:'radio',action:'weatherRepeat'}
  const actions:Record<string,RadioAction['action']>={
    'включи радио':'resume','запусти радио':'resume','выключи радио':'stop','останови радио':'stop',
    'следующая станция':'next','предыдущая станция':'prev','следующая радиостанция':'next',
    'покажи радиостанции':'globe','открой радио':'globe','открой sdr':'sdr','открой сдр':'sdr','открой web sdr':'sdr','открой websdr':'sdr',
    'что сейчас играет':'track','что играет':'track','сделай радио потише':'down','сделай радио погромче':'up',
    'добавь радиостанцию в избранное':'save'
  }
  if(active)Object.assign(actions,{'сделай потише':'down','сделай погромче':'up','добавь в избранное':'save','потише':'down','погромче':'up'})
  if(Object.hasOwn(actions,phrase))return {kind:'radio',action:actions[phrase]}
  const timer=phrase.match(/^выключи (радио )?через (\d+|тридцать|пятнадцать|десять) минут/)
  if(timer&&(active||timer[1]))return {kind:'radio',action:'timer',minutes:Number(timer[2])||({тридцать:30,пятнадцать:15,десять:10} as Record<string,number>)[timer[2]]}
  const city=phrase.match(/^(?:покажи|какие|найди) радиостанции (?:есть )?(?:в |во )?(.+)$/)
  if(city){
    const cities:Record<string,string>={москвы:'Москва',москве:'Москва',донецке:'Донецк',донецка:'Донецк',киеве:'Киев',киева:'Киев',петербурге:'Петербург',токио:'Tokyo',лондоне:'London'}
    return {kind:'radio',action:'search',query:{city:cities[city[1]]||city[1]}}
  }
  if(!/^(включи|найди|покажи|запусти) /.test(phrase))return
  const action=/^(найди|покажи)/.test(phrase)?'search':'play'
  if(/европ[ау] плюс|europa plus/.test(phrase))return {kind:'radio',action,query:{name:'Europa Plus',country:'RU'}}
  if(!/радио|(?:рок|джаз|поп|блюз) станцию/.test(phrase))return
  const pick=(dict:Record<string,string>)=>Object.entries(dict).find(([key])=>phrase.includes(' '+key))?.[1]
  const country=pick(countries),genre=pick(genres)
  if(country||genre)return {kind:'radio',action,query:{country,genre}}
  const name=phrase.match(/^(?:включи|найди|покажи|запусти) (?:радиостанцию|радио) (.+)$/)?.[1]
  if(name)return {kind:'radio',action,query:{name}}
}
