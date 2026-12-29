import type {Viewer} from 'cesium'
import type {Field,LightningFrame} from './weatherRaster'
declare const Cesium:typeof import('cesium')
export type StormPoint={geometry:{coordinates:[number,number]},properties:{
  STORMNAME:string,STORMNUM:number,BASIN:string,TAU:number,MAXWIND:number,ADVDATE:string}}
export type WeatherFrame={wind?:number,cloud?:number,radar?:string,storms?:StormPoint[][],observing?:boolean,retry?:number,
  field?:Field,valid?:number,opacity?:number,lightning?:LightningFrame[]}
export type LayerState=Partial<Record<'wind'|'cloud'|'radar'|'field',string>>
export async function fetchWeather(path:string,signal:AbortSignal){
  const res=await fetch('/api/orbit/weather/'+path,{headers:{'X-Etherion':'web'},signal})
  if(!res.ok)throw Error('Weather '+res.status)
  return res
}

// Bilinear interpolation of GFS eastward and northward 10 m wind components.
function velocity(field:Float32Array,lon:number,lat:number){
  const x=(lon%360+360)%360,y=90-lat
  const i=Math.floor(x),j=Math.min(179,Math.floor(y))
  const a=2*(j*360+i),b=2*(j*360+(i+1)%360)
  const dx=x-i,dy=y-j
  const sample=(k:number)=>(field[a+k]*(1-dx)+field[b+k]*dx)*(1-dy)+
    (field[a+720+k]*(1-dx)+field[b+720+k]*dx)*dy
  return [sample(0),sample(1)]
}

export function animateWind(v:Viewer,canvas:HTMLCanvasElement,field:Float32Array){
  const ctx=canvas.getContext('2d')!
  const C=Cesium.Cartesian3
  const point=new C(),normal=new C(),up=new C(),screen=new Cesium.Cartesian2()

  const particles=Array.from({length:1450},()=>({lon:0,lat:0,x:0,y:0,life:0}))
  let last=0,id=0
  function reset(){
    ctx.clearRect(0,0,canvas.width,canvas.height)
    for(const p of particles)p.life=0
  }
  const off=v.camera.changed.addEventListener(reset)
  function draw(now:number){
    id=requestAnimationFrame(draw)
    if(now-last<33)return
    const dt=Math.min(60,now-last)/33
    last=now
    const w=canvas.clientWidth,h=canvas.clientHeight
    if(!w||!h||!v.scene.globe.show)return
    if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h;reset()}
    ctx.globalCompositeOperation='destination-in'
    ctx.fillStyle='rgba(0,0,0,.92)'
    ctx.fillRect(0,0,w,h)
    ctx.globalCompositeOperation='source-over'
    ctx.lineWidth=1.45
    const paths=[new Path2D(),new Path2D(),new Path2D(),new Path2D()]
    const height=v.camera.positionCartographic.height
    const scale=dt*Math.min(.024,height/520000000)

    for(const p of particles){
      if(p.life--<=0){
        screen.x=Math.random()*w;screen.y=Math.random()*h
        const hit=v.camera.pickEllipsoid(screen,Cesium.Ellipsoid.WGS84,point)
        if(!hit)continue
        const geo=Cesium.Cartographic.fromCartesian(hit)
        p.lon=Cesium.Math.toDegrees(geo.longitude)
        p.lat=Cesium.Math.toDegrees(geo.latitude)
        p.x=screen.x;p.y=screen.y;p.life=25+Math.random()*65
      }
      const [u,n]=velocity(field,p.lon,p.lat)
      p.lon+=scale*u/Math.max(.09,Math.cos(p.lat*Math.PI/180))
      p.lat+=scale*n
      if(Math.abs(p.lat)>89.95){p.life=0;continue}
      C.fromDegrees(p.lon,p.lat,0,Cesium.Ellipsoid.WGS84,point)
      if(C.dot(C.subtract(v.camera.positionWC,point,normal),Cesium.Ellipsoid.WGS84.geodeticSurfaceNormal(point,up))<=0||!Cesium.SceneTransforms.worldToWindowCoordinates(v.scene,point,screen)
          ||screen.x<0||screen.y<0||screen.x>w||screen.y>h){p.life=0;continue}
      const speed=Math.hypot(u,n)
      const path=paths[speed<5?0:speed<10?1:speed<20?2:3]
      path.moveTo(p.x,p.y);path.lineTo(screen.x,screen.y)
      p.x=screen.x;p.y=screen.y
    }
    paths.forEach((path,i)=>{
      ctx.strokeStyle=['#a6d8ff','#56ffe4','#fff275','#ff764e'][i]
      ctx.stroke(path)
    })
  }
  id=requestAnimationFrame(draw)
  return ()=>{cancelAnimationFrame(id);off();reset()}
}
