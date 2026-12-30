<script setup lang="ts">
import {watch} from 'vue'
import type {Viewer} from 'cesium'
import GlobePins from './GlobePins.vue'
import {groups,tracks,type World,type Place} from './orbitWorld'
declare const Cesium:typeof import('cesium')
type Box={x:number,y:number}
const props=defineProps<{viewer:Viewer,world:World,blocked:Box[]}>()
const emit=defineEmits<{reserve:[boxes:Box[]]}>()
const v=props.viewer
function info(row:Place){return {color:row.color??tracks.find(t=>t.id===row.id)?.color??groups[row.kind][1],text:row.label}}
watch(()=>props.world.enabled.rail,(active,_,cleanup)=>{
  props.world.railError=false
  if(!active)return
  const provider=new Cesium.UrlTemplateImageryProvider({
    url:'https://tiles.openrailwaymap.org/standard/{z}/{x}/{y}.png',
    maximumLevel:18,tileWidth:512,tileHeight:512,
    credit:new Cesium.Credit('© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a> · <a href="https://www.openrailwaymap.org/">OpenRailwayMap</a> · <a href="https://creativecommons.org/licenses/by-sa/2.0/">CC BY-SA 2.0</a>',true)
  })
  let errors=0
  const off=provider.errorEvent.addEventListener(()=>{if(++errors>=4)props.world.railError=true})
  const layer=v.imageryLayers.addImageryProvider(provider)
  v.scene.requestRender()
  cleanup(()=>{
    off()
    if(!v.isDestroyed()){v.imageryLayers.remove(layer);v.scene.requestRender()}
  })
},{immediate:true})
watch(()=>props.world.enabled.birds,(active,_,cleanup)=>{
  if(!active)return
  const paths=tracks.map(t=>v.entities.add({polyline:{
    positions:t.samples.map(s=>Cesium.Cartesian3.fromDegrees(...s.point,1700)),
    width:2.5,material:Cesium.Color.fromCssColorString(t.color)
  }}))
  v.scene.requestRender()
  cleanup(()=>{
    if(v.isDestroyed())return
    paths.forEach(p=>v.entities.remove(p))
    v.scene.requestRender()
  })
},{immediate:true})
</script>
<template>
  <GlobePins :viewer="viewer" :rows="world.rows" :labels="world.labels" :blocked="blocked" :info="info"
    :symbol="item=>item.kind==='rail'?'trains':item.kind" v-model:selected="world.selected" @reserve="emit('reserve',$event)" v-slot="{item}">
    <strong>{{item.label}}</strong>
    <span v-for="line in item.lines" :key="line">{{line}}</span>
    <a :href="item.url" target="_blank" rel="noopener noreferrer">{{item.source}} ↗</a>
    <a v-if="item.kind==='nuclear'" href="https://pris-stats.iaea.org/" target="_blank" rel="noopener noreferrer">IAEA PRIS ↗</a>
  </GlobePins>
</template>
<style scoped>
span{font:11px/1.5 var(--mono);color:#ccc}
a,strong{color:var(--tone)}
a{padding-top:4px}
</style>
