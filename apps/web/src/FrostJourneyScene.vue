<script setup lang="ts">
import {symbolUrl} from './mapSymbols'
import {onMounted,onBeforeUnmount,watch} from 'vue'
import type {Viewer} from 'cesium'
import type {FrostFrame,FrostRoute,FrostPoint} from './frostJourney'
declare const Cesium:typeof import('cesium')
const props=defineProps<{viewer:Viewer,route:FrostRoute,frame:FrostFrame,close:boolean}>()
const v=props.viewer
let source:import('cesium').CustomDataSource|undefined
let sleigh:import('cesium').Entity|undefined,trail:import('cesium').Entity|undefined
let disposed=false
const coordinate=(p:FrostPoint,height=9000)=>Cesium.Cartesian3.fromDegrees(p[0],p[1],height)
function update(){
  if(!sleigh||!trail||v.isDestroyed())return
  const f=props.frame
  const pos=coordinate(f.point,f.height)
  sleigh.position=new Cesium.ConstantPositionProperty(pos)
  sleigh.orientation=new Cesium.ConstantProperty(Cesium.Transforms.headingPitchRollQuaternion(pos,new Cesium.HeadingPitchRoll(Cesium.Math.toRadians(f.bearing-90),0,0)))
  const points=props.route.stops.slice(0,f.index+1).map(s=>coordinate(s.point))
  points.push(coordinate(f.point))
  trail.show=!props.close&&(f.index>0||f.progress>0)
  if(trail.polyline)trail.polyline.positions=new Cesium.ConstantProperty(points)
  v.scene.requestRender()
}
onMounted(()=>{
  const C=Cesium
  source=new C.CustomDataSource('Frost Journey · fictional simulation')
  const e=source.entities
  e.add({polyline:{
    positions:props.route.stops.map(s=>coordinate(s.point)),width:2,
    material:new C.PolylineDashMaterialProperty({color:C.Color.fromCssColorString('#ffffffaa'),dashLength:18}),
    arcType:C.ArcType.GEODESIC
  }})
  trail=e.add({polyline:{positions:[],width:3,material:C.Color.fromCssColorString('#fff300'),arcType:C.ArcType.GEODESIC}})
  for(const stop of props.route.stops.filter(s=>s.kind!=='arrival')){
    const home=stop.kind==='departure'
    const size=home?26:19
    e.add({position:coordinate(stop.point,5000),billboard:{
      image:symbolUrl(home?'base':'stop',home?'#fff300':'#ffffff'),width:size,height:size,
      scaleByDistance:new C.NearFarScalar(500000,1,16000000,.72)
    }})
  }
  sleigh=e.add({
    id:'frost-sleigh',name:'Дед Мороз · праздничная симуляция',
    position:coordinate(props.frame.point,props.frame.height),
    model:{
      uri:'/assets/models/frost-sleigh.glb',scale:1,minimumPixelSize:props.close?0:90,maximumScale:22000,
      distanceDisplayCondition:new C.DistanceDisplayCondition(0,3500000)
    },
    billboard:{image:symbolUrl('gift','#fff300'),width:32,height:32,
      distanceDisplayCondition:new C.DistanceDisplayCondition(3500000,Number.MAX_VALUE)},
    label:{show:!props.close,text:'✦ ДЕД МОРОЗ · СИМУЛЯЦИЯ',font:'600 12px monospace',fillColor:C.Color.fromCssColorString('#fff300'),
      showBackground:true,backgroundColor:C.Color.fromCssColorString('#0d0d0def'),
      pixelOffset:new C.Cartesian2(0,-45),horizontalOrigin:C.HorizontalOrigin.CENTER}
  })
  const mounted=source
  for(const item of e.values)if(item!==sleigh)item.show=!props.close
  void v.dataSources.add(mounted).then(()=>{if(disposed&&!v.isDestroyed())v.dataSources.remove(mounted,true)})
  update()
})
watch(()=>props.frame,update)
watch(()=>props.close,close=>{
  if(source)for(const item of source.entities.values)if(item!==sleigh)item.show=!close
  if(sleigh?.label)sleigh.label.show=new Cesium.ConstantProperty(!close)
  if(sleigh?.model)sleigh.model.minimumPixelSize=new Cesium.ConstantProperty(close?0:90)
  update()
})
onBeforeUnmount(()=>{
  disposed=true
  if(source&&!v.isDestroyed()){v.dataSources.remove(source,true);v.scene.requestRender()}
})
</script>
<template></template>
