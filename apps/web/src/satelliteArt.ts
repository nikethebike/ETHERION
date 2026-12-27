import type {Cartesian3,Matrix4,Viewer} from 'cesium'
import type {Target} from './orbit'
import sheet from './satelliteViews.json'

declare const Cesium:typeof import('cesium')
const starts=sheet.rings.map((_,i)=>sheet.rings.slice(0,i).reduce((a,b)=>a+b,0))

export function satelliteClass(t:Target) {
  if(t.id==='s25544') return 'iss'
  if(t.id==='s48274') return 'tiangong'
  if(/\b(GOES|METEOSAT|HIMAWARI|FENGYUN|FY-?\d|ELEKTRO-L|ELECTRO|GEO-KOMPSAT|GK-2|INSAT-3D|MTG-|MSG-)/i.test(t.name)) return 'imaging'
  if(/^STARLINK/i.test(t.name)) return 'starlink'
  if(/\bR\/B\b|ROCKET BODY/i.test(t.name)) return 'debrisRB'
  if(/\bDEB\b/i.test(t.name)) return 'debrisFrag'
  return t.layer==='geo'?'telecom':'probes'
}

// God's Eye View stores the right hemisphere, measured from forward to aft.
// The local Cesium tracking frame has +Y to port.
function viewIndex(eye:Cartesian3) {
  const polar=Math.acos(Math.max(-1,Math.min(1,eye.z)))
  const azimuth=Math.atan2(Math.abs(eye.y),eye.x)
  let best=-Infinity,index=0
  for(let i=0;i<sheet.rings.length;i++) {
    const n=sheet.rings[i]-1
    const j=Math.round(azimuth*n/Math.PI)
    const theta=i*sheet.ringStepDeg*Math.PI/180
    const score=Math.cos(theta)*eye.z+Math.sin(theta)*Math.sin(polar)*Math.cos(azimuth-j*Math.PI/(n||1))
    if(score>best) {best=score;index=starts[i]+j}
  }
  return index
}

export function satelliteArt(v:Viewer,fail:()=>void) {
  const C=Cesium.Cartesian3
  const collection=new Cesium.BillboardCollection({scene:v.scene})
  v.scene.primitives.add(collection)
  const icon=collection.add({show:false,position:new C()})
  const image=new Image()
  let started=false,ready=false,last=''
  image.onerror=fail
  image.onload=()=>{
    ready=image.width===sheet.columns*sheet.cellPx && image.height===sheet.rows*sheet.cellPx
    if(!ready)fail()
    else v.scene.requestRender()
  }
  function draw(t:Target,frame:Matrix4,offset:Cartesian3) {
    if(!started) {
      started=true
      image.src='/assets/space/'+sheet.image
    }
    if(!ready) return
    const eye=C.normalize(offset,new C())
    const type=satelliteClass(t)
    const cell=sheet.subjects[type].first+viewIndex(eye)
    const flip=eye.y>0
    const key=cell+'-'+flip
    if(last!==key) {
      const size=sheet.cellPx
      const tile=document.createElement('canvas')
      tile.width=tile.height=size
      const ctx=tile.getContext('2d')!
      if(flip)ctx.setTransform(-1,0,0,1,size,0)
      ctx.drawImage(image,cell%sheet.columns*size,Math.floor(cell/sheet.columns)*size,
        size,size,0,0,size,size)
      icon.setImage(key,tile)
      last=key
    }
    // Transport the forward axis from the zenith to the eye, then project onto the screen.
    const k=eye.x/Math.max(1e-8,1+eye.z)
    const up=new C(1-eye.x*k,-eye.y*k,-eye.x)
    icon.rotation=Math.atan2(-C.dot(up,v.camera.right),C.dot(up,v.camera.up))
    icon.position=Cesium.Matrix4.getTranslation(frame,new C())
    icon.id=t.id
    const meters=C.magnitude(offset)
    const pixels=v.canvas.clientWidth*sheet.subjects[type].spanM/(meters*sheet.fill*1.155)
    icon.width=icon.height=Cesium.Math.clamp(pixels,52,112)
    icon.show=true
  }
  return {draw,hide(){icon.show=false},destroy(){
    image.onload=image.onerror=null
    v.scene.primitives.remove(collection)
  }}
}
