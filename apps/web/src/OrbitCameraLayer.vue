<script setup lang="ts" generic="T extends {id:string,name:string,point:[number,number]}">
import {symbolUrl} from './mapSymbols'
import {onMounted,onBeforeUnmount,shallowRef,watch} from 'vue'
import type {Viewer} from 'cesium'
const {Cesium}=globalThis as typeof globalThis & {Cesium:typeof import('cesium')}
const props=defineProps<{viewer:Viewer,stations:T[],active:string[],radio?:boolean}>()
const emit=defineEmits<{pick:[camera:T],cluster:[camera:T,height:number]}>()
type Pin={x:number,y:number,station:T,count:number,next:number,members:T[]}
const priority=shallowRef('')
const pins=shallowRef<Pin[]>([])
const sizePx=shallowRef({width:0,height:0})
const v=props.viewer,C=Cesium.Cartesian3
let projected:{station:T,p:import('cesium').Cartesian3}[]=[]
let detach=()=>{}
let dirty=true
let last=0
let width=0,heightPx=0
const previous=new Cesium.Matrix4()
watch(()=>props.stations,items=>{
  projected=items.map(station=>({station,p:C.fromDegrees(...station.point,15)}))
  dirty=true
  v.scene.requestRender()
},{immediate:true})
function draw(){
  const time=performance.now()
  if(!dirty&&width===v.canvas.clientWidth&&heightPx===v.canvas.clientHeight&&Cesium.Matrix4.equals(previous,v.camera.viewMatrix))return
  if(!dirty&&time-last<80){v.scene.requestRender();return}
  last=time
  dirty=false
  Cesium.Matrix4.clone(v.camera.viewMatrix,previous)
  const height=v.camera.positionCartographic.height
  const size=height>2000000?150:height>150000?62:height>15000?36:24
  const bins=new Map<string,Pin>()
  const screen=new Cesium.Cartesian2(),eye=new C(),sight=new C()
  const w=v.canvas.clientWidth,h=v.canvas.clientHeight
  width=w
  heightPx=h
  if(w!==sizePx.value.width||h!==sizePx.value.height)sizePx.value={width:w,height:h}
  for(const {station,p} of projected){
    if(C.dot(p,C.subtract(v.camera.positionWC,p,eye))<=0||
      C.dot(v.camera.directionWC,C.subtract(p,v.camera.positionWC,sight))<=0)continue
    if(!Cesium.SceneTransforms.worldToWindowCoordinates(v.scene,p,screen))continue
    const {x,y}=screen
    if(x<0||y<0||x>w||y>h)continue
    const key=Math.floor(x/(props.radio?55:size))+'/'+Math.floor(y/(props.radio?55:size))
    const group=bins.get(key)
    if(group){
      group.count++
      group.members.push(station)
      group.x+=(x-group.x)/group.count
      group.y+=(y-group.y)/group.count
    }else bins.set(key,{station,x,y,count:1,next:Math.max(800,height*.18),members:[station]})
  }
  pins.value=[...bins.values()]
}
onMounted(()=>{
  detach=v.scene.postRender.addEventListener(draw)
  v.scene.requestRender()
})
onBeforeUnmount(()=>detach())
</script>
<template>
  <div class="road-pins" :class="{radio}">
    <button v-for="p in pins" :key="p.station.id" :style="{left:p.x+'px',top:p.y+'px'}"
      @pointerenter="priority=p.station.id" @focus="priority=p.station.id"
      :class="{active:p.members.some(m=>active.includes(m.id)),grouped:p.count>1}"
      :title="p.count>1?(radio?'Радиостанций · ':'Камер · ')+p.count:p.station.name" :aria-label="p.count>1?(radio?'Радиостанций · ':'Камер · ')+p.count:p.station.name"
      @click="p.count>1?emit('cluster',p.station,p.next):emit('pick',p.station)">
      <img :src="symbolUrl(radio?'radio':'camera',radio?'#71efd4':'#fff300')" alt=""/>
      <span v-if="p.count>1">{{p.count}}</span>
    </button>
  </div>
  <slot :priority="priority" :pins="pins" :size="sizePx"/>
</template>
<style scoped>
.road-pins{position:absolute;inset:0;pointer-events:none;overflow:hidden}
.road-pins button{position:absolute;pointer-events:auto;transform:translate(-50%,-50%);border:1px solid transparent;background:transparent;color:var(--accent);border-radius:50%;width:30px;height:30px;padding:0;display:grid;place-items:center;cursor:pointer}
.road-pins img{width:26px;height:26px}
.road-pins span{position:absolute;left:61%;bottom:61%;background:var(--accent);color:#090909;border:1px solid #111;border-radius:4px;padding:1px 3px;font:700 10px var(--mono)}
.road-pins.radio{--accent:#71efd4}
.road-pins .active,.road-pins button:hover{border-color:white;background:#080b0fdb;z-index:2}
</style>
