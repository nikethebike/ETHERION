<script setup lang="ts" generic="T extends {id:string,name:string,point:[number,number]}">
import {onMounted,onBeforeUnmount,shallowRef,watch} from 'vue'
import type {Viewer} from 'cesium'
const {Cesium}=globalThis as typeof globalThis & {Cesium:typeof import('cesium')}
const props=defineProps<{viewer:Viewer,stations:T[],active:string[],radio?:boolean}>()
const emit=defineEmits<{pick:[camera:T],cluster:[camera:T,height:number]}>()
type Pin={x:number,y:number,station:T,count:number,next:number,members:T[]}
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
  const size=height>2000000?150:height>150000?62:height>15000?34:14
  const bins=new Map<string,Pin>()
  const screen=new Cesium.Cartesian2(),eye=new C(),sight=new C()
  const w=v.canvas.clientWidth,h=v.canvas.clientHeight
  width=w
  heightPx=h
  if(props.radio&&(w!==sizePx.value.width||h!==sizePx.value.height))sizePx.value={width:w,height:h}
  for(const {station,p} of projected){
    if(C.dot(p,C.subtract(v.camera.positionWC,p,eye))<=0||
      C.dot(v.camera.directionWC,C.subtract(p,v.camera.positionWC,sight))<=0)continue
    if(!Cesium.SceneTransforms.worldToWindowCoordinates(v.scene,p,screen))continue
    const {x,y}=screen
    if(x<0||y<0||x>w||y>h)continue
    const key=!props.radio&&height>4500000?'fi':Math.floor(x/(props.radio?55:size))+'/'+Math.floor(y/(props.radio?55:size))
    const group=bins.get(key)
    if(group){
      group.count++
      if(props.radio)group.members.push(station)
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
      :class="{active:active.includes(p.station.id),grouped:p.count>1}"
      :title="p.count>1?(radio?'Радиостанций · ':'Камер · ')+p.count:p.station.name" :aria-label="p.count>1?(radio?'Радиостанций · ':'Камер · ')+p.count:p.station.name"
      @click="p.count>1?emit('cluster',p.station,p.next):emit('pick',p.station)">
      <template v-if="p.count>1">{{p.count}}</template><template v-else-if="radio">♪</template><i v-else/>
    </button>
  </div>
  <slot v-if="radio" :pins="pins" :size="sizePx"/>
</template>
<style scoped>
.road-pins{position:absolute;inset:0;pointer-events:none;overflow:hidden}
.road-pins button{position:absolute;pointer-events:auto;transform:translate(-50%,-50%);border:1px solid #fff300b0;background:#111e;color:var(--accent);border-radius:50%;width:22px;height:22px;display:grid;place-items:center;box-shadow:0 2px 6px #0008;font:600 11px var(--mono)}
.road-pins .grouped{width:37px;height:37px;border:2px solid var(--accent)}
.road-pins.radio{--accent:#71efd4}
.radio button{border-color:var(--accent)}
.road-pins .active,.road-pins button:hover{background:var(--accent);color:black;z-index:2}
i{border:1px solid currentColor;width:12px;height:9px;border-radius:2px;display:grid;place-items:center}
i:after{content:'';border:1px solid currentColor;border-radius:50%;width:4px;height:4px}
</style>
