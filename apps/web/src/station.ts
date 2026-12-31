import {locate,type Target} from './orbit'
import {satelliteArt} from './satelliteArt'
import type {Viewer,Model,Matrix4,Cartesian3} from 'cesium'
declare const Cesium:typeof import('cesium')

export function stationModel(id:string) {
  const family=({w:'meteo',r:'resource',n:'science',e:'galileo'} as Record<string,string>)[id[0]]
  return family??(id==='s25544'?'iss':id==='s48274'?'tiangong':/^g\d+$/.test(id)?'geo':undefined)
}

// Local axes in the Cesium Z-up model frame: forward, port and zenith.
function orbitalFrame(t:Target,now:number) {
  const C=Cesium.Cartesian3
  const p=locate(t.sat!,now),q=locate(t.sat!,now+500)
  if(!p||!q) return
  const position=new C(...p.fixed)
  const up=C.normalize(position,new C())
  const tangent=C.subtract(new C(...q.fixed),position,new C())
  // Recover the inertial along-track direction even for a stationary ground track.
  tangent.x-=position.y*7.292115e-5*.5
  tangent.y+=position.x*7.292115e-5*.5
  const port=C.normalize(C.cross(up,tangent,new C()),new C())
  const forward=C.cross(port,up,new C())
  const basis=Cesium.Matrix3.fromArray([forward.x,forward.y,forward.z,port.x,port.y,port.z,up.x,up.y,up.z])
  return Cesium.Matrix4.fromRotationTranslation(basis,position)
}

function illuminate(model:Model,frame:Matrix4,solar:Cartesian3,iss:boolean) {
  const C=Cesium.Cartesian3,M=Cesium.Matrix4
  const position=M.getTranslation(frame,new C())
  const axial=C.dot(position,solar)
  const separation=C.magnitude(C.cross(position,solar,new C()))
  const sunlit=axial>=0?1:Cesium.Math.clamp((separation-6330000)/85000,0,1)
  // Soft eclipse transition with a cool fill from Earth.
  model.lightColor=new C(.35+3.4*sunlit,.42+3.25*sunlit,.57+3.05*sunlit)
  const local=M.multiplyByPointAsVector(M.inverseTransformation(frame,new M()),solar,new C())
  const turn=(name:string,angle:number,axis:'X'|'Z')=>{
    const node=model.getNode(name)
    if(!node) return
    const rotation=axis==='X'?Cesium.Matrix3.fromRotationX(angle):Cesium.Matrix3.fromRotationZ(angle)
    node.matrix=M.multiplyByMatrix3(node.originalMatrix,rotation,new M())
  }
  const pitch=Math.atan2(local.x,local.z)
  if(iss) {
    for(const side of ['PORT','STBD']) turn(side+'_ALPHA_ROT',pitch,'X')
  } else {
    for(const s of [-1,1]) {
      turn('Core_'+s,pitch,'X')
      for(const wing of [-1,1]) turn('Wing_'+s+'_'+wing,Math.atan2(-local.y,local.z),'Z')
    }
  }
}

export type CameraDelta={yaw?:number,pitch?:number,roll?:number,right?:number,up?:number,forward?:number}
export type SatelliteView='forward'|'down'
export function stationController(v:Viewer,report:(message:string)=>void,paused:()=>boolean,
  onView:(mode?:SatelliteView,zoom?:number)=>void) {
  const timeMs=()=>Cesium.JulianDate.toDate(v.clock.currentTime).getTime()
  const C=Cesium.Cartesian3,M=Cesium.Matrix4
  let target:Target|undefined
  let model:Model|undefined
  let first=true,overview=false,revision=0
  let lastLight=0
  const controls=v.scene.screenSpaceCameraController
  let localModel=false
  const art=satelliteArt(v,()=>report('Атлас ракурсов недоступен'))
  let view:SatelliteView|undefined
  let savedFov=0,savedInputs=true,magnification=1
  // The displacement and orientation stay in the moving orbital frame.
  const Q=Cesium.Quaternion
  const rotation=Q.clone(Q.IDENTITY)
  const offset=new C()
  const localDirection=new C(),localUp=new C(),localRight=new C()
  let travelScale=0,angularScale=1
  function resetPose(){
    Q.clone(Q.IDENTITY,rotation)
    C.clone(C.ZERO,offset)
    v.scene.requestRender()
  }
  function adjust({yaw=0,pitch=0,roll=0,right=0,up=0,forward=0}:CameraDelta){
    if(!view)return
    for(const [axis,angle] of [[localUp,-yaw*angularScale],[localRight,pitch*angularScale],[localDirection,roll]] as const){
      if(angle)Q.multiply(Q.fromAxisAngle(axis,angle),rotation,rotation)
    }
    Q.normalize(rotation,rotation)
    const step=travelScale/Math.max(1,magnification)
    C.add(offset,C.multiplyByScalar(localRight,right*step,new C()),offset)
    C.add(offset,C.multiplyByScalar(localUp,up*step,new C()),offset)
    C.add(offset,C.multiplyByScalar(localDirection,forward*step,new C()),offset)
    v.scene.requestRender()
  }
  function leaveView(){
    if(!view)return
    view=undefined
    if(v.camera.frustum instanceof Cesium.PerspectiveFrustum)v.camera.frustum.fov=savedFov
    controls.enableInputs=savedInputs
    onView()
  }
  function observe(frame:Matrix4,mode:SatelliteView){
    const camera=v.camera
    const position=M.getTranslation(frame,new C())
    const radius=Cesium.Ellipsoid.WGS84.maximumRadius
    const limb=Math.asin(Math.min(1,radius/C.magnitude(position)))
    const lens=camera.frustum
    let vertical=Math.PI/3
    if(lens instanceof Cesium.PerspectiveFrustum){
      // Frame the entire Earth from high orbits. Zoom only changes the lens.
      const fit=2*Math.atan(Math.tan(Math.min(1.48*limb,.78))*Math.max(1,lens.aspectRatio??1))
      const base=Math.tan(Math.min(fit,1.35)/2)
      const aspect=Math.max(1,lens.aspectRatio??1)
      // Keep the optical axis fixed when only the focal length changes.
      vertical=2*Math.atan(base/aspect)
      lens.fov=2*Math.atan(base/magnification)
      angularScale=lens.fovy??vertical
    }
    const tilt=mode==='forward'?Math.max(0,limb-vertical*.23):0
    const sin=Math.sin(tilt),cos=Math.cos(tilt)
    const basis=Cesium.Matrix3.fromQuaternion(rotation)
    Cesium.Matrix3.multiplyByVector(basis,new C(sin,0,-cos),localDirection)
    Cesium.Matrix3.multiplyByVector(basis,new C(cos,0,sin),localUp)
    C.cross(localDirection,localUp,localRight)
    const height=Cesium.Cartographic.fromCartesian(position).height
    travelScale=Math.min(5000000,Math.max(0,height*.5))
    const distance=C.magnitude(offset)
    if(distance>travelScale)C.multiplyByScalar(offset,travelScale/distance,offset)
    M.multiplyByPoint(frame,offset,position)
    const direction=M.multiplyByPointAsVector(frame,localDirection,new C())
    const up=M.multiplyByPointAsVector(frame,localUp,new C())
    // Preserve the orbital basis. Cesium's heading/pitch/roll conversion
    // discards roll near vertical, tilting geocentric nadir off axis.
    C.clone(position,camera.position)
    C.clone(direction,camera.direction)
    C.clone(up,camera.up)
    C.cross(direction,up,camera.right)
  }
  function stop() {
    if(!target) return
    leaveView()
    revision++
    target=undefined
    art.hide()
    if(model) v.scene.primitives.remove(model)
    model=undefined
    v.camera.lookAtTransform(M.IDENTITY)
    controls.minimumZoomDistance=350
    report('')
    v.scene.requestRender()
  }
  function update() {
    if(!target) return
    const now=timeMs()
    const frame=orbitalFrame(target,now)
    if(!frame) return stop()
    if(view){
      observe(frame,view)
      v.scene.requestRender()
      return
    }
    const filename=stationModel(target.id)
    const range=filename==='iss'?155:filename==='geo'?(localModel?34:210):filename==='tiangong'?95:filename?18:65
    const close=filename==='geo'?new C(range*.2,-range*.28,range*1.25):new C(range*.64,-range,range*.55)
    const offset=first?(overview?new C(-1600000,-3800000,7600000):close):C.clone(v.camera.position)
    first=false
    v.camera.lookAtTransform(frame,offset)
    const distance=C.magnitude(offset)
    if(distance<3000000 && (!filename || (filename==='geo'&&!localModel) || distance>1200)) {
      art.draw(target,frame,offset)
    } else art.hide()
    if(model) {
      model.show=distance<=1200
      model.modelMatrix=frame
      if(model.ready && (!lastLight || (!paused() && Math.abs(now-lastLight)>250))) {
        const time=v.clock.currentTime
        const fixed=Cesium.Transforms.computeIcrfToFixedMatrix(time)??Cesium.Transforms.computeTemeToPseudoFixedMatrix(time)
        const sun=Cesium.Simon1994PlanetaryPositions.computeSunPositionInEarthInertialFrame(time)
        const solar=Cesium.Matrix3.multiplyByVector(fixed,sun,new C())
        illuminate(model,frame,C.normalize(solar,solar),filename==='iss')
        lastLight=now
      }
    }
    v.scene.requestRender()
  }
  const off=v.scene.preUpdate.addEventListener(update)
  function track(t:Target,wide=false,useLocal=false,mode?:SatelliteView) {
    if(mode){
      if(!view){
        stop()
        v.camera.lookAtTransform(M.IDENTITY)
        savedInputs=controls.enableInputs
        if(v.camera.frustum instanceof Cesium.PerspectiveFrustum)savedFov=v.camera.frustum.fov??Math.PI/3
        controls.enableInputs=false
        magnification=1
      }
      resetPose()
      target=t
      view=mode
      onView(view,magnification)
      update()
      return
    }
    if(view)stop()
    if(target?.id===t.id && localModel===useLocal) {
      target=t
      first=true
      overview=wide
      update()
      return
    }
    stop()
    localModel=useLocal
    target=t
    first=true
    overview=wide
    lastLight=0
    controls.minimumZoomDistance=t.layer==='geo'?14:/^s(25544|48274)$/.test(t.id)?65:5
    update()
    const file=stationModel(t.id)
    if(!file || (file==='geo'&&!localModel)) return
    const id=++revision
    report('Загрузка 3D-модели…')
    Cesium.Model.fromGltfAsync({
      url:'/assets/space/'+file+'.glb',id:t.id,modelMatrix:orbitalFrame(t,timeMs()),
      // Orbital lighting is computed above. Avoid scheduling environment cube
      // passes that can outlive a model when the user changes targets.
      environmentMapOptions:{enabled:false},
      allowPicking:true,enableVerticalExaggeration:false
    }).then(m=>{
      if(id!==revision||v.isDestroyed()) {m.destroy();return}
      model=v.scene.primitives.add(m)
      m.readyEvent.addEventListener(()=>{if(id===revision)report('')})
      m.errorEvent.addEventListener(()=>{if(id===revision)report('Не удалось отобразить модель')})
      v.scene.requestRender()
    }).catch(()=>{if(id===revision)report('Модель недоступна')})
  }
  function zoom(factor:number){
    magnification=Cesium.Math.clamp(magnification*factor,.5,24)
    v.scene.requestRender()
    return magnification
  }
  function resetCamera(){
    if(!view)return
    resetPose()
    magnification=1
    onView(view,magnification)
  }
  return {track,stop,zoom,adjust,resetCamera,displacement:()=>C.magnitude(offset),refresh(t:Target){if(t.id===target?.id)target=t},get active(){return !!target},destroy(){off();stop();art.destroy()}}
}
