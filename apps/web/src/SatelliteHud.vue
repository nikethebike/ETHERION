<script setup lang="ts">
import {computed,onBeforeUnmount,shallowRef} from 'vue'
import type {Viewer} from 'cesium'
import type {Target} from './orbit'
declare const Cesium:typeof import('cesium')

const props=defineProps<{viewer:Viewer,target:Target,zoom:number,displacement?:()=>number}>()
const v=props.viewer,C=Cesium.Cartesian3
const degrees=Cesium.Math.toDegrees
const bearing=(angle:number)=>(angle+360)%360
const km=(m:number)=>(m/1000).toLocaleString('ru-RU',{maximumFractionDigits:1})+' км'
function sample(){
  const {positionWC:position,directionWC:direction,upWC:up,frustum}=v.camera
  const globe=Cesium.Ellipsoid.WGS84
  // Near nadir use screen up, since the viewing ray has no stable azimuth.
  const enu=Cesium.Transforms.eastNorthUpToFixedFrame(position)
  const inverse=Cesium.Matrix4.inverseTransformation(enu,new Cesium.Matrix4())
  const local=Cesium.Matrix4.multiplyByPointAsVector(inverse,direction,new C())
  if(Math.abs(local.z)>.9999)Cesium.Matrix4.multiplyByPointAsVector(inverse,up,local)
  const heading=bearing(degrees(Math.atan2(local.x,local.y)))
  const tilt=degrees(C.angleBetween(C.negate(position,new C()),direction))
  const ray=new Cesium.Ray(position,direction)
  const hit=Cesium.IntersectionTests.rayEllipsoid(ray,globe)
  const center=hit&&globe.cartesianToCartographic(Cesium.Ray.getPoint(ray,hit.start))
  const fov=frustum instanceof Cesium.PerspectiveFrustum?frustum.fovy:undefined
  const offset=props.displacement?.()??0
  return {offset:offset<1?'':offset<1000?Math.round(offset)+' м':km(offset),heading,tilt:tilt.toFixed(1)+'°',fov:fov?degrees(fov).toFixed(1)+'°':'—',
    height:km(v.camera.positionCartographic.height),range:hit?km(hit.start):'—',
    coords:center?degrees(center.latitude).toFixed(3)+'° / '+degrees(center.longitude).toFixed(3)+'°':'Вне Земли'}
}
const data=shallowRef(sample())
let last=0
const detach=v.scene.postRender.addEventListener(()=>{
  const now=performance.now()
  if(now-last<200)return
  last=now
  data.value=sample()
})
onBeforeUnmount(detach)
const ticks=computed(()=>{
  const heading=data.value.heading
  return Array.from({length:25},(_,i)=>{
    const angle=Math.floor(heading/5)*5+(i-12)*5
    const n=bearing(angle)
    return {x:(angle-heading)*3.2,label:n%90===0?['С','В','Ю','З'][n/90]:String(n).padStart(3,'0'),major:n%15===0}
  })
})
</script>
<template>
  <div class="sat-hud" aria-label="Телеметрия спутника">
    <i v-for="corner in ['tl','tr','bl','br']" :key="corner" class="corner" :class="corner"/>
    <div class="compass" title="Азимут камеры относительно севера">
      <svg viewBox="-180 0 360 34" aria-hidden="true">
        <g v-for="tick in ticks" :key="tick.label" :transform="'translate('+tick.x+',0)'">
          <path :d="tick.major?'M0 16V26':'M0 20V25'" stroke="currentColor"/>
          <text v-if="tick.major" y="11" fill="currentColor" text-anchor="middle">{{tick.label}}</text>
        </g>
        <path d="M-5 33L0 25L5 33Z" fill="var(--accent)"/>
      </svg>
      <b>{{String(bearing(Math.round(data.heading))).padStart(3,'0')}}°</b>
    </div>
    <svg class="reticle" viewBox="-100 -100 200 200" fill="none" stroke="currentColor" aria-hidden="true">
      <circle r="63" stroke-dasharray="1 5.597" opacity=".55" stroke-width="3"/>
      <g v-for="i in 4" :key="i" :transform="'rotate('+i*90+')'">
        <path d="M0 -93V-73 M-5 -80H5 M-12 -48H-48V-12" opacity=".68"/>
        <path d="M-48 -36V-48H-36 M0 -22V-9" stroke="var(--accent)" stroke-width="2"/>
      </g>
      <circle r="3" stroke="var(--accent)"/>
    </svg>
    <div v-if="data.offset" class="offset">ОТ СПУТНИКА · {{data.offset}}</div>
    <div class="rail left">
      <small>ВЫСОТА КАМЕРЫ</small><strong>{{data.height}}</strong>
      <small>СКОРОСТЬ СПУТНИКА</small><strong>{{target.telemetry?.['Скорость']||'—'}}</strong>
      <small class="extra">NORAD</small><strong class="extra">{{target.identity?.NORAD||target.id.slice(1)}}</strong>
    </div>
    <div class="rail right">
      <small>ОТ НАДИРА</small><strong>{{data.tilt}}</strong>
      <small title="Вертикальный угол поля зрения">ПОЛЕ ЗРЕНИЯ</small><strong>{{data.fov}}</strong>
      <small class="extra">УВЕЛИЧЕНИЕ</small><strong class="extra">{{zoom.toFixed(1)}}×</strong>
    </div>
    <div class="ground" title="Пересечение центрального луча с эллипсоидом WGS84">
      <small>ЦЕНТР КАДРА</small><b>{{data.coords}}</b>
      <small>ДО ЗЕМЛИ</small><b>{{data.range}}</b>
    </div>
  </div>
</template>
<style scoped>
.sat-hud{position:absolute;inset:0;pointer-events:none;color:#f2f8fa;font:600 11px/1.35 var(--mono);text-shadow:0 1px 3px #000,0 0 5px #000;--edge:clamp(16px,3cqw,60px);--rim:clamp(64px,11cqh,130px)}
.sat-hud svg,.corner{filter:drop-shadow(0 1px 2px #000)}
.corner{position:absolute;width:26px;height:26px;border:solid var(--accent);border-width:2px 0 0 2px;opacity:.85}
.tl,.tr{top:var(--rim)}.bl,.br{bottom:var(--rim)}.tl,.bl{left:var(--edge)}.tr,.br{right:var(--edge)}
.tr{transform:scaleX(-1)}.bl{transform:scaleY(-1)}.br{transform:scale(-1)}
.compass,.reticle,.ground{position:absolute;left:50%;transform:translateX(-50%)}
.compass{top:clamp(122px,16cqh,190px);text-align:center;width:min(36cqw,360px)}
.compass svg{display:block;width:100%;mask-image:linear-gradient(90deg,transparent,#000 12% 88%,transparent)}
.compass b{font-size:14px;color:var(--accent)}
.reticle{top:50%;transform:translate(-50%,-50%);width:clamp(105px,21cqmin,230px)}
.offset{position:absolute;left:50%;top:calc(50% + clamp(58px,11cqmin,120px));transform:translateX(-50%);white-space:nowrap;background:#090909c9;border-left:2px solid var(--accent);padding:3px 7px;font-size:10px}
.rail{position:absolute;top:50%;transform:translateY(-50%);padding:4px 14px}
.rail:before{content:'';position:absolute;top:0;bottom:0;width:8px;background:repeating-linear-gradient(#ffffffaa 0 1px,transparent 1px 9px);border-block:2px solid var(--accent);filter:drop-shadow(0 1px 2px black)}
.left,.left:before{left:0}.right,.right:before{right:0}.left{left:var(--edge)}.right{right:var(--edge);text-align:right}
small{font:600 10px var(--mono);letter-spacing:.13em;color:var(--accent)}
strong{display:block;font-size:clamp(12px,1.3cqw,19px);margin-top:3px}
strong+small{display:block;margin-top:18px}
.ground{bottom:max(116px,15cqh);display:flex;align-items:center;gap:10px;white-space:nowrap;background:#080b0f99;padding:6px 12px;border-inline:2px solid var(--accent)}
.ground b{font-size:12px}.ground small:nth-child(3){margin-left:10px}
@container(max-width:700px) or (max-height:560px){
  .compass,.corner,.extra{display:none}
  .ground{bottom:76px;display:grid;grid-template-columns:auto auto;gap:2px 8px}
  .ground small:nth-child(3){margin:0}
  .rail{padding:0 10px}.rail:before{width:4px}small{font-size:9px}strong{font-size:11px}
}
@container(max-height:440px){.offset{top:calc(50% + 40px)}.ground{display:none}.reticle{width:80px}}
@container(max-width:340px) or (max-height:300px){.rail{display:none}}
</style>
