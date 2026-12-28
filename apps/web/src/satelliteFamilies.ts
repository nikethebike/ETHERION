// NORAD aliases for broadcast families, not a live channel or transponder list.
const families=[
  ['ASTRA','астра',[29055,31306,32299,33436,36581,37775,38778,39285,39617,40364,60086]],
  ['AMOS','амос',[32794,39237,40107,44479]],
  ['HOTBIRD','хотберд хотбирд хотбёрд',[33459,54048,54225]],
  ['TURKSAT','турксат тюрксат',[33056,39522,40984,47306,50212,60233]],
  ['THOR','тор',[32487,36033,40613]],
  ['NILESAT','нильсат найлсат',[36830,52817]],
  ['BADR','бадр',[29526,36592,41029,56757]],
  ['HISPASAT','испасат',[37264,41942,43228]],
  ['YAMAL','ямал',[28089,38978,39022,40345,44307]],
  ['EXPRESS-AM','экспрессам',[33595,39487,40505,40895,41191]],
  ['EXPRESS-AT','экспрессат',[39612,39613]],
  ['EUTELSAT','евтелсат еутелсат',[36101,59346]],
  ['SES-5','сес5',[38652]]
] as const
const tv=new Map<number,string>()
for(const [family,aliases,ids] of families){
  for(const id of ids)tv.set(id,family+' '+aliases+(id===32299?' Sirius 4 Сириус 4':''))
}
export const broadcast=(id:number)=>tv.get(id)
export function normalizeName(value:string){
  let s=value.toLowerCase().replace(/ё/g,'е').replace(/[\s-]+/g,'')
    .replace(/старлин[кг]|спейсикс|spacex/g,'starlink').replace(/рассвет|бюро1440/g,'rassvet')
    .replace(/сириус/g,'sirius').replace(/астра4а/g,'astra4a').replace(/хотб[ие]рд/g,'hotbird')
  for(const [family,variants] of families){
    for(const v of variants.split(' '))if(s.startsWith(v))s=family.toLowerCase().replace('-','')+s.slice(v.length)
  }
  return s
}
export function familyFilter(value:string){
  if(/^(?:телевизионн.*спутник.*|телеспутник.*|спутник[иаов]* (тв|телевидения)|тв|tv)$/i.test(value))return 'tv'
  const s=normalizeName(value)
  if(/^(starlink|rassvet|sirius|hotbird|astra|amos|turksat|thor|nilesat|badr|hispasat|yamal|expressam|expressat|eutelsat|ses5)[0-9a-z]*$/.test(s))return s
  return ''
}
export function familyMatches(name:string,id:number,filter:string){
  if(!filter)return true
  if(filter==='tv')return tv.has(id)
  if(filter==='sirius'||filter==='sirius4')return id===32299
  return normalizeName(name).includes(filter)
}
