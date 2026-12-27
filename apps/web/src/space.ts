export const unit=6378137/.95
export const bodies=[
  {id:'sun',name:'Солнце',radius:4,orbit:0,angle:0,tilt:7,spin:1},
  {id:'mercury',name:'Меркурий',radius:.51,orbit:7,angle:2.55,tilt:0,spin:.4},
  {id:'venus_atmosphere',name:'Венера',radius:.84,orbit:10,angle:5.5,tilt:3,spin:-.2},
  {id:'earth_daymap',name:'Земля',radius:.95,orbit:14,angle:.59,tilt:23,spin:1.5},
  {id:'moon',name:'Луна',radius:.29,orbit:2.05,angle:-.93,tilt:7,spin:.45},
  {id:'mars',name:'Марс',radius:.68,orbit:18,angle:3.58,tilt:25,spin:1.4},
  {id:'jupiter',name:'Юпитер',radius:2.6,orbit:24,angle:2.84,tilt:3,spin:2.3},
  {id:'saturn',name:'Сатурн',radius:2.13,orbit:31,angle:-.24,tilt:27,spin:2.1},
  {id:'uranus',name:'Уран',radius:1.43,orbit:38,angle:3.66,tilt:98,spin:1.8},
  {id:'neptune',name:'Нептун',radius:1.38,orbit:45,angle:.31,tilt:28,spin:1.7},
]

export function bodyCenter(id:string) {
  const earth=bodies.find(b=>b.id==='earth_daymap')!
  const b=bodies.find(b=>b.id===id) || bodies[0]
  const offset=b.id==='moon'?0:earth.orbit
  const x=b.orbit*Math.cos(b.angle)-offset*Math.cos(earth.angle)
  const z=b.orbit*Math.sin(b.angle)-offset*Math.sin(earth.angle)
  return {x:z*unit,y:x*unit,z:0}
}

export function spaceCommand(text:string) {
  const match=text.trim().toLowerCase().match(/^(?:(?:марк|эфирион)[, ]+)?(?:открой|покажи|включи|запусти) (?:мне )?(?:режим |планету )?([а-яё ]+?)[.!?]*$/)
  if(!match) return ''
  const subject=match[1]
  if(['космос','солнечную систему'].includes(subject)) return 'space'
  if(['галактику','млечный путь'].includes(subject)) return 'space/galaxy'
  if(subject==='вселенную') return 'space/universe'
  const body=bodies.find(b=>b.name.toLowerCase().replace(/а$/,'у').replace(/я$/,'ю')===subject)
  return body?'space/'+body.id:''
}
