<script setup lang="ts">
import {symbolCanvas} from './mapSymbols'
import {computed,onMounted,onBeforeUnmount,ref,shallowRef,watch} from 'vue'
import type {Viewer} from 'cesium'
import {contours} from 'd3-contour'
import {type Sensor,type Port,country,laneText,trafficColors,trafficLevels,roadTime} from './orbitRoads'
import {fireArea,fireColor,surfaceTime,type Fire,type Signal,type SurfaceFrame} from './orbitSurface'
declare const Cesium:typeof import('cesium')
const props=defineProps<{viewer:Viewer,frame:SurfaceFrame}>()
const emit=defineEmits<{fly:[point:[number,number],height:number]}>()
const v=props.viewer,C=Cesium.Cartesian3
const canvas=ref<HTMLCanvasElement>()
watch(()=>props.frame.borders,(fires,_,cleanup)=>{
  if(!fires.length)return
  const layer=new Cesium.CustomDataSource('NIFC · WFIGS')
  for(const fire of fires){
    const material=Cesium.Color.fromCssColorString(fire.out?'#aab5bf':'#ff6238')
    for(const ring of fire.rings){
      layer.entities.add({name:fire.name,polyline:{
        positions:ring.map(([x,y])=>C.fromDegrees(x,y)),
        width:3,clampToGround:true,material
      }})
    }
  }
  let closed=false
  function remove(){if(!v.isDestroyed())v.dataSources.remove(layer,true)}
  cleanup(()=>{closed=true;remove()})
  void v.dataSources.add(layer).then(()=>{
    if(closed)remove()
    else v.scene.requestRender()
  })
},{immediate:true})
type Hit={sensor?:Sensor,ports?:Port[],x:number,y:number,fire?:Fire,signal?:Signal,count:number,power:number}
const selected=shallowRef<Hit>()
const hovered=shallowRef<Hit>()
const chosenFire=computed(()=>selected.value?.fire)
const area=computed(()=>chosenFire.value?fireArea(chosenFire.value,props.frame.fires):undefined)
const dimensions=ref({width:0,height:0})
const candidates=shallowRef<Hit[]>([])
const labelWidth=184
const labels=computed(()=>{
  const {width:w,height:h}=dimensions.value
  const boxes:{hit:Hit,fire:Fire,x:number,y:number}[]=[]
  if(selected.value)return boxes
  const limit=Math.max(1,Math.min(10,Math.floor(w*h/135000)))
  const list=props.frame.labels?candidates.value:[]
  for(const hit of list){
    if(!hit.fire||boxes.some(b=>Math.hypot(b.hit.x-hit.x,b.hit.y-hit.y)<125))continue
    for(const dx of [22,-labelWidth-22]){
      const x=Math.round(hit.x+dx),y=Math.round(hit.y-21)
      if(x<6||x+labelWidth>w-6||y<54||y+42>h-(w>840?136:180))continue
      if(boxes.some(b=>Math.abs(b.x-x)<labelWidth+12&&Math.abs(b.y-y)<54||
        hit.x>b.x-8&&hit.x<b.x+labelWidth+8&&Math.abs(b.hit.y-hit.y)<32||
        b.hit.x>x-8&&b.hit.x<x+labelWidth+8&&Math.abs(b.hit.y-hit.y)<32))continue
      boxes.push({hit,fire:hit.fire,x,y})
      break
    }
    if(boxes.length>=limit)break
  }
  return boxes
})
function position(p:Hit,width:number,height:number){
  const {width:w,height:h}=dimensions.value
  const x=p.x+width+28<w?p.x+20:p.x-width-20
  const bottom=h-(w>840?130:175)
  return {left:Math.max(6,Math.min(x,w-width-6))+'px',
    top:Math.max(6,Math.min(p.y-height/2,Math.max(6,bottom-height)))+'px'}
}
function choose(hit?:Hit){
  hovered.value=undefined
  selected.value=hit
}
function trackSelection(near:boolean,w:number,h:number){
  const p=selected.value
  if(!p?.fire)return
  const [x,y]=p.fire
  if(!project(x,y,near,w,h)){choose();return}
  selected.value={...p,x:screen.x,y:screen.y}
}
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
watch(()=>props.frame,frame=>{
  const fire=selected.value?.fire
  if(fire){
    const match=frame.fires.find(f=>f[0]===fire[0]&&f[1]===fire[1]&&f[3]===fire[3])
    choose(match?{...selected.value!,fire:match}:undefined)
  }else choose()
  dirty=true
  v.scene.requestRender()
})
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
const intensity:number[]=[]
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
  const outlines=props.frame.contours
  if(outlines){intensity.length=glow.width*glow.height;intensity.fill(0)}
  for(let i=0;i<d.length;i+=4){
    const a=d[i+3]/255
    if(!a)continue
    const pixel=i/4
    if(!inside((pixel%glow.width+.5)/glow.width,(Math.floor(pixel/glow.width)+.5)/glow.height)){
      d[i+3]=0
      continue
    }
    if(outlines)intensity[pixel]=a
    d[i]=255;d[i+1]=Math.max(28,320*a-55);d[i+2]=20+195*a**7;d[i+3]=185*Math.sqrt(a)
  }
  g.putImageData(pixels,0,0)
  ctx.drawImage(glow,0,0,w,h)
  if(!outlines)return
  ctx.save()
  ctx.scale(w/glow.width,h/glow.height)
  ctx.lineWidth=1.35/scale
  const bands=contours().size([glow.width,glow.height]).thresholds([.25,.5,.75])(intensity)
  for(const band of bands){
    ctx.strokeStyle=band.value===.25?'#ff9654':band.value===.5?'#ffe280':'#fffbe3'
    ctx.beginPath()
    for(const polygon of band.coordinates)for(const ring of polygon){
      ctx.moveTo(ring[0][0],ring[0][1])
      for(let j=1;j<ring.length;j++)ctx.lineTo(ring[j][0],ring[j][1])
      ctx.closePath()
    }
    ctx.stroke()
  }
  ctx.restore()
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
  dimensions.value={width:w,height:h}
  hovered.value=undefined
  trackSelection(near,w,h)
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
  candidates.value=props.frame.labels?[...hits].sort((a,b)=>b.fire![2]-a.fire![2]):[]
  if(props.frame.heat&&hits.length)density(ctx,w,h,hits)
  if(props.frame.points)for(const p of hits){
    const mw=p.fire![2]
    const size=(height>2000000?14:19)+Math.min(7,Math.log1p(mw))
    ctx.drawImage(symbolCanvas('fire',fireColor(mw)),p.x-size/2,p.y-size/2,size,size)
  }
  const roads=new Map<number,Hit>()
  const gap=height>50000?29:height>8000?17:10
  // Sensors arrive in descending severity. Each cell retains its worst reading.
  for(const sensor of props.frame.sensors){
    if(!project(...sensor.point,near,w,h))continue
    const key=Math.floor(screen.x/gap)+65536*Math.floor(screen.y/gap)
    const p=roads.get(key)
    if(p)p.count++
    else roads.set(key,{x:screen.x,y:screen.y,sensor,power:0,count:1})
  }
  for(const p of roads.values()){
    const size=p.count>1?24:20
    ctx.drawImage(symbolCanvas('traffic',trafficColors[p.sensor!.level]),p.x-size/2,p.y-size/2,size,size)
    hits.push(p)
  }
  const crossings:Hit[]=[]
  for(const port of props.frame.ports){
    if(!port.point||!project(...port.point,near,w,h))continue
    const pin=crossings.find(p=>Math.abs(p.x-screen.x)<35&&Math.abs(p.y-screen.y)<26)
    if(pin){pin.ports!.push(port);pin.count++}
    else crossings.push({x:screen.x,y:screen.y,ports:[port],count:1,power:0})
  }
  for(const p of crossings){
    const multi=p.count>1
    const open=p.ports![0].open
    const tone=multi?'#a7d6ff':open?'#71dfad':'#ff6771'
    if(multi){
      ctx.beginPath();ctx.roundRect(p.x-16,p.y-11,32,22,4)
      ctx.fillStyle='#101316';ctx.fill()
      ctx.strokeStyle=tone;ctx.lineWidth=1.5;ctx.stroke()
      ctx.fillStyle=tone;ctx.textAlign='center';ctx.font='bold 11px monospace'
      ctx.drawImage(symbolCanvas('crossing',tone),p.x-16,p.y-9,18,18)
      ctx.fillText(String(p.count),p.x+8,p.y+4,14)
    }else{
      ctx.drawImage(symbolCanvas(open?'openGate':'closedGate',tone),p.x-15,p.y-15,30,30)
    }
    hits.push(p)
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
function nearestHit(event:MouseEvent){
  const box=v.canvas.getBoundingClientRect()
  const x=event.clientX-box.left,y=event.clientY-box.top
  let nearest:Hit|undefined,d=18
  for(const hit of hits){
    const r=Math.hypot(hit.x-x,hit.y-y)
    if(r<d&&(hit.ports||hit.signal||r<10||props.frame.heat)){nearest=hit;d=r}
  }
  return nearest
}
function pick(event:MouseEvent){choose(nearestHit(event))}
function hover(event:MouseEvent){
  if(selected.value||event.buttons)return
  const p=nearestHit(event)
  hovered.value=p?.fire?p:undefined
}
function leave(){
  hovered.value=undefined
}
let detach=()=>{},tiles=()=>{}
onMounted(()=>{
  detach=v.scene.postRender.addEventListener(draw)
  tiles=v.scene.globe.tileLoadProgressEvent.addEventListener((n:number)=>{
    if(!n&&v.camera.positionCartographic.height<80000){terrain=true;v.scene.requestRender()}
  })
  v.canvas.addEventListener('click',pick)
  v.canvas.addEventListener('pointermove',hover)
  v.canvas.addEventListener('pointerleave',leave)
  v.scene.requestRender()
})
onBeforeUnmount(()=>{
  detach();tiles()
  if(!v.isDestroyed()){
    v.canvas.removeEventListener('click',pick)
    v.canvas.removeEventListener('pointermove',hover)
    v.canvas.removeEventListener('pointerleave',leave)
  }
})
const confidence:Record<string,string>={high:'высокая',nominal:'обычная',low:'низкая'}
</script>
<template>
  <canvas ref="canvas" class="surface" aria-hidden="true"/>
  <button v-for="b in labels" :key="b.fire.join('/')" class="tag"
    :class="{west:b.x<b.hit.x}"
    :style="{left:b.x+'px',top:b.y+'px',width:labelWidth+'px','--tone':fireColor(b.fire[2])}"
    @click="choose(b.hit)">
    <strong>{{b.hit.count>1?'Макс. ':''}}{{b.fire[2]}} МВт</strong>
    <span>{{b.hit.count>1?'Замеров '+b.hit.count:'Термоточка'}} · {{surfaceTime(b.fire[3]).slice(6,11)}} UTC</span>
  </button>
  <div v-if="hovered?.fire&&!selected" class="tip" :style="position(hovered,218,98)">
    <strong>{{hovered.fire[2]}} МВт · VIIRS</strong>
    <span>{{surfaceTime(hovered.fire[3])}}</span>
    <span>Достоверность · {{confidence[hovered.fire[4]]||hovered.fire[4]}}</span>
    <span v-if="hovered.count>1">Максимум из {{hovered.count}} замеров</span>
  </div>
  <i v-if="selected?.fire" class="pin" :style="{left:selected.x+'px',top:selected.y+'px'}"/>
  <div v-if="selected" class="info" :style="selected.fire?position(selected,266,255):undefined" :class="{details:selected.fire||selected.ports||selected.sensor}">
    <button class="close" aria-label="Закрыть сведения" @click="selected=undefined">×</button>
    <template v-if="selected.fire">
      <strong>Термоточка · {{selected.fire[2]}} МВт</strong>
      <span>NASA FIRMS · VIIRS NOAA-20</span>
      <span>{{surfaceTime(selected.fire[3])}}</span>

      <span>Достоверность · {{confidence[selected.fire[4]]||selected.fire[4]}}</span>
      <section v-if="area">
        <b>В радиусе 5 км</b>
        <span>Замеров · {{area.count}}　Пик · {{area.peak}} МВт</span>
        <span>Последний · {{surfaceTime(area.latest)}}</span>
      </section>
      <button @click="emit('fly',[selected.fire[0],selected.fire[1]],18000)">Приблизить термоточку ↗</button>
    </template>
    <template v-else-if="selected.sensor">
      <strong :style="{color:trafficColors[selected.sensor.level]}">{{trafficLevels[selected.sensor.level]}} · Мадрид</strong>
      <span>{{selected.sensor.name}}</span>
      <span v-if="selected.count>1">Худший уровень из {{selected.count}} замеров</span>
      <span v-if="selected.sensor.flow!=null">Поток · {{selected.sensor.flow}} авт./ч</span>
      <span>Датчик {{selected.sensor.id}} · {{roadTime(frame.measured)}}</span>
      <button @click="emit('fly',selected.sensor.point,2200)">Приблизить участок ↗</button>
    </template>
    <template v-else-if="selected.ports">
      <strong>Въезд в США · CBP</strong>
      <section v-for="port in selected.ports" :key="port.id">
        <b :style="{color:port.open?'#71dfad':'#ff6771'}">{{port.open?'Открыт':'Закрыт'}} · {{country(port)}}</b>
        <span>{{port.name}}</span>
        <span>{{port.report}} местн.</span>
        <span v-if="port.hours">Режим · {{port.hours}}</span>
        <span v-if="port.cars">Легковые · {{laneText(port.cars)}}</span>
        <span v-if="port.trucks">Грузовые · {{laneText(port.trucks)}}</span>
        <button @click="emit('fly',port.point!,6000)">Приблизить КПП ↗</button>
      </section>
      <a href="https://bwt.cbp.gov/" target="_blank" rel="noopener noreferrer">Проверить у CBP ↗</a>
    </template>
    <template v-else-if="selected.signal">
      <strong>Светофоры · {{selected.count}}</strong>
      <span>Фазы сигнала неизвестны</span>
      <a v-if="selected.count===1" :href="'https://www.openstreetmap.org/node/'+selected.signal[2]" target="_blank" rel="noopener noreferrer">Узел OpenStreetMap ↗</a>
      <button @click="emit('fly',[selected.signal[0],selected.signal[1]],750)">Приблизить перекрёсток ↗</button>
    </template>
    <span v-if="selected.fire||selected.signal">{{(selected.fire||selected.signal)?.[1].toFixed(5)}}° / {{(selected.fire||selected.signal)?.[0].toFixed(5)}}°</span>
  </div>
  <div class="credit" v-if="frame.fires.length||frame.signals.length||frame.sensors.length||frame.ports.length">{{frame.sensors.length?'Ayuntamiento de Madrid · ':''}}{{frame.ports.length?'CBP / FEMA · ':''}}{{frame.fires.length?'NASA FIRMS · VIIRS ':''}}{{frame.signals.length?'© OpenStreetMap contributors':''}}</div>
</template>
<style scoped>
.surface{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}
.info,.credit{position:absolute;background:#0d1013eb;color:#ddd;font:11px var(--mono);left:14px}
.info{top:68px;border:1px solid #494949;padding:14px 36px 14px 14px;display:grid;gap:8px;z-index:2;border-radius:4px}
.info button,a,strong{color:var(--accent);text-align:left}
.close{position:absolute;right:9px;top:6px;font-size:19px}
.tag,.tip,.details{position:absolute;background:#0c0e10f2;border:1px solid #ffffff3d;border-radius:4px;font:11px var(--mono);color:#e2e2e2;text-align:left;box-shadow:0 3px 12px #0006;box-sizing:border-box}
.tag{height:42px;padding:4px 8px;display:grid;align-content:center;gap:3px;border-left:3px solid var(--tone);z-index:1}
.tag strong{color:#fff;font-size:12px}
.tag span{color:#ccc;font-size:10px;white-space:nowrap}
.tag:before,.tag:after{content:'';position:absolute;top:50%;background:var(--tone)}
.tag:before{width:24px;height:1px;left:-24px}
.tag:after{width:6px;height:6px;border-radius:50%;left:-28px;transform:translateY(-50%);box-shadow:0 0 0 2px #111}
.tag.west{border-left:1px solid #ffffff3d;border-right:3px solid var(--tone)}
.tag.west:before{left:auto;right:-24px}
.tag.west:after{left:auto;right:-28px}
.tag:hover,.tag:focus-visible{border-color:var(--accent)}
.tip{width:218px;z-index:2;display:grid;padding:10px;gap:5px;pointer-events:none}
.tip strong,.details strong{color:#ffb85b;font-size:13px}
.pin{position:absolute;border:2px solid #fff300;width:20px;height:20px;transform:translate(-50%,-50%);box-shadow:0 0 0 2px #0007;border-radius:50%;pointer-events:none}
.details{width:min(266px,100% - 12px);max-height:calc(100% - 80px);overflow:auto;padding:14px;border-top:2px solid #ff903d}
.details section{border-block:1px solid #ffffff29;display:grid;gap:6px;padding:10px 0}
.details section b{color:#fff}
.credit{bottom:59px;font-size:10px;pointer-events:none}
</style>
