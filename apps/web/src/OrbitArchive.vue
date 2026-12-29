<script setup lang="ts">
import {onBeforeUnmount,ref} from 'vue'
import type {Viewer} from 'cesium'
import {archive} from './orbitArchive'
declare const Cesium:typeof import('cesium')
const {viewer:v}=defineProps<{viewer:Viewer}>()
const selected=defineModel<number>({required:true})
const points=archive.map(e=>Cesium.Cartesian3.fromDegrees(...e.center))
const pins=ref<{i:number,x:number,y:number}[]>([])
const off=v.scene.postRender.addEventListener(()=>{
  const list:typeof pins.value=[]
  const camera=v.camera.positionWC
  for(const i of [selected.value,...points.keys()]){
    if(i<0||list.some(p=>p.i===i))continue
    const point=points[i]
    if(Cesium.Cartesian3.dot(point,camera)<Cesium.Cartesian3.magnitudeSquared(point))continue
    const p=Cesium.SceneTransforms.worldToWindowCoordinates(v.scene,point)
    if(!p||p.x<0||p.y<0||p.x>v.canvas.clientWidth||p.y>v.canvas.clientHeight)continue
    if(list.some(pin=>Math.abs(pin.x-p.x)<154&&Math.abs(pin.y-p.y)<52))continue
    list.push({i,x:Math.round(p.x),y:Math.round(p.y)})
  }
  if(JSON.stringify(list)!==JSON.stringify(pins.value))pins.value=list
})
onBeforeUnmount(off)
</script>
<template>
  <button v-for="{i,x,y} in pins" :key="i" class="report" :aria-pressed="selected===i"
    :style="{left:x+'px',top:y+'px'}" @click="selected=selected===i?-1:i">
    <small>АРХИВ · {{archive[i].date}}</small>
    <strong>{{archive[i].city}}</strong>
    <span v-if="selected===i">{{archive[i].event}} {{archive[i].equipment}}</span>
  </button>
</template>
<style scoped>
.report{position:absolute;z-index:3;transform:translate(-50%,-100%);display:grid;gap:4px;padding:8px 11px;text-align:left;background:#101315ed;color:white;border:1px solid #ffffff36;border-bottom:2px solid #ff996e;border-radius:4px;cursor:pointer}
.report small{font:10px var(--mono);color:#ffac82;white-space:nowrap}
.report[aria-pressed=true]{z-index:4;border-color:#ff996e}
.report span{width:222px;line-height:1.45;font-size:12px}
</style>
