import type {Target} from './orbit'

// Shared 24-unit strokes for Cesium billboards, the fallback SVG and map overlays.
const strokes={
  rocket:'M6 13Q10 3 22 2Q21 14 11 18Z M8 10H4L1 15H7 M14 16V20L9 23V17 M5 18 2 21 M13 9a2 2 0 1 0 4 0a2 2 0 1 0-4 0',
  iss:'M1 12H23 M3 3H7V21H3Z M17 3H21V21H17Z M12 6V18M10 9H14V15H10Z',
  tiangong:'M3 9H21V14H3Z M12 14V22M10 2H14V9H10Z M1 5H7 M17 5H23 M6 18H18',
  starlink:'M2 5H19L22 14H5Z M9 5 12 14M6 18H21M13 18V22',
  geo:'M6 12a6 6 0 1 0 12 0a6 6 0 1 0-12 0 M5 11Q-4 19 11 15T21 8 M17 3H22V8H17Z',
  broadcast:'M3 6Q1 23 18 20Z M11 13 17 7M15 3Q21 3 21 9 M7 18 4 22H14',
  dawn:'M2 17H22 M6 17a6 6 0 0 1 12 0 M12 3V7 M3 7 6 10 M21 7 18 10 M6 21H18',
  weatherSat:'M5 19Q-1 16 4 11Q6 10 8 11Q12 4 17 12Q24 11 21 19Z M5 7V3 M10 7 13 4 M2 8 1 7',
  observation:'M1 12Q12 -3 23 12Q12 27 1 12Z M8 12a4 4 0 1 0 8 0a4 4 0 1 0-8 0',
  science:'M3 11 18 3 22 10 7 17Z M12 14 7 22 M12 14 17 22 M15 5 18 12',
  navigation:'M3 12 22 2 12 22 10 14Z',
  base:'M2 11 12 2 22 11 M5 9V21H19V9 M10 21V14H14V21',
  stop:'M5 22V2L21 7 5 13',
  forecast:'M3 12a9 9 0 1 0 18 0a9 9 0 1 0-18 0 M12 6V12L16 15',
  crossing:'M2 21V10L12 3 22 10V21 M8 21V12H16V21',
  openGate:'M3 22V13H8V22Z M6 13 18 1 M11 18 15 22 23 13',
  closedGate:'M2 22V9H7V22Z M7 9H22V14H7 M11 9 14 14 M17 9 20 14',
  bgp:'M2 6H14V18H22 M18 14 22 18 18 22 M14 6H22 M18 2 22 6 18 10 M2 18H8V12',
  radar:'M5 18Q0 17 2 11Q3 8 6 8Q10 -2 17 8Q24 8 22 15L19 18 M12 11V16 M12 20V21',
  cables:'M1 12H6V7H10V17H6V12 M23 12H18V7H14V17H18V12',
  satellite:'M8 11 13 6 18 11 13 16Z M1 5 5 1 10 6 6 10Z M14 18 18 14 23 19 19 23Z M5 13Q3 21 11 19Z M5 19 2 22 M16 8 20 4',
  city:'M5 10a7 7 0 1 1 14 0c0 5-7 12-7 12S5 15 5 10Z M9.5 10a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0-5 0',
  country:'M4 22V3 M4 4Q8 1 13 4T21 4V15Q17 18 12 15T4 15',
  seismic:'M1 12H6L9 5 12 20 15 3 18 12H23',
  camera:'M2 7H7L9 4H15L17 7H22V20H2Z M8 13a4 4 0 1 0 8 0a4 4 0 1 0-8 0',
  radio:'M10 10a2 2 0 1 0 4 0a2 2 0 1 0-4 0 M12 12 8 22M12 12 16 22M9 19H15 M7 5Q2 10 7 15M17 5Q22 10 17 15 M4 2Q-3 10 4 18M20 2Q27 10 20 18',
  masts:'M12 3 5 22M12 3 19 22M8 14H16M6 20 14 10M18 20 10 10M6 3Q2 6 6 9M18 3Q22 6 18 9',
  nuclear:'M10 12a2 2 0 1 0 4 0a2 2 0 1 0-4 0 M7 12H2A10 10 0 0 1 7 3.34L9.5 7.67Z M17 12H22A10 10 0 0 0 17 3.34L14.5 7.67Z M9.5 16.33 7 20.66A10 10 0 0 0 17 20.66L14.5 16.33Z',
  hydro:'M12 2C11 4 7 8 7 11a5 5 0 0 0 10 0c0-3-4-7-5-9Z M2 20Q5 17 9 20T16 20T22 20',
  trains:'M5 4Q12 1 19 4V16Q19 19 16 19H8Q5 19 5 16Z M5 11H19M12 4V11M8 15H9M15 15H16M8 19 5 22M16 19 19 22',
  birds:'M2 20Q6 17 7 12L4 5Q10 5 13 10L16 5Q20 1 23 7L20 8Q18 19 9 19Z M7 12 11 14',
  venues:'M8 7a4 4 0 1 0 8 0a4 4 0 1 0-8 0 M5 21V18Q5 14 12 14T19 18V21M3 5Q-1 8 4 11M21 5Q25 8 20 11M1 19V17Q1 14 4 14M23 19V17Q23 14 20 14',
  airQuality:'M2 7H11A3 3 0 1 0 8 4M2 12H19A3 3 0 1 0 16 9M5 17H14A3 3 0 1 1 11 20',
  news:'M5 21Q2 21 2 18V7H6 M5 21H19Q22 21 22 18V3H6V18Q6 21 5 21 M10 8H18M10 12H18M10 16H15',
  network:'M9 2H15V8H9Z M2 16H8V22H2Z M16 16H22V22H16Z M12 8V12M5 16V12H19V16',
  ioda:'M12 3 23 21H1Z M12 9V14M12 17V17.4',
  fire:'M12 2C13 8 6 8 7 14L4 10Q1 22 12 22Q24 20 19 9L17 12Q18 6 12 2Z M12 21Q8 19 13 14Q17 20 12 21',
  traffic:'M3 12 6 5H18L21 12V19H3Z M3 12H21M6 15H8M16 15H18M5 19V21M19 19V21',
  cyclone:'M4 15Q3 4 17 2M20 9Q21 20 7 22M6 12a6 6 0 1 0 12 0a6 6 0 1 0-12 0M11 12H13',
  gift:'M2 9H22V13H2ZM4 13V22H20V13M12 9V22M12 9Q1 9 5 3Q9 0 12 9Q15 0 19 3Q23 9 12 9',
  air:'M12 1Q14 2 14 8L22 14V16L14 13V18L17 21V22L12 21L7 22V21L10 18V13L2 16V14L10 8Q10 2 12 1Z',
  ships:'M2 12 12 8 22 12 18 20Q12 23 6 20Z M6 10V5H18V10M12 5V2M12 9V18'
}
export type SymbolName=keyof typeof strokes
const satelliteKinds:Partial<Record<string,SymbolName>>={
  l:'starlink',b:'dawn',w:'weatherSat',r:'observation',n:'science',e:'navigation'
}
export function targetSymbol(t:Target):SymbolName{
  if(t.placeKind==='country')return 'country'
  if(t.layer==='city'&&t.id.startsWith('pad-'))return 'rocket'
  if(t.layer==='geo')return t.search?'broadcast':'geo'
  if(t.layer==='space'){
    if(t.identity?.NORAD==='25544')return 'iss'
    if(t.identity?.NORAD==='48274')return 'tiangong'
    // Prefixes assigned by orbit.ts and the Starlink worker.
    return satelliteKinds[t.id[0]]??'satellite'
  }
  return t.layer
}

const canvases=new Map<string,HTMLCanvasElement>()
const urls=new WeakMap<HTMLCanvasElement,string>()
export function symbolCanvas(kind:SymbolName,color:string,selected=false){
  const key=kind+color+selected
  const cached=canvases.get(key)
  if(cached)return cached
  const image=document.createElement('canvas')
  image.width=image.height=96
  const ctx=image.getContext('2d')!
  ctx.scale(3,3)
  ctx.translate(4,4)
  ctx.lineJoin=ctx.lineCap='round'
  const path=new Path2D(strokes[kind])
  if(selected){
    ctx.beginPath()
    ctx.arc(12,12,15,0,Math.PI*2)
    ctx.fillStyle='#07090cef'
    ctx.fill()
    ctx.strokeStyle='#fff'
    ctx.lineWidth=1.6
    ctx.stroke()
  }
  ctx.strokeStyle='#05090df5'
  ctx.lineWidth=5.5
  ctx.stroke(path)
  ctx.strokeStyle=color
  ctx.lineWidth=2.4
  ctx.stroke(path)
  if(canvases.size>=128)canvases.delete(canvases.keys().next().value!)
  canvases.set(key,image)
  return image
}
export function symbolUrl(kind:SymbolName,color:string,selected=false){
  const image=symbolCanvas(kind,color,selected)
  let src=urls.get(image)
  if(!src){src=image.toDataURL();urls.set(image,src)}
  return src
}
