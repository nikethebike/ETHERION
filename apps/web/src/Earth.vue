<script setup lang="ts">
import {onMounted,onBeforeUnmount,ref,watch} from 'vue'
import type {Viewer,ImageryLayer,Entity} from 'cesium'
import type {Target,Point} from './orbit'
import 'cesium/Build/Cesium/Widgets/widgets.css'

const props=defineProps<{
  online:boolean, targets:Target[], selected:string, trail:Point[], colors:Record<string,string>
}>()
const emit=defineEmits<{
  select:[target:Target], view:[point:Point,zoom:number], fallback:[], manual:[]
}>()
const host=ref<HTMLElement>()
const imagery=ref('Загрузка Земли…')
const terrain=ref('')
const root=import.meta.env.DEV?'/node_modules/cesium/Build/Cesium/':'/assets/cesium/'
declare const Cesium:typeof import('cesium')
let viewer:Viewer|undefined
let esri:ImageryLayer|undefined
let generation=0
let disposed=false
let flight=false
const homeHeight=15_500_000
const markers=new Map<string,Entity>()
const reduced=matchMedia('(prefers-reduced-motion: reduce)')

function move(point:Point,height:number,duration:number) {
  if(!viewer) return
  const destination=Cesium.Cartesian3.fromDegrees(...point,height)
  viewer.camera.cancelFlight()
  if(!duration || reduced.matches) {
    viewer.camera.setView({destination})
    return
  }
  flight=true
  const done=()=>{flight=false}
  viewer.camera.flyTo({destination,duration,complete:done,cancel:done})
}
function focus(t:Target,track=false) {
  if(!viewer || (track && flight)) return
  const heights={space:4800000,air:140000,city:76000,seismic:640000}
  move(t.point,track?viewer.camera.positionCartographic.height:heights[t.layer],track?0:1.55)
}
function scale(factor:number) {
  if(!viewer) return
  const camera=viewer.camera
  camera.zoomIn(camera.positionCartographic.height*(1-1/factor))
}
function home() { move([37.62,48],homeHeight,1.3) }
defineExpose({focus,scale,home})

function layers() {
  if(!viewer) return
  const v=viewer
  const id=++generation
  if(esri) v.imageryLayers.remove(esri)
  esri=undefined
  v.terrainProvider=new Cesium.EllipsoidTerrainProvider()
  imagery.value='Natural Earth II'
  terrain.value=''
  if(!props.online) return
  const provider=new Cesium.UrlTemplateImageryProvider({
    url:'https://services.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
    maximumLevel:19,
    credit:new Cesium.Credit('Esri World Imagery · Maxar · Earthstar Geographics · GIS User Community',true)
  })
  esri=v.imageryLayers.addImageryProvider(provider)
  imagery.value='Esri World Imagery'
  let failures=0
  let lastError=0
  provider.errorEvent.addEventListener(()=>{
    if(Date.now()-lastError>3000) failures=0
    lastError=Date.now()
    if(id!==generation || ++failures<6 || !esri) return
    const layer=esri
    esri=undefined
    imagery.value='Natural Earth II · снимки недоступны'
    queueMicrotask(()=>{if(id===generation) v.imageryLayers.remove(layer)})
  })
  Cesium.CesiumTerrainProvider.fromUrl('https://terrain.reearth.land/cesium-mesh/ellipsoid/',{
    credit:'Re:Earth',requestVertexNormals:true
  }).then(p=>{
    if(id!==generation) return
    v.terrainProvider=p
    terrain.value=' · Re:Earth'
  }).catch(()=>{if(id===generation) terrain.value=' · без рельефа'})
}
function updateMarkers() {
  if(!viewer) return
  const ids=new Set(props.targets.map(t=>t.id))
  for(const [id,e] of markers) if(!ids.has(id)) {
    viewer.entities.remove(e)
    markers.delete(id)
  }
  for(const t of props.targets) {
    const active=t.id===props.selected
    const position=Cesium.Cartesian3.fromDegrees(...t.point,100)
    const existing=markers.get(t.id)
    if(existing) {
      if(t.sat || t.layer==='air') existing.position=new Cesium.ConstantPositionProperty(position)
      continue
    }
    const color=Cesium.Color.fromCssColorString(props.colors[t.layer])
    const entity=viewer.entities.add({
      id:t.id,position,
      point:{pixelSize:active?15:t.layer==='city'?5:9,color,
        outlineWidth:active?3:1,outlineColor:active?Cesium.Color.WHITE:Cesium.Color.BLACK,
        disableDepthTestDistance:Number.POSITIVE_INFINITY},
      label:active||t.name.startsWith('МКС')?{
        text:t.name.slice(0,40),font:'bold 14px sans-serif',showBackground:true,
        pixelOffset:new Cesium.Cartesian2(0,-26),disableDepthTestDistance:Number.POSITIVE_INFINITY
      }:undefined
    })
    markers.set(t.id,entity)
  }
  viewer.scene.requestRender()
}
function orbitLine() {
  if(!viewer) return
  viewer.entities.removeById('orbit-line')
  if(props.trail.length>1) viewer.entities.add({id:'orbit-line',polyline:{
    positions:props.trail.map(p=>Cesium.Cartesian3.fromDegrees(...p,1500)),
    width:2,material:new Cesium.PolylineDashMaterialProperty({color:Cesium.Color.YELLOW})
  }})
}
watch(()=>props.online,layers)
watch(()=>props.targets,updateMarkers)
watch(()=>props.trail,orbitLine)
watch(()=>props.selected,()=>{
  viewer?.entities.removeAll()
  markers.clear()
  updateMarkers()
  orbitLine()
})
function setup() {
  if(disposed || !host.value) return
  try {
    const v=viewer=new Cesium.Viewer(host.value,{
      baseLayer:false,baseLayerPicker:false,geocoder:false,timeline:false,animation:false,
      sceneModePicker:false,homeButton:false,navigationHelpButton:false,infoBox:false,
      fullscreenButton:false,selectionIndicator:false,scene3DOnly:true,requestRenderMode:true,
      maximumRenderTimeChange:Infinity,orderIndependentTranslucency:false,msaaSamples:1
    })
    v.targetFrameRate=40
    const scene=v.scene
    scene.globe.maximumScreenSpaceError=2.5
    scene.globe.baseColor=Cesium.Color.fromCssColorString('#163248')
    scene.globe.showGroundAtmosphere=true
    scene.screenSpaceCameraController.minimumZoomDistance=350
    scene.screenSpaceCameraController.maximumZoomDistance=32000000
    scene.screenSpaceCameraController.enableLook=false
    scene.renderError.addEventListener(()=>emit('fallback'))
    v.camera.percentageChanged=.001
    const updateView=()=>{
      const middle=new Cesium.Cartesian2(scene.canvas.clientWidth/2,scene.canvas.clientHeight/2)
      const ray=v.camera.getPickRay(middle)
      const hit=ray && scene.globe.pick(ray,scene)
      const pos=hit?Cesium.Cartographic.fromCartesian(hit):v.camera.positionCartographic
      emit('view',[Cesium.Math.toDegrees(pos.longitude),Cesium.Math.toDegrees(pos.latitude)],
        homeHeight/Math.max(1,v.camera.positionCartographic.height))
    }
    v.camera.changed.addEventListener(updateView)
    v.camera.moveEnd.addEventListener(updateView)
    move([37.62,48],homeHeight,0)
    v.screenSpaceEventHandler.removeInputAction(Cesium.ScreenSpaceEventType.LEFT_DOUBLE_CLICK)
    v.screenSpaceEventHandler.setInputAction((e:{position:import('cesium').Cartesian2})=>{
      const id=scene.pick(e.position)?.id?.id
      const t=props.targets.find(item=>item.id===id)
      if(t) emit('select',t)
    },Cesium.ScreenSpaceEventType.LEFT_CLICK)
    v.imageryLayers.addImageryProvider(new Cesium.UrlTemplateImageryProvider({
      url:root+'Assets/Textures/NaturalEarthII/{z}/{x}/{reverseY}.jpg',
      tilingScheme:new Cesium.GeographicTilingScheme(),maximumLevel:2
    }))
    layers()
    updateMarkers()
    orbitLine()
  } catch {emit('fallback')}
}
onMounted(()=>{
  if(typeof Cesium!=='undefined') return setup()
  const script=document.createElement('script')
  script.src=root+'Cesium.js'
  script.onload=setup
  script.onerror=()=>{if(!disposed) emit('fallback')}
  document.head.appendChild(script)
})
onBeforeUnmount(()=>{
  disposed=true
  ++generation
  viewer?.destroy()
  viewer=undefined
})
</script>
<template>
  <div class="earth" ref="host" @pointerdown="emit('manual')"></div>
  <small class="source">{{imagery}}{{terrain}}</small>
</template>
<style scoped>
.earth{position:absolute;inset:0;width:100%;height:100%}
.source{position:absolute;top:15px;right:18px;color:#c5dfea;text-shadow:0 1px 4px #000;pointer-events:none}
@media(max-width:800px){.source{top:40px;font-size:9px}}
</style>
