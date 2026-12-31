<script setup lang="ts">
import {onMounted,onBeforeUnmount,ref,watch} from 'vue'
import type {Viewer,ImageryLayer,Entity} from 'cesium'
import {locate,type Target,type Point,type Fixed} from './orbit'
import {symbolUrl,targetSymbol} from './mapSymbols'
import {imageryAssets,ionToken,ionImagery,resource,googlePlaces,type IonSettings} from './ionLayers'
import SatelliteControls from './SatelliteControls.vue'
import SatelliteHud from './SatelliteHud.vue'
import {stationController,type SatelliteView} from './station'
import 'cesium/Build/Cesium/Widgets/widgets.css'
import type {StarFrame} from './useStarlink'
import {trafficMarkers} from './traffic'
let vehicles:ReturnType<typeof trafficMarkers>|undefined
import Space from './Space.vue'
import OrbitArchive from './OrbitArchive.vue'
import {mountMap,type Mode,type Language} from './orbitMaps'
const report=defineModel<number>('report',{required:true})
const mapStatus=ref('')
import {mountProjection,type CameraProjection} from './OrbitCameraProjection'
import OrbitCameraLayer from './OrbitCameraLayer.vue'
import type {Station as RadioStation} from './useRadioPlayer'
import OrbitCameraPreviews from './OrbitCameraPreviews.vue'
import OrbitRadioLabels from './OrbitRadioLabels.vue'
import type {RoadCamera} from './orbitCameras'
import SurfaceScene from './SurfaceScene.vue'
import FrostJourneyScene from './FrostJourneyScene.vue'
import type {FrostRoute,FrostFrame} from './frostJourney'
import WorldScene from './WorldScene.vue'
import type {World} from './orbitWorld'
import NetworkScene from './NetworkScene.vue'
import type {Connectivity} from './connectivity'
import AirScene from './AirScene.vue'
import type {AirQuality} from './orbitAir'
import type {SurfaceFrame} from './orbitSurface'
import WeatherScene from './WeatherScene.vue'
import type {WeatherFrame,LayerState} from './weatherFields'
import {bodies,bodyCenter,unit} from './space'
import {shallowRef} from 'vue'
import {atlasLayers,type Weather,type Front} from './atlasLayers'

const props=defineProps<{
  radios:(RadioStation&{point:Point})[],stationId?:string,radioLabels:boolean,radioTrack:string,radioPlaying:boolean
  mode:Mode,language:Language,archive:boolean
  frost?:{route:FrostRoute,frame:FrostFrame,tv:boolean}
  surface?:SurfaceFrame
  world?:World
  net?:Connectivity
  airQuality?:AirQuality
  ion:IonSettings
  hudTarget?:Target,lensZoom:number
  projection?:CameraProjection
  cameras?:RoadCamera[],openCameras:string[],cameraLive:boolean,cameraPreset?:string
  constellation?:StarFrame
  frame:WeatherFrame
  weather:Weather[], fronts:Front[], googleKey:string, lights:boolean, epoch:number,rate:number
  paused:boolean, online:boolean, clouds:boolean, targets:Target[], selected:string, trail:{fixed:Fixed}[], colors:Record<string,string>, following:boolean
}>()
const emit=defineEmits<{
  location:[point:Point,height:number]
  tune:[station:RadioStation]
  road:[station:RoadCamera],cluster:[station:RoadCamera,height:number]
  ionStatus:[message:string]
  onboard:[mode?:SatelliteView,zoom?:number]
  surfaceFly:[point:Point,height:number]
  star:[id:string]
  weatherState:[key:keyof LayerState,value:string]
  google:[message:string]
  select:[target:Target], view:[point:Point,zoom:number], fallback:[], manual:[], destination:[name:string], far:[value:boolean], ready:[]
}>()
const host=ref<HTMLElement>()
const imagery=ref('Загрузка Земли…')
const terrain=ref('')
const loading=ref(false)
const root=import.meta.env.DEV?'/node_modules/cesium/Build/Cesium/':'/assets/cesium/'
declare const Cesium:typeof import('cesium')
let viewer:Viewer|undefined
const mountedViewer=shallowRef<Viewer>()
let atlas:ReturnType<typeof atlasLayers>|undefined
const googleVisible=ref(false)
watch(()=>props.weather,grid=>atlas?.weather(grid))
watch(()=>props.fronts,rows=>atlas?.fronts(rows))
watch([mountedViewer,()=>props.online,()=>props.googleKey,()=>props.ion.model],([v,on,key,model])=>{
  if(v)void atlas?.google(on?key:'',on?model:0)
})
function lighting() {
  if(!viewer)return
  const c=viewer.clock
  c.clockStep=Cesium.ClockStep.SYSTEM_CLOCK_MULTIPLIER
  c.currentTime=Cesium.JulianDate.fromDate(new Date(props.epoch))
  c.multiplier=props.rate
  c.shouldAnimate=!!props.rate
  viewer.scene.requestRender()
}
watch(()=>[props.epoch,props.rate],lighting)
const sceneTime=()=>viewer?Cesium.JulianDate.toDate(viewer.clock.currentTime).getTime():props.epoch
const worldBoxes=shallowRef<{x:number,y:number}[]>([])
const reserved=shallowRef<{x:number,y:number}[]>([])
const stars=ref<InstanceType<typeof Space>>()
const distant=ref(false)
const modelStatus=ref('')
const onboard=shallowRef<SatelliteView>()
let station:ReturnType<typeof stationController>|undefined
let travel=0
let arrival=''
let esri:ImageryLayer|undefined
let relief:import('cesium').CesiumTerrainProvider|undefined
let terrainName='Re:Earth'
const ionImage=ref(''),ionRelief=ref('')
watch([ionImage,ionRelief],()=>emit('ionStatus',[ionImage.value,ionRelief.value].filter(Boolean).join(' · ')))
let generation=0
let disposed=false
let flight=false
let idleTimer=0
function interactive(){
  if(!viewer||document.hidden)return
  viewer.targetFrameRate=40
  clearTimeout(idleTimer)
  idleTimer=window.setTimeout(settle,650)
}
function settle(){
  if(!viewer)return
  if(travel||flight){
    idleTimer=window.setTimeout(settle,500)
    return
  }
  // Cesium still updates entities on every tick in requestRenderMode.
  viewer.targetFrameRate=station?.active||props.frost?.tv||Math.abs(props.rate)>1?30:loading.value?12:6
  if(loading.value)idleTimer=window.setTimeout(settle,750)
}
function visibilityChanged(){
  if(!viewer)return
  viewer.useDefaultRenderLoop=!document.hidden
  if(!document.hidden){
    interactive()
    viewer.scene.requestRender()
  }
}
watch(()=>[props.following,props.rate],interactive)
let homeHeight=15_500_000
const markers=new Map<string,Entity>()
const geoPositions=new Map<string,Fixed>()
const reduced=matchMedia('(prefers-reduced-motion: reduce)')
const overview:Point=[29,9]

function atmosphere(v:Viewer) {
  const {globe,skyAtmosphere}=v.scene
  globe.showGroundAtmosphere=false
  if(skyAtmosphere) {
    skyAtmosphere.atmosphereLightIntensity=24
    skyAtmosphere.saturationShift=-.12
    skyAtmosphere.brightnessShift=-.08
  }
  // Use world coordinates so the cloud deck stays fixed across terrain tile boundaries.
  const material=new Cesium.Material({fabric:{
    type:'EtherionAtmosphere',
    uniforms:{cloudMap:'/assets/earth-clouds.jpg',cityMap:'/assets/space/earth_nightmap.jpg',amount:0.0,cityGlow:1.0},
    source:`
      czm_material czm_getMaterial(czm_materialInput surface) {
        czm_material m=czm_getDefaultMaterial(surface);
        vec3 eye=czm_inverseViewRotation*surface.positionToEyeEC;
        vec3 up=normalize((czm_viewerPositionWC-eye)*vec3(1.,1.,1.00674));
        float facing=clamp(dot(up,normalize(eye)),0.,1.);
        float orbit=smoothstep(180000.,3500000.,length(czm_viewerPositionWC)-6371000.);
        float rim=pow(1.-facing,4.)*orbit;
        vec2 uv=vec2(atan(up.y,up.x)*czm_oneOverTwoPi+.5,asin(up.z)*czm_oneOverPi+.5);
        float cloud=texture(cloudMap,uv).r;
        float density=smoothstep(.12,.95,cloud)*amount*orbit;
        // Blend over the Web Mercator cutoff at the poles at orbital scale.
        float ice=smoothstep(.986,.996,abs(up.z))*orbit;
        float shade=orbit*(.08+.48*pow(1.-facing,1.3));
        vec4 overlay=vec4(vec3(.012,.035,.075)*shade,shade);
        float darkness=1.-smoothstep(-.21,.04,dot(up,czm_sunDirectionWC));
        vec3 lights=texture(cityMap,uv).rgb;
        float lightMask=smoothstep(.22,.85,max(lights.r,lights.g))*darkness*cityGlow*orbit;
        overlay=mix(overlay,vec4(3.9,2.7,1.42,1.),lightMask);
        overlay=mix(overlay,vec4(.77,.86,.92,1.),ice);
        overlay=mix(overlay,vec4(.94,.97,1.,1.),density);
        overlay=mix(overlay,vec4(.36,.67,1.,1.),rim);
        m.alpha=overlay.a;
        m.diffuse=overlay.rgb/max(.001,overlay.a);
        return m;
      }
    `
  }})
  globe.material=material
  const update=()=>{
    material.uniforms.amount=props.mode==='satellite'&&props.clouds&&!props.frame.observing ? .86 : 0
    material.uniforms.cityGlow=props.mode==='satellite'&&props.lights?1:0
    v.scene.requestRender()
  }
  update()
  return update
}
let refreshClouds:(()=>void)|undefined
watch(()=>[props.clouds,props.lights,props.frame.observing,props.mode],()=>refreshClouds?.())

type Arrival=(ok:boolean)=>void
let travelEnd:Arrival|undefined
function stopTravel() {
  travelEnd?.(false)
  travelEnd=undefined
  cancelAnimationFrame(travel)
  travel=0
}
const sleighActive=ref(false)
const sleighClose=ref(false)
let removeCamera:(()=>void)|undefined
function releaseSleigh(){
  if(!sleighActive.value||!viewer)return
  removeCamera?.()
  removeCamera=undefined
  sleighActive.value=sleighClose.value=false
  viewer.camera.lookAtTransform(Cesium.Matrix4.IDENTITY)
  viewer.scene.screenSpaceCameraController.minimumZoomDistance=350
  viewer.scene.requestRender()
}
function sleighView(){
  if(!viewer||!props.frost)return
  releaseSleigh()
  stopTravel()
  station?.stop()
  const v=viewer,C=Cesium.Cartesian3
  v.camera.cancelFlight()
  if(arrival){arrival='';emit('destination','')}
  interactive()
  v.scene.screenSpaceCameraController.minimumZoomDistance=8
  sleighActive.value=true
  const cameraStart=performance.now()
  let first=true
  const update=()=>{
    if(!props.frost)return
    const f=props.frost.frame
    const pos=C.fromDegrees(...f.point,f.height)
    const frame=Cesium.Transforms.headingPitchRollToFixedFrame(pos,
      new Cesium.HeadingPitchRoll(Cesium.Math.toRadians(f.bearing-90),0,0))
    let offset=C.clone(v.camera.position)
    if(first||props.frost.tv){
      const t=props.frost.tv&&!reduced.matches?(performance.now()-cameraStart)/1000:0
      const angle=props.frost.tv ? .45+t*.19 : .25
      const range=props.frost.tv?21+4*Math.sin(t*.38):19
      offset=new C(range*Math.cos(angle),range*Math.sin(angle),7+3*Math.sin(t*.28))
      first=false
    }
    sleighClose.value=C.magnitude(offset)<150
    v.camera.lookAtTransform(frame,offset)
    if(props.frost.tv&&!reduced.matches)v.scene.requestRender()
  }
  update()
  removeCamera=v.scene.preUpdate.addEventListener(update)
  v.scene.requestRender()
}
watch(()=>!!props.frost,on=>{
  if(!on&&sleighActive.value){
    releaseSleigh()
    home()
  }
})
function go(id:string,finish?:Arrival) {
  releaseSleigh()
  if(!viewer) return finish?.(false)
  station?.stop()
  if(!id||id==='earth_daymap') return move(overview,homeHeight,1.3,false,finish)
  const v=viewer,c=v.camera,C=Cesium.Cartesian3
  const body=bodies.find(b=>b.id===id)
  const aspect=v.canvas.clientWidth/Math.max(1,v.canvas.clientHeight)
  const frame=Math.max(1,aspect)
  const range=body?body.radius*frame*(id==='saturn'?5.4:3.3):
    id==='galaxy'?Math.max(890,560*aspect):id==='universe'?7600:Math.max(92,62*aspect)
  const center=bodyCenter(id)
  const end=new C(center.x,center.y,0)
  const offset=new C(1,0,id==='galaxy' ? .8 : .47)
  if(body && body.orbit) {
    if(id==='saturn') offset.z=.09
    offset.x=-Math.sin(body.angle+.75)
    offset.y=-Math.cos(body.angle+.75)
  }
  C.normalize(offset,offset)
  C.multiplyByScalar(offset,range*unit,offset)
  stopTravel()
  c.cancelFlight()
  interactive()
  travelEnd=finish
  arrival=id
  emit('destination',id)
  const from=C.clone(c.positionWC)
  const origin=Cesium.Matrix4.getTranslation(c.transform,new C())
  const start=performance.now()
  v.scene.screenSpaceCameraController.minimumZoomDistance=body?body.radius*unit*1.25:unit
  const step=(now:number)=>{
    const t=reduced.matches?1:Math.min(1,(now-start)/1550)
    const u=t*t*(3-2*t)
    const target=C.lerp(origin,end,u,new C())
    const delta=C.lerp(C.subtract(from,origin,new C()),offset,u,new C())
    delta.z+=Math.sin(u*Math.PI)*C.distance(origin,end)*.38
    c.lookAtTransform(Cesium.Matrix4.fromTranslation(target),delta)
    v.scene.requestRender()
    travel=t<1?requestAnimationFrame(step):0
    if(!travel){travelEnd=undefined;finish?.(true)}
  }
  travel=requestAnimationFrame(step)
}
function move(point:Point,height:number,duration:number,tilt:boolean|"building"=false,finish?:Arrival,heading=0) {
  if(!viewer) return
  releaseSleigh()
  station?.stop()
  if(arrival) {
    stopTravel()
    viewer.camera.lookAtTransform(Cesium.Matrix4.IDENTITY)
    viewer.scene.screenSpaceCameraController.minimumZoomDistance=350
    arrival=''
    emit('destination','')
  }
  let destination=Cesium.Cartesian3.fromDegrees(...point,height)
  let pitch=-Math.PI/2
  if(tilt){
    const building=tilt==='building'
    const up=building?430:2600,back=building?610:3200
    const origin=Cesium.Cartesian3.fromDegrees(...point,Math.max(0,height-up))
    const transform=Cesium.Transforms.eastNorthUpToFixedFrame(origin)
    destination=Cesium.Matrix4.multiplyByPoint(transform,new Cesium.Cartesian3(0,-back,up),new Cesium.Cartesian3())
    pitch=-Math.atan2(up,back)
  }
  const orientation={heading,pitch,roll:0}
  viewer.camera.cancelFlight()
  if(!duration || reduced.matches) {
    viewer.camera.setView({destination,orientation})
    finish?.(true)
    return
  }
  interactive()
  flight=true
  const done=()=>{flight=false}
  const distance=Cesium.Cartesian3.distance(viewer.camera.positionWC,destination)
  const seconds=Math.min(5,duration+Math.log1p(distance/180000)*.52)
  viewer.camera.flyTo({destination,orientation,duration:seconds,complete:()=>{done();finish?.(true)},cancel:()=>{done();finish?.(false)},
    pitchAdjustHeight:100000,easingFunction:Cesium.EasingFunction.QUINTIC_IN_OUT})
}
function focus(t:Target,track=false,localModel=false,mode?:SatelliteView) {
  if(!viewer || (track && flight)) return
  if(t.sat) {
    releaseSleigh()
    stopTravel()
    viewer.camera.cancelFlight()
    arrival=''
    emit('destination','')
    interactive()
    station?.track(t,track,localModel,mode)
    return
  }
  if(t.landmark){
    const ground=viewer.scene.globe.getHeight(Cesium.Cartographic.fromDegrees(...t.point))
    return move(t.point,430+(ground||t.elevation||0),1.8,'building')
  }
  const heights={space:4800000,geo:40000000,air:(t.elevation||0)+3600,city:2600+(t.elevation||0),seismic:640000,ships:4800}
  const duration=track?(t.layer==='ships'?1.2:0):1.55
  move(t.point,track?viewer.camera.positionCartographic.height:heights[t.layer],duration,t.layer==='city')
}
function scale(factor:number) {
  interactive()
  if(!viewer) return
  if(onboard.value&&station){
    emit('onboard',onboard.value,station.zoom(factor))
    return
  }
  const camera=viewer.camera
  const distance=arrival||station?.active||sleighActive.value?Cesium.Cartesian3.magnitude(camera.position):camera.positionCartographic.height
  const limits=viewer.scene.screenSpaceCameraController
  const next=Cesium.Math.clamp(distance/factor,limits.minimumZoomDistance,limits.maximumZoomDistance)
  camera.zoomIn(distance-next)
}
function home() { move(overview,homeHeight,1.3) }
function belt() {
  if(!viewer) return
  const aspect=viewer.canvas.clientWidth/Math.max(1,viewer.canvas.clientHeight)
  const latitude=Cesium.Math.clamp(40/aspect,14,32)
  move([29,latitude],Math.min(146000000,Math.max(106000000,aspect*55000000)),1.6)
}
defineExpose({googleSearch(text:string){return viewer?googlePlaces(viewer,text):Promise.resolve([])},resetCamera(){station?.resetCamera()},sleighView,cancelTravel(){stopTravel();viewer?.camera.cancelFlight()},focus,scale,home,go,belt,
  fly:(p:Point,h:number,bearing=0)=>move(p,h,1.6,false,undefined,Cesium.Math.toRadians(bearing))})

// Avoid waiting for elevation tiles while looking down from orbit.
function syncTerrain() {
  if(!viewer || !relief || flight) return
  const {height}=viewer.camera.positionCartographic
  const active=viewer.terrainProvider===relief
  const needed=!googleVisible.value && (height<(active?65000:45000) || viewer.camera.pitch> -1.35)
  if(needed===active) return
  viewer.terrainProvider=needed?relief:new Cesium.EllipsoidTerrainProvider()
  terrain.value=needed?' · '+terrainName:''
  viewer.scene.requestRender()
}
function layers() {
  if(!viewer) return
  const v=viewer
  const id=++generation
  if(esri) v.imageryLayers.remove(esri)
  esri=undefined
  relief=undefined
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
  esri.contrast=1.12
  esri.brightness=.88
  esri.saturation=1.02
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
}
watch([mountedViewer,()=>props.online,()=>props.ion.terrain],async([v,on,world],_,cleanup)=>{
  if(!v)return
  let cancelled=false
  cleanup(()=>{cancelled=true})
  relief=undefined
  terrain.value=ionRelief.value=''
  v.terrainProvider=new Cesium.EllipsoidTerrainProvider()
  if(!on)return
  if(world){
    ionRelief.value='Загрузка рельефа…'
    try{
      const provider=await Cesium.CesiumTerrainProvider.fromUrl(await resource(1),{requestVertexNormals:true})
      if(cancelled||v.isDestroyed())return
      relief=provider
      terrainName='Cesium World Terrain'
      ionRelief.value='World Terrain · при приближении'
      syncTerrain()
      return
    }catch{if(cancelled)return;ionRelief.value='Рельеф ion недоступен · резервный источник'}
  }
  Cesium.CesiumTerrainProvider.fromUrl('https://terrain.reearth.land/cesium-mesh/ellipsoid/',{
    credit:'Re:Earth',requestVertexNormals:true
  }).then(p=>{
    if(cancelled||v.isDestroyed())return
    relief=p
    terrainName='Re:Earth'
    syncTerrain()
  }).catch(()=>{if(!cancelled)terrain.value=' · без рельефа'})
})
watch(googleVisible,syncTerrain)
watch([mountedViewer,()=>props.online,()=>props.ion.image],async([v,on,id],_,cleanup)=>{
  ionImage.value=''
  if(!v||!on||!id)return
  const name=imageryAssets.find(([asset])=>asset===id)?.[1]??'Cesium ion'
  let closed=false
  const layers:ImageryLayer[]=[]
  function remove(){
    if(closed)return
    closed=true
    if(!v||v.isDestroyed())return
    for(const layer of layers)v.imageryLayers.remove(layer)
    if(esri)esri.show=true
    imagery.value=esri?'Esri World Imagery':'Natural Earth II'
    v.scene.requestRender()
  }
  cleanup(remove)
  function fail(){
    if(closed)return
    remove()
    ionImage.value=name+' · недоступно, включена резервная карта'
  }
  ionImage.value='Загрузка · '+name
  try{
    const accessToken=await ionToken()
    if(closed)return
    const ids=id===3830185?[3830182,id]:[id]
    const providers=await Promise.all(ids.map(asset=>ionImagery(asset,accessToken)))
    if(closed||v.isDestroyed())return
    let failures=0,last=0
    for(const provider of providers){
      provider.errorEvent.addEventListener(()=>{
        if(Date.now()-last>3000)failures=0
        last=Date.now()
        if(++failures>=6)queueMicrotask(fail)
      })
      layers.push(v.imageryLayers.addImageryProvider(provider,Math.min(v.imageryLayers.length,(esri?2:1)+layers.length)))
    }
    if(esri)esri.show=false
    imagery.value=ionImage.value=name
    v.scene.requestRender()
  }catch{fail()}
})
const wake:[number,number,number][]=[]
let wakeTime=0
function updateWake(t:Target) {
  if(!viewer)return
  if(props.epoch<wakeTime||props.epoch-wakeTime>180000){
    wake.length=0
    viewer.entities.removeById('ship-track')
  }
  wakeTime=props.epoch
  const last=wake.at(-1)
  if(last&&last[0]===t.point[0]&&last[1]===t.point[1])return
  wake.push([...t.point,t.elevation||8])
  if(wake.length>120)wake.shift()
  if(wake.length<2)return
  viewer.entities.removeById('ship-track')
  viewer.entities.add({id:'ship-track',polyline:{
    positions:wake.map(p=>Cesium.Cartesian3.fromDegrees(...p)),
    width:3,material:Cesium.Color.AQUA.withAlpha(.85)
  }})
}
let swarm:import('cesium').BillboardCollection|undefined
function syncSwarm(){
  if(!viewer)return
  const frame=props.constellation
  if(!frame){
    if(swarm)viewer.scene.primitives.remove(swarm)
    swarm=undefined
  }else{
    if(!swarm)swarm=viewer.scene.primitives.add(new Cesium.BillboardCollection({scene:viewer.scene}))
    const points=swarm!
    if(points.length!==frame.items.length)points.removeAll()
    const image=symbolUrl('starlink','#8cc7f9')
    const scaleByDistance=new Cesium.NearFarScalar(500000,1,16000000,.32)
    const p=new Cesium.Cartesian3()
    for(let i=0;i<frame.items.length;i++){
      const id=frame.items[i].id
      const dot=i<points.length?points.get(i):points.add({id,image,position:p,width:24,height:24,scaleByDistance})
      dot.id=id
      Cesium.Cartesian3.fromElements(frame.points[i*3],frame.points[i*3+1],frame.points[i*3+2],p)
      dot.show=id!==props.selected&&!!(p.x||p.y||p.z)
      dot.position=p
    }
    points.show=!distant.value&&!onboard.value
  }
  viewer.scene.requestRender()
}
watch(()=>props.constellation,syncSwarm)
function updateMarkers() {
  if(!viewer) return
  vehicles?.sync(props.targets,props.selected)
  const ids=new Set(props.targets.map(t=>t.id))
  for(const [id,e] of markers) if(!ids.has(id)) {
    geoPositions.delete(id)
    viewer.entities.remove(e)
    markers.delete(id)
  }
  for(const t of props.targets) {
    const active=t.id===props.selected
    const vehicle=t.layer==='air'||t.layer==='ships'
    if(vehicle&&!active)continue
    if(t.layer==='ships')updateWake(t)
    const existing=markers.get(t.id)
    if(t.layer==='geo' && t.fixed) {
      if(existing && geoPositions.get(t.id)===t.fixed) continue
      geoPositions.set(t.id,t.fixed)
    }
    if(existing&&!vehicle&&!t.sat)continue
    const position=t.fixed?new Cesium.Cartesian3(...t.fixed):Cesium.Cartesian3.fromDegrees(...t.point,vehicle?t.elevation||8:0)
    const rotation=vehicle?Cesium.Transforms.headingPitchRollQuaternion(position,
      new Cesium.HeadingPitchRoll(Cesium.Math.toRadians((t.heading||0)-90),0,0)):undefined
    if(existing) {
      if(rotation)existing.orientation=new Cesium.ConstantProperty(rotation)
      if((t.sat&&!active)||vehicle) {
        if(existing.position instanceof Cesium.ConstantPositionProperty)existing.position.setValue(position)
        else existing.position=new Cesium.ConstantPositionProperty(position)
      }
      continue
    }
    const starlink=t.id.startsWith('l')&&t.layer==='space'
    const color=starlink?'#8cc7f9':props.colors[t.layer]
    const size=active?36:t.name.startsWith('МКС')?32:26
    const scale=t.layer==='geo'?new Cesium.NearFarScalar(3000000,1,40000000,.62):
      new Cesium.NearFarScalar(1400000,1,22000000,t.name.startsWith('МКС') ? .9:.7)
    const visibility=new Cesium.DistanceDisplayCondition(
      active && t.sat && props.following ? 3000000 : 0,
      t.layer==='geo'||t.altitude!=null?Infinity:59000000)
    const entity=viewer.entities.add({
      id:t.id,position:active&&t.sat?new Cesium.CallbackPositionProperty(()=>{
        const fixed=locate(t.sat!,sceneTime())?.fixed
        return fixed?new Cesium.Cartesian3(...fixed):position
      },false):position,
      orientation:rotation,
      model:vehicle?{uri:'/assets/space/'+t.model+'.glb',minimumPixelSize:92,maximumScale:45,
        lightColor:new Cesium.Color(3,3,3),distanceDisplayCondition:new Cesium.DistanceDisplayCondition(0,80000)}:undefined,
      billboard:{image:symbolUrl(targetSymbol(t),color,active),width:size,height:size,
        scaleByDistance:active?undefined:scale,
        heightReference:t.layer==='city'?Cesium.HeightReference.CLAMP_TO_GROUND:Cesium.HeightReference.NONE,
        disableDepthTestDistance:t.sat?0:100000,
        distanceDisplayCondition:vehicle?new Cesium.DistanceDisplayCondition(80000,59000000):visibility},
      label:active||t.name.startsWith('МКС')?{
        text:t.name.slice(0,40),font:'bold 14px sans-serif',showBackground:true,
        pixelOffset:new Cesium.Cartesian2(0,vehicle?-64:-26),disableDepthTestDistance:t.sat?0:100000,
        distanceDisplayCondition:visibility
      }:undefined
    })
    markers.set(t.id,entity)
  }
  viewer.scene.requestRender()
}
function orbitLine() {
  if(!viewer) return
  viewer.entities.removeById('orbit-line')
  const selected=props.targets.find(item=>item.id===props.selected)
  if(!selected?.sat||props.trail.length<2) return
  const points=props.trail.map(p=>new Cesium.Cartesian3(...p.fixed))
  viewer.entities.add({id:'orbit-line',polyline:{
    positions:new Cesium.CallbackProperty(()=>{
      const fixed=locate(selected.sat!,sceneTime())?.fixed
      if(fixed) points[0]=new Cesium.Cartesian3(...fixed)
      return points
    },false),arcType:Cesium.ArcType.NONE,
    show:new Cesium.CallbackProperty(()=>!station?.active || Cesium.Cartesian3.magnitude(viewer!.camera.position)>5000,false),
    width:2,material:new Cesium.PolylineDashMaterialProperty({color:Cesium.Color.YELLOW})
  }})
}
watch(()=>props.online,layers)
watch([mountedViewer,()=>props.mode,()=>props.language,()=>props.online],([v,mode,language,online],_,cleanup)=>{
  mapStatus.value=''
  if(!v)return
  const drawing=online&&mode!=='satellite'
  v.scene.globe.enableLighting=!drawing
  if(esri&&!props.ion.image)esri.show=!drawing||mode==='hybrid'
  if(drawing)cleanup(mountMap(v,mode,language,esri,s=>{mapStatus.value=s}))
  v.scene.requestRender()
})
watch(()=>props.targets,()=>{
  updateMarkers()
  const t=props.targets.find(item=>item.id===props.selected)
  if(station?.active && t?.sat && props.following) station.refresh(t)
})
watch(()=>props.trail,orbitLine)
watch([()=>props.selected,()=>props.following],([id,following],[previous])=>{
  if(!id||!following)station?.stop()
  if(id!==previous){
    if(swarm)syncSwarm()
    wake.length=0
    viewer?.entities.removeById('ship-track')
  }
  // Only selection and tracking change marker styling and position callbacks.
  for(const key of new Set([previous,id])){
    const marker=markers.get(key)
    if(!marker)continue
    viewer?.entities.remove(marker)
    markers.delete(key)
    geoPositions.delete(key)
  }
  updateMarkers()
  if(id!==previous)orbitLine()
})
function setup() {
  if(disposed || !host.value) return
  try {
    const v=viewer=new Cesium.Viewer(host.value,{
      skyBox:false,skyAtmosphere:new Cesium.SkyAtmosphere(),contextOptions:{webgl:{alpha:true}},
      baseLayer:false,baseLayerPicker:false,geocoder:false,timeline:false,animation:false,
      sceneModePicker:false,homeButton:false,navigationHelpButton:false,infoBox:false,
      fullscreenButton:false,selectionIndicator:false,scene3DOnly:true,requestRenderMode:true,
      maximumRenderTimeChange:Infinity,orderIndependentTranslucency:false,msaaSamples:1
    })
    document.addEventListener('visibilitychange',visibilityChanged)
    visibilityChanged()
    v.camera.moveStart.addEventListener(interactive)
    v.camera.moveEnd.addEventListener(interactive)
    const scene=v.scene
    scene.backgroundColor=Cesium.Color.TRANSPARENT
    scene.sun=new Cesium.Sun()
    scene.moon=new Cesium.Moon()
    scene.light=new Cesium.SunLight()
    scene.globe.enableLighting=true
    scene.globe.dynamicAtmosphereLighting=true
    scene.globe.dynamicAtmosphereLightingFromSun=true
    lighting()
    vehicles=trafficMarkers(v)
    atlas=atlasLayers(v,s=>emit('google',s))
    atlas.weather(props.weather)
    atlas.fronts(props.fronts)
    station=stationController(v,message=>modelStatus.value=message,()=>props.paused,(mode,factor)=>{
      onboard.value=mode
      emit('onboard',mode,factor)
      const show=!mode&&!distant.value
      v.entities.show=show
      if(vehicles)vehicles.collection.show=show
      if(swarm)swarm.show=show
    })
    mountedViewer.value=v
    // Fit the whole disc to the shorter side, including on ultrawide displays.
    const aspect=scene.canvas.clientWidth/Math.max(1,scene.canvas.clientHeight)
    if(aspect>0 && v.camera.frustum instanceof Cesium.PerspectiveFrustum && v.camera.frustum.fov) {
      const span=.84*Math.tan(v.camera.frustum.fov/2)*Math.min(aspect,1/aspect)
      homeHeight=Cesium.Ellipsoid.WGS84.maximumRadius*(Math.hypot(1,1/span)-1)
    }
    scene.globe.maximumScreenSpaceError=1.1
    scene.globe.tileLoadProgressEvent.addEventListener((count:number)=>{loading.value=count>0})
    v.camera.moveEnd.addEventListener(syncTerrain)
    scene.globe.baseColor=Cesium.Color.fromCssColorString('#163248')
    refreshClouds=atmosphere(v)
    scene.screenSpaceCameraController.minimumZoomDistance=350
    scene.screenSpaceCameraController.maximumZoomDistance=unit*18000
    scene.screenSpaceCameraController.enableLook=false
    scene.renderError.addEventListener(()=>emit('fallback'))
    v.camera.percentageChanged=.001
    scene.preRender.addEventListener(()=>{
      const r=Cesium.Cartesian3.magnitude(v.camera.positionWC)/unit
      const far=!onboard.value&&(r>=24 || !!arrival)
      if(far!==distant.value) {
        distant.value=far
        v.entities.show=!far&&!onboard.value
        if(vehicles)vehicles.collection.show=!far&&!onboard.value
        if(swarm)swarm.show=!far&&!onboard.value
        emit('far',far)
      }
      const earth=!!onboard.value||r<24 && (!arrival || arrival==='system' || !!travel)
      googleVisible.value=atlas?.visibility(earth)??false
      scene.globe.show=earth&&!googleVisible.value
      if(scene.sun)scene.sun.show=earth
      if(scene.moon)scene.moon.show=earth
      if(scene.skyAtmosphere) scene.skyAtmosphere.show=earth
    })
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
    move(overview,homeHeight,0)
    updateView()
    v.screenSpaceEventHandler.removeInputAction(Cesium.ScreenSpaceEventType.LEFT_DOUBLE_CLICK)
    v.screenSpaceEventHandler.setInputAction((e:{position:import('cesium').Cartesian2})=>{
      if(onboard.value)return
      const object=scene.pick(e.position)?.id
      const id=typeof object==='string'?object:object?.id
      if(id==='frost-sleigh'&&!sleighClose.value)return sleighView()
      if(!id && (!scene.globe.show||!v.camera.pickEllipsoid(e.position))) {
        const picked=stars.value?.pickAt(e.position.x,e.position.y)
        if(picked) return go(picked)
      }
      if(swarm&&typeof id==='string'&&/^l\d+$/.test(id))return emit('star',id)
      const t=props.targets.find(item=>item.id===id)
      if(t)emit('select',t)
      else if(!id&&!distant.value&&!sleighActive.value&&!station?.active){
        const ray=v.camera.getPickRay(e.position)
        const hit=(ray&&scene.globe.pick(ray,scene))||v.camera.pickEllipsoid(e.position)
        if(hit){
          const pos=Cesium.Cartographic.fromCartesian(hit)
          emit('location',[Cesium.Math.toDegrees(pos.longitude),Cesium.Math.toDegrees(pos.latitude)],v.camera.positionCartographic.height)
        }
      }
    },Cesium.ScreenSpaceEventType.LEFT_CLICK)
    v.imageryLayers.addImageryProvider(new Cesium.UrlTemplateImageryProvider({
      url:root+'Assets/Textures/NaturalEarthII/{z}/{x}/{reverseY}.jpg',
      tilingScheme:new Cesium.GeographicTilingScheme(),maximumLevel:2
    }))
    layers()
    syncSwarm()
    updateMarkers()
    orbitLine()
    emit('ready')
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
let stageProjection:ReturnType<typeof mountProjection>|undefined
watch([mountedViewer,()=>props.projection],([v,next],[,prev])=>{
  if(v&&next&&stageProjection&&prev?.media===next.media&&prev.station.id===next.station.id){
    stageProjection.update(next)
    return
  }
  stageProjection?.close()
  stageProjection=v&&next?mountProjection(v,next):undefined
})
onBeforeUnmount(()=>{
  stageProjection?.close()
  document.removeEventListener('visibilitychange',visibilityChanged)
  clearTimeout(idleTimer)
  atlas?.reset()
  releaseSleigh()
  station?.destroy()
  stopTravel()
  disposed=true
  ++generation
  viewer?.destroy()
  viewer=undefined
})
</script>
<template>
  <Space v-if="mountedViewer" ref="stars" :viewer="mountedViewer" :paused="paused" :google="googleVisible"/>
  <div class="earth" ref="host" @wheel="interactive();stopTravel();if(frost?.tv)emit('manual')" @pointerdown="interactive();stopTravel();if(!station?.active)emit('manual')"></div>
  <SatelliteControls v-if="onboard" @adjust="station?.adjust($event)" @zoom="scale" @reset="station?.resetCamera()"/>
  <SatelliteHud v-if="onboard&&mountedViewer&&hudTarget" :viewer="mountedViewer" :target="hudTarget" :zoom="lensZoom" :displacement="station?.displacement"/>
  <template v-if="!onboard">
  <FrostJourneyScene v-if="mountedViewer&&frost&&!distant" :viewer="mountedViewer" :route="frost.route" :frame="frost.frame" :close="sleighClose"/>
  <OrbitArchive v-if="mountedViewer&&archive&&!distant" :viewer="mountedViewer" v-model="report"/>
  <WeatherScene v-if="mountedViewer&&online" :viewer="mountedViewer" :frame="frame" :visible="!distant&&!googleVisible"
    @state="(key,value)=>emit('weatherState',key,value)"/>
  <SurfaceScene v-if="mountedViewer&&online&&surface&&!distant" :viewer="mountedViewer" :frame="surface"
    @fly="(p,h)=>emit('surfaceFly',p,h)"/>
  <NetworkScene v-if="mountedViewer&&online&&net&&(net.count||net.trace?.point)&&!distant" :viewer="mountedViewer" :net="net" @reserve="reserved=$event"/>
  <WorldScene v-if="mountedViewer&&online&&world?.count&&!distant" :viewer="mountedViewer" :world="world" :blocked="reserved" @reserve="worldBoxes=$event"/>
  <AirScene v-if="mountedViewer&&online&&airQuality?.active&&!distant" :viewer="mountedViewer" :air="airQuality" :blocked="[...reserved,...worldBoxes]"/>
  <OrbitCameraLayer v-if="mountedViewer&&online&&cameras&&!projection&&!distant" :viewer="mountedViewer" :stations="cameras"
    :active="openCameras" @pick="emit('road',$event)" @cluster="(s,h)=>emit('cluster',s,h)" v-slot="{pins,size,priority}">
    <OrbitCameraPreviews v-if="openCameras.length<2" :pins="pins" :size="size" :priority="priority"
      :selected="openCameras[0]" :preset="cameraPreset" :now="epoch" :live="cameraLive" @pick="emit('road',$event)"/>
  </OrbitCameraLayer>
  <OrbitCameraLayer v-if="mountedViewer&&online&&radios.length&&!projection&&!distant" radio :viewer="mountedViewer"
    :stations="radios" :active="stationId?[stationId]:[]" @pick="emit('tune',$event)" @cluster="(s,h)=>emit('surfaceFly',s.point,h)"
    v-slot="{pins,size}">
    <OrbitRadioLabels v-if="radioLabels" :pins="pins" :size="size" :selected="stationId" :track="radioTrack" :playing="radioPlaying"
      @pick="emit('tune',$event)"/>
  </OrbitCameraLayer>
  </template>
  <small v-if="googleVisible" class="google">Google Maps</small>
  <small v-else-if="!distant" class="source">{{modelStatus || mapStatus || ((mode==='map'?'OpenFreeMap':imagery+(mode==='hybrid'?' + OSM':''))+terrain+(loading?' · Загрузка…':''))}}</small>
</template>
<style scoped>
.google{position:absolute;bottom:40px;left:45%;background:#000b;padding:4px 8px;font:500 14px Arial,sans-serif;color:white}
.earth{position:absolute;inset:0;width:100%;height:100%}
.source{position:absolute;top:15px;right:18px;color:#c5dfea;text-shadow:0 1px 4px #000;pointer-events:none}
@media(max-width:800px){.source{top:40px;font-size:9px}}
</style>
