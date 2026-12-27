import * as T from 'three'
import {GLTFExporter} from 'three/addons/exporters/GLTFExporter.js'
import {writeFile} from 'node:fs/promises'

// The exporter uses FileReader even for a texture-free GLB.
globalThis.FileReader=class {
  async readAsArrayBuffer(blob) {
    this.result=await blob.arrayBuffer()
    this.onloadend()
  }
}
const station=new T.Group()
station.name='Tiangong'
const metal=new T.MeshStandardMaterial({color:0xe7e6df,metalness:.27,roughness:.52})
const graphite=new T.MeshStandardMaterial({color:0x505664,metalness:.4})
const gold=new T.MeshStandardMaterial({color:0xba873d,metalness:.36})
const cell=new T.MeshStandardMaterial({color:0x283e80,metalness:.26,roughness:.42})
const grid=new T.MeshStandardMaterial({color:0x859ad4})
const box=new T.BoxGeometry()
const tube=new T.CylinderGeometry(1,1,1,40)
function part(parent,shape,mat,x,y,z,w,h,d) {
  const mesh=new T.Mesh(shape,mat)
  mesh.position.set(x,y,z)
  mesh.scale.set(w,h,d)
  parent.add(mesh)
  return mesh
}
// glTF metres: +Y zenith, +Z along track, +X port.
function moduleHull(name,x,z,r,len,turn=0) {
  const hull=new T.Group()
  hull.name=name
  hull.position.set(x,0,z)
  hull.rotation.y=turn
  station.add(hull)
  const barrel=(p,width,radius,mat)=>part(hull,tube,mat,0,0,p,radius,width,radius).rotation.x=Math.PI/2
  barrel(0,len,r,metal)
  for(const sign of [-1,1]) {
    barrel(sign*len*.44,.34,r+.04,graphite)
    barrel(sign*len*.5,.6,r*.85,gold)
    barrel(sign*(len*.5+.38),.36,r*.58,graphite)
  }
  for(let i=0;i<8;i++){
    const a=i*Math.PI/4
    part(hull,box,metal,Math.sin(a)*r,Math.cos(a)*r,0,.24,.21,len*.78)
  }
}
moduleHull('Tianhe',0,-2,2.1,14.4)
moduleHull('Docking node',0,6.8,1.8,2.6)
for(const s of [-1,1]) {
  moduleHull(s<0?'Wentian':'Mengtian',s*10.1,6.8,2.05,16.3,Math.PI/2)
  for(const side of [-1,1]) {
    const wing=new T.Group()
    wing.name='Wing_'+s+'_'+side
    wing.position.set(s*17.4,0,6.8+side*2)
    station.add(wing)
    part(wing,box,graphite,0,0,side*13.5,.19,.19,27)
    for(let i=0;i<10;i++) {
      const z=side*(2.5+i*2.52)
      part(wing,box,cell,0,0,z,4.35,.08,2.42)
      part(wing,box,grid,0,0,z,4.38,.1,.036)
      for(const x of [-2.18,0,2.18]) part(wing,box,gold,x,0,z,.05,.12,2.5)
    }
  }
  const main=new T.Group()
  main.position.set(2*s,0,-6.8)
  main.name='Core_'+s
  station.add(main)
  for(let j=0;j<6;j++) {
    part(main,box,cell,s*(1.3+2*j),0,0,1.95,.1,3.8)
    part(main,box,gold,s*(1.3+2*j),0,0,2,.15,.07)
  }
}
moduleHull('Tianzhou',0,-14.5,1.63,9.5)
moduleHull('Shenzhou',0,12.7,1.26,8.2)
const bytes=await new GLTFExporter().parseAsync(station,{binary:true})
await writeFile(new URL('../public/assets/space/tiangong.glb',import.meta.url),new Uint8Array(bytes))

// Generic GEO bus for catalogue objects without an individual model.
const geo=new T.Group()
geo.name='GEO'
part(geo,box,gold,0,0,0,3.2,3.5,3.6)
part(geo,box,metal,0,1.8,0,3.3,.25,3.7)
for(const side of [-1,1]) {
  const wing=new T.Group()
  wing.position.x=side*1.6
  wing.name='Core_'+side
  geo.add(wing)
  part(wing,box,graphite,side*6.2,0,0,12.4,.15,.15)
  for(let i=0;i<5;i++) {
    const x=side*(2.5+2.25*i)
    part(wing,box,cell,x,0,0,2.18,.08,3.6)
    for(let j=-2;j<=2;j++) part(wing,box,grid,x,0,j*.63,2.18,.1,.025)
  }
  const dish=part(geo,new T.SphereGeometry(1,36,16),metal,side*2,-1.9,0,1.6,.38,1.6)
  dish.rotation.z=side*.3
  part(geo,tube,graphite,side*2,-2.5,0,.09,1.65,.09)
}
const bus=await new GLTFExporter().parseAsync(geo,{binary:true})
await writeFile(new URL('../public/assets/space/geo.glb',import.meta.url),new Uint8Array(bus))
