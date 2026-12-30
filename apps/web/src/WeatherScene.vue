<script setup lang="ts">
import {symbolUrl} from './mapSymbols'
import {ref,watch,onBeforeUnmount} from 'vue'
import type {Viewer,ImageryLayer} from 'cesium'
import {animateWind,fetchWeather,type LayerState,type WeatherFrame} from './weatherFields'
import {raster} from './weatherRaster'
declare const Cesium:typeof import('cesium')
const props=defineProps<{viewer:Viewer,frame:WeatherFrame,visible:boolean}>()
const emit=defineEmits<{state:[layer:keyof LayerState,status:string]}>()
const v=props.viewer
const canvas=ref<HTMLCanvasElement>()
const layers:Partial<Record<'cloud'|'radar'|'field',ImageryLayer>>={}
watch([()=>props.frame.lightning,()=>props.visible],([frames,visible],_,cleanup)=>{
  if(!frames||!visible)return
  const marks=new Cesium.BillboardCollection({scene:v.scene})
  const icon=document.createElement('canvas')
  icon.width=36;icon.height=48
  const ctx=icon.getContext('2d')!
  const bolt=new Path2D('M22 3 L5 27 H16 L12 45 L32 19 H21 Z')
  ctx.strokeStyle='#352147';ctx.lineWidth=5;ctx.lineJoin='round'
  ctx.stroke(bolt);ctx.fillStyle='#ffec66';ctx.fill(bolt)
  for(const frame of frames)for(const [x,y] of frame.points){
    marks.add({position:Cesium.Cartesian3.fromDegrees(x,y,8000),image:icon,
      scaleByDistance:new Cesium.NearFarScalar(1500000,.5,12000000,.28)})
  }
  v.scene.primitives.add(marks)
  v.scene.requestRender()
  cleanup(()=>{if(!v.isDestroyed()){v.scene.primitives.remove(marks);v.scene.requestRender()}})
},{immediate:true})
const storms=new Cesium.CustomDataSource('Active Hurricanes')
void v.dataSources.add(storms)
watch(()=>props.visible,on=>storms.show=on,{immediate:true})
watch(()=>props.frame.storms,tracks=>{
  storms.entities.removeAll()
  for(const track of tracks||[]){
    const head=track[0].properties
    const points=track.map(p=>Cesium.Cartesian3.fromDegrees(...p.geometry.coordinates,11000))
    if(points.length>1)storms.entities.add({polyline:{positions:points,width:3,
      material:new Cesium.PolylineDashMaterialProperty({color:Cesium.Color.ORANGE})}})
    points.forEach((position,i)=>storms.entities.add({position,
      billboard:i?{image:symbolUrl('forecast','#ffb54d'),width:18,height:18,
        scaleByDistance:new Cesium.NearFarScalar(500000,1,12000000,.62)}
        :{image:symbolUrl('cyclone','#ff7045'),width:32,height:32},
      label:i?undefined:{text:head.STORMNAME+' · '+Math.round(head.MAXWIND*.51444)+' м/с',
        showBackground:true,font:'bold 14px sans-serif',pixelOffset:new Cesium.Cartesian2(0,-24)}
    }))
  }
  v.scene.requestRender()
},{immediate:true})

watch([()=>props.frame.wind,canvas,()=>props.visible,()=>props.frame.retry],async ([time,el,on],_,cleanup)=>{
  if(!time||!el||!on){emit('state','wind','');return}
  let stop:(()=>void)|undefined
  const job=new AbortController()
  cleanup(()=>{job.abort();stop?.()})
  emit('state','wind','Загрузка…')
  try{
    const field=new Float32Array(await (await fetchWeather('wind?t='+time,job.signal)).arrayBuffer())
    if(job.signal.aborted)return
    if(field.length!==360*181*2)throw Error()
    stop=animateWind(v,el,field)
    emit('state','wind','')
  }catch{if(!job.signal.aborted)emit('state','wind','Нет данных GFS')}
},{immediate:true})

function remove(kind:'cloud'|'radar'|'field'){
  const layer=layers[kind]
  if(layer&&!v.isDestroyed())v.imageryLayers.remove(layer)
  delete layers[kind]
}
watch(()=>props.frame.opacity,alpha=>{
  if(layers.field){layers.field.alpha=alpha??.62;v.scene.requestRender()}
})
watch([()=>props.frame.field,()=>props.frame.valid,()=>props.frame.retry],async ([kind,valid],_,cleanup)=>{
  remove('field')
  if(!kind||!valid){emit('state','field','');return}
  const job=new AbortController()
  cleanup(()=>job.abort())
  let url=''
  emit('state','field','Загрузка…')
  try{
    const values=new Float32Array(await (await fetchWeather(kind+'?t='+valid,job.signal)).arrayBuffer())
    if(values.length!==360*181)throw Error()
    url=URL.createObjectURL(await raster(kind,values))
    if(job.signal.aborted)return
    const provider=await Cesium.SingleTileImageryProvider.fromUrl(url,{credit:'NOAA GFS'})
    if(job.signal.aborted||v.isDestroyed())return
    layers.field=v.imageryLayers.addImageryProvider(provider)
    layers.field.alpha=props.frame.opacity??.62
    if(layers.cloud)v.imageryLayers.raiseToTop(layers.cloud)
    if(layers.radar)v.imageryLayers.raiseToTop(layers.radar)
    v.scene.requestRender()
    emit('state','field','')
  }catch{if(!job.signal.aborted)emit('state','field','Нет данных GFS')}
  finally{if(url)URL.revokeObjectURL(url)}
},{immediate:true})
for(const kind of ['cloud','radar'] as const){
  watch([()=>props.frame[kind],()=>props.frame.retry],async ([key],_,cleanup)=>{
    if(!key){remove(kind);emit('state',kind,'');return}
    const job=new AbortController()
    cleanup(()=>job.abort())
    let url=''
    emit('state',kind,'Загрузка…')
    try{
      let provider
      if(kind==='cloud'){
        const blob=await (await fetchWeather('cloud?t='+key,job.signal)).blob()
        if(job.signal.aborted)return
        url=URL.createObjectURL(blob)
        provider=await Cesium.SingleTileImageryProvider.fromUrl(url,{credit:'NOAA nowCOAST · IR'})
      }else{
        provider=new Cesium.UrlTemplateImageryProvider({
          url:'https://tilecache.rainviewer.com'+key+'/256/{z}/{x}/{y}/2/1_1.png',
          maximumLevel:7,credit:new Cesium.Credit('<a href="https://www.rainviewer.com/">Weather data by RainViewer</a>',true)
        })
      }
      if(job.signal.aborted||v.isDestroyed())return
      provider.errorEvent.addEventListener(()=>{if(!job.signal.aborted)emit('state',kind,'Не все данные доступны')})
      remove(kind)
      const layer=v.imageryLayers.addImageryProvider(provider)
      layers[kind]=layer
      layer.alpha=kind==='cloud'?.84:.88
      if(layers.radar)v.imageryLayers.raiseToTop(layers.radar)
      v.scene.requestRender()
      emit('state',kind,'')
    }catch{
      if(!job.signal.aborted){remove(kind);emit('state',kind,'Кадр недоступен')}
    }finally{if(url)URL.revokeObjectURL(url)}
  },{immediate:true})
}
onBeforeUnmount(()=>{
  remove('radar');remove('cloud');remove('field')
  if(!v.isDestroyed())v.dataSources.remove(storms,true)
})
</script>
<template>
  <canvas v-show="visible&&frame.wind" ref="canvas" class="wind" aria-hidden="true"/>
</template>
<style scoped>
.wind{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}
</style>
