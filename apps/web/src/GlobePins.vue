<script lang="ts">
declare const Cesium:typeof import('cesium')
</script>
<script setup lang="ts" generic="T extends {id:string,name:string,point:[number,number]}">
import {computed,shallowRef,watch,onBeforeUnmount} from 'vue'
import type {Viewer} from 'cesium'
const selected=defineModel<string>('selected',{required:true})
type Box={x:number,y:number}
const emit=defineEmits<{reserve:[boxes:Box[]]}>()
const props=defineProps<{viewer:Viewer,rows:T[],labels:boolean,blocked?:Box[],info:(item:T)=>{color:string,text:string},square?:(item:T)=>boolean}>()
const v=props.viewer,C=Cesium.Cartesian3
type Hit={x:number,y:number,item:T}
const view=shallowRef({w:0,h:0,hits:[] as Hit[]})
const matrix=new Cesium.Matrix4()
let dirty=true
let points:{item:T,p:import('cesium').Cartesian3}[]=[]
watch(()=>props.rows,rows=>{
  view.value={...view.value,hits:[]}
  points=rows.map(item=>({item,p:C.fromDegrees(...item.point,20)}))
  dirty=true
  v.scene.requestRender()
},{immediate:true})
const eye=new C(),ray=new C(),pixel=new Cesium.Cartesian2()
const off=v.scene.postRender.addEventListener(()=>{
  const w=v.canvas.clientWidth,h=v.canvas.clientHeight
  if(!dirty&&w===view.value.w&&h===view.value.h&&Cesium.Matrix4.equals(matrix,v.camera.viewMatrix))return
  Cesium.Matrix4.clone(v.camera.viewMatrix,matrix)
  dirty=false
  const hits:Hit[]=[]
  for(const {item,p} of points){
    if(C.dot(p,C.subtract(v.camera.positionWC,p,eye))<=0||C.dot(v.camera.directionWC,C.subtract(p,v.camera.positionWC,ray))<=0)continue
    if(!Cesium.SceneTransforms.worldToWindowCoordinates(v.scene,p,pixel))continue
    if(pixel.x>=0&&pixel.y>=0&&pixel.x<w&&pixel.y<h)hits.push({item,x:Math.round(pixel.x),y:Math.round(pixel.y)})
  }
  view.value={w,h,hits}
})
onBeforeUnmount(off)
const hovered=shallowRef('')
const focus=computed(()=>view.value.hits.find(p=>p.item.id===selected.value))
const tags=computed(()=>{
  const {w,h,hits}=view.value
  const width=166,boxes:{x:number,y:number,west:boolean,hit:Hit}[]=[]
  if(!props.labels||focus.value)return boxes
  const ordered=[...hits].sort((a,b)=>Number(b.item.id===hovered.value)-Number(a.item.id===hovered.value))
  for(const hit of ordered){
    const y=hit.y-24
    if(y<48||y+48>h-125)continue
    for(const west of [hit.x<w/2,hit.x>=w/2]){
      const x=hit.x+(west?-width-20:20)
      if(x<5||x+width>w-5)continue
      const collides=(b:Box)=>Math.abs(x-b.x)<width+8&&Math.abs(y-b.y)<55
      if(boxes.some(collides)||props.blocked?.some(collides))continue
      if(hit.item.id!==hovered.value&&hits.some(p=>p!==hit&&p.x>x-9&&p.x<x+width+9&&Math.abs(p.y-hit.y)<33))continue
      boxes.push({x,y,west,hit})
      break
    }
    if(boxes.length>=Math.min(12,Math.max(1,Math.floor(w*h/90000))))break
  }
  return boxes
})
watch(tags,boxes=>emit('reserve',boxes.map(({x,y})=>({x,y}))))
onBeforeUnmount(()=>emit('reserve',[]))

function pos(x:number,y:number,s:T){return {left:x+'px',top:y+'px','--tone':props.info(s).color}}
function card(hit:Hit){
  const {w,h}=view.value
  return pos(Math.max(4,Math.min(w-274,hit.x+294<w?hit.x+20:hit.x-290)),
    Math.max(8,Math.min(h-380,hit.y-105)),hit.item)
}
function select(item:T){selected.value=selected.value===item.id?'':item.id}
</script>
<template>
  <div class="air-overlay">
    <button v-for="p in view.hits" :key="p.item.id" :style="pos(p.x,p.y,p.item)" class="dot"
      :class="{monitor:square?.(p.item),active:focus===p}"
      :aria-label="p.item.name+' · '+info(p.item).text" @pointerenter="hovered=p.item.id" @click="select(p.item)"/>
    <button v-for="b in tags" :key="'tag'+b.hit.item.id" class="tag" :class="{west:b.west}"
      :style="pos(b.x,b.y,b.hit.item)" @click="select(b.hit.item)">
      <b>{{b.hit.item.name}}</b>
      <span>{{info(b.hit.item).text}}</span>
    </button>
    <div v-if="focus" class="info" :style="card(focus)" @wheel.stop>
      <button class="close" aria-label="Закрыть карточку" @click="selected=''">×</button>
      <b>{{focus.item.name}}</b>
      <slot :item="focus.item"/>
    </div>
  </div>
</template>
<style scoped>
.air-overlay{position:absolute;inset:0;pointer-events:none;overflow:hidden}
.dot,.tag,.info{position:absolute;pointer-events:auto;color:#fff;box-shadow:0 3px 12px #0008}
.dot{width:13px;height:13px;transform:translate(-50%,-50%);border-radius:50%;border:2px solid #101316;background:var(--tone);cursor:pointer;padding:0}
.dot.monitor{border-radius:2px}
.dot.active,.dot:hover{box-shadow:0 0 0 3px white;z-index:2}
.tag,.info{background:#0b0f12f5;border:1px solid #ffffff3d;border-left:3px solid var(--tone);border-radius:5px;text-align:left;display:grid;gap:4px;padding:6px 9px;font:12px var(--body);z-index:1}
.tag{width:166px;height:48px;cursor:pointer;align-content:center;grid-template-columns:minmax(0,1fr)}
.tag>*{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.tag:before{content:'';position:absolute;top:50%;right:100%;height:1px;width:18px;background:var(--tone)}
.west{border-left:1px solid #ffffff3d;border-right:3px solid var(--tone)}
.west:before{right:auto;left:100%}
.tag span{font:11px var(--mono)}
.tag span{color:var(--tone)}
.tag:hover{border-color:var(--tone)}
.info{z-index:3;max-height:calc(100% - 24px);width:min(270px,100% - 8px);padding:13px;overflow:auto;overscroll-behavior:contain}
.info b{padding-right:20px;overflow-wrap:anywhere}
.close{position:absolute;right:9px;top:6px;font-size:20px}
</style>
