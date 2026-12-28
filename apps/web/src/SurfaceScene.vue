<script setup lang="ts">
import {onMounted,onBeforeUnmount,ref,watch} from 'vue'
import type {Viewer} from 'cesium'
import {fireColor,surfaceTime,type Fire,type Signal,type SurfaceFrame} from './orbitSurface'
declare const Cesium:typeof import('cesium')
const props=defineProps<{viewer:Viewer,frame:SurfaceFrame}>()
const emit=defineEmits<{fly:[point:[number,number],height:number]}>()
const v=props.viewer,C=Cesium.Cartesian3
const canvas=ref<HTMLCanvasElement>()
type Hit={x:number,y:number,fire?:Fire,signal?:Signal,count:number,power:number}
const selected=ref<Hit>()
let hits:Hit[]=[]
let bins=new Map<number,Fire[]>()
let dirty=true,last=0,terrain=false
const previous=new Cesium.Matrix4()
watch(()=>props.frame.fires,rows=>{
  // One-degree cells keep far views cheap. FIRMS rows arrive strongest first.
  bins=new Map()
  for(const f of rows){
    const key=Math.floor(f[0]+180)+Math.floor(f[1]+90)*361
    const list=bins.get(key)
    if(list)list.push(f)
    else bins.set(key,[f])
  }
},{immediate:true})
watch(()=>props.frame,()=>{selected.value=undefined;dirty=true;v.scene.requestRender()})
const glow=document.createElement('canvas')
const brush=document.createElement('canvas')
brush.width=brush.height=64
const paint=brush.getContext('2d')!
const gradient=paint.createRadialGradient(32,32,0,32,32,32)
gradient.addColorStop(0,'#fff');gradient.addColorStop(.4,'#ffffff60');gradient.addColorStop(1,'#ffffff00')
paint.fillStyle=gradient
paint.fillRect(0,0,64,64)
// Interpolate unnormalised eye rays in ellipsoid space. Discard glow outside the horizon.
function globeMask(w:number,h:number){
  const ellipsoid=v.scene.globe.ellipsoid
  const eye=ellipsoid.transformPositionToScaledSpace(v.camera.positionWC)
  const c=C.magnitudeSquared(eye)-1
  function ray(x:number,y:number){
    const vector=v.camera.getPickRay(new Cesium.Cartesian2(x,y))!.direction
    return ellipsoid.transformPositionToScaledSpace(C.divideByScalar(vector,C.dot(vector,v.camera.directionWC),vector))
  }
  const start=ray(0,0),dx=C.subtract(ray(w,0),start,new C()),dy=C.subtract(ray(0,h),start,new C())
  return (u:number,t:number)=>{
    const x=start.x+dx.x*u+dy.x*t,y=start.y+dx.y*u+dy.y*t,z=start.z+dx.z*u+dy.z*t
    const dot=eye.x*x+eye.y*y+eye.z*z
    return dot<0&&dot*dot>=c*(x*x+y*y+z*z)
  }
}
function density(ctx:CanvasRenderingContext2D,w:number,h:number,spots:Hit[]){
  const scale=Math.max(2,Math.ceil(w/1000))
  glow.width=Math.ceil(w/scale);glow.height=Math.ceil(h/scale)
  const g=glow.getContext('2d',{willReadFrequently:true})!
  for(const spot of spots){
    const strength=Math.log1p(spot.power+spot.count)
    const radius=(9+strength*1.65)/scale
    g.globalAlpha=Math.min(.85,.09+strength*.08)
    g.drawImage(brush,spot.x/scale-radius,spot.y/scale-radius,2*radius,2*radius)
  }
  g.globalAlpha=1
  const pixels=g.getImageData(0,0,glow.width,glow.height),d=pixels.data
  const inside=globeMask(w,h)
  for(let i=0;i<d.length;i+=4){
    const a=d[i+3]/255
    if(!a)continue
    const pixel=i/4
    if(!inside((pixel%glow.width+.5)/glow.width,(Math.floor(pixel/glow.width)+.5)/glow.height)){
      d[i+3]=0
      continue
    }
    d[i]=255;d[i+1]=Math.max(28,320*a-55);d[i+2]=20+195*a**7;d[i+3]=185*Math.sqrt(a)
  }
  g.putImageData(pixels,0,0)
  ctx.drawImage(glow,0,0,w,h)
}

const pos=new C(),delta=new C(),screen=new Cesium.Cartesian2(),site=new Cesium.Cartographic()
function project(x:number,y:number,near:boolean,w:number,h:number){
  Cesium.Cartographic.fromDegrees(x,y,0,site)
  site.height=near?(v.scene.globe.getHeight(site)??0)+4:0
  C.fromRadians(site.longitude,site.latitude,site.height,undefined,pos)
  C.subtract(v.camera.positionWC,pos,delta)
  if(C.dot(pos,delta)<=0||C.dot(v.camera.directionWC,delta)>=0)return false
  return Cesium.SceneTransforms.worldToWindowCoordinates(v.scene,pos,screen)&&
    screen.x>=0&&screen.y>=0&&screen.x<=w&&screen.y<=h
}
function draw(){
  const el=canvas.value
  if(!el)return
  const w=v.canvas.clientWidth,h=v.canvas.clientHeight,t=performance.now()
  if(!w||!h)return
  const height=v.camera.positionCartographic.height,near=height<80000
  if(!dirty&&!terrain&&el.width===w&&el.height===h&&Cesium.Matrix4.equals(previous,v.camera.viewMatrix))return
  if(t-last<140){v.scene.requestRender();return}
  last=t;dirty=terrain=false
  Cesium.Matrix4.clone(v.camera.viewMatrix,previous)
  if(el.width!==w||el.height!==h){el.width=w;el.height=h}
  const ctx=el.getContext('2d')!
  ctx.clearRect(0,0,w,h)
  const grid=new Map<number,Hit>(),cell=height>2000000?12:height>80000?8:5
  const rect=v.camera.computeViewRectangle()
  const deg=Cesium.Math.toDegrees
  const west=rect?deg(rect.west):-180,east=rect?deg(rect.east):180
  const north=rect?deg(rect.north):90,south=rect?deg(rect.south):-90
  for(const [key,rows] of bins){
    const x=key%361-180,y=Math.floor(key/361)-90
    if(y+1<south||y>north||(west<=east?(x+1<west||x>east):(x+1<west&&x>east)))continue
    const coarse=height>8500000
    for(const f of coarse?[rows[0]]:rows){
      if(!project(f[0],f[1],near,w,h))continue
      const k=Math.floor(screen.x/cell)+65536*Math.floor(screen.y/cell)
      let hit=grid.get(k)
      if(!hit){
        hit={x:screen.x,y:screen.y,count:0,fire:f,power:0}
        grid.set(k,hit)
      }
      if(hit.fire![2]<f[2]){hit.fire=f;hit.x=screen.x;hit.y=screen.y}
      hit.count+=coarse?rows.length:1
      hit.power+=coarse?rows.reduce((sum,r)=>sum+r[2],0):f[2]
    }
  }
  hits=[...grid.values()]
  if(props.frame.heat&&hits.length)density(ctx,w,h,hits)
  if(props.frame.points)for(const p of hits){
    const mw=p.fire![2]
    ctx.beginPath();ctx.arc(p.x,p.y,(height>2000000?1.6:2.4)+Math.min(4,Math.log1p(mw)*.5),0,Math.PI*2)
    ctx.fillStyle=fireColor(mw);ctx.fill()
    ctx.strokeStyle='#210d07';ctx.lineWidth=1;ctx.stroke()
  }
  const groups:Hit[]=[]
  const size=height>40000?55:36
  for(const s of props.frame.signals){
    if(!project(s[0],s[1],near,w,h))continue
    const p=groups.find(g=>Math.abs(g.x-screen.x)<size&&Math.abs(g.y-screen.y)<27)
    if(p)p.count++
    else groups.push({x:screen.x,y:screen.y,count:1,signal:s,power:0})
  }
  for(const p of groups){
    const width=p.count>1?34:13
    ctx.beginPath();ctx.roundRect(p.x-width/2,p.y-12,width,24,5)
    ctx.fillStyle='#0c161b';ctx.fill();ctx.strokeStyle='#8de4d1';ctx.stroke()
    if(p.count>1){
      ctx.font='bold 11px monospace';ctx.textAlign='center';ctx.fillStyle='#afffeb';ctx.fillText(String(p.count),p.x,p.y+4)
    }else{
      for(const [i,color] of ['#ff6862','#ffd05a','#5ee3a1'].entries()){
        ctx.fillStyle=color;ctx.beginPath();ctx.arc(p.x,p.y+(i-1)*7,2.6,0,Math.PI*2);ctx.fill()
      }
    }
    hits.push(p)
  }
}
function pick(event:MouseEvent){
  const box=v.canvas.getBoundingClientRect()
  const x=event.clientX-box.left,y=event.clientY-box.top
  let nearest:Hit|undefined,d=18
  for(const hit of hits){
    const r=Math.hypot(hit.x-x,hit.y-y)
    if(r<d&&(hit.signal||r<10||props.frame.heat)){nearest=hit;d=r}
  }
  selected.value=nearest
}
let detach=()=>{},tiles=()=>{}
onMounted(()=>{
  detach=v.scene.postRender.addEventListener(draw)
  tiles=v.scene.globe.tileLoadProgressEvent.addEventListener((n:number)=>{
    if(!n&&v.camera.positionCartographic.height<80000){terrain=true;v.scene.requestRender()}
  })
  v.canvas.addEventListener('click',pick)
  v.scene.requestRender()
})
onBeforeUnmount(()=>{
  detach();tiles()
  if(!v.isDestroyed())v.canvas.removeEventListener('click',pick)
})
const confidence:Record<string,string>={high:'высокая',nominal:'обычная',low:'низкая'}
</script>
<template>
  <canvas ref="canvas" class="surface" aria-hidden="true"/>
  <div v-if="selected" class="info">
    <button class="close" aria-label="Закрыть сведения" @click="selected=undefined">×</button>
    <template v-if="selected.fire">
      <strong>VIIRS · {{selected.fire[2]}} МВт</strong>
      <span>{{surfaceTime(selected.fire[3])}}</span>
      <span v-if="selected.count>1">В группе {{selected.count}} · показан максимум</span>
      <span>Достоверность · {{confidence[selected.fire[4]]||selected.fire[4]}}</span>
      <button @click="emit('fly',[selected.fire[0],selected.fire[1]],18000)">Приблизить термоточку ↗</button>
    </template>
    <template v-else-if="selected.signal">
      <strong>Светофоры · {{selected.count}}</strong>
      <span>Фазы сигнала неизвестны</span>
      <a v-if="selected.count===1" :href="'https://www.openstreetmap.org/node/'+selected.signal[2]" target="_blank" rel="noopener noreferrer">Узел OpenStreetMap ↗</a>
      <button @click="emit('fly',[selected.signal[0],selected.signal[1]],750)">Приблизить перекрёсток ↗</button>
    </template>
    <span>{{(selected.fire||selected.signal)?.[1].toFixed(5)}}° / {{(selected.fire||selected.signal)?.[0].toFixed(5)}}°</span>
  </div>
  <div class="credit" v-if="frame.fires.length||frame.signals.length">{{frame.fires.length?'NASA FIRMS · VIIRS ':''}}{{frame.signals.length?'© OpenStreetMap contributors':''}}</div>
</template>
<style scoped>
.surface{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}
.info,.credit{position:absolute;background:#0d1013eb;color:#ddd;font:11px var(--mono);left:14px}
.info{top:68px;border:1px solid #494949;padding:14px 36px 14px 14px;display:grid;gap:8px;z-index:2;border-radius:4px}
.info button,a,strong{color:var(--accent);text-align:left}
.close{position:absolute;right:9px;top:6px;font-size:19px}
.credit{bottom:59px;font-size:10px;pointer-events:none}
</style>
