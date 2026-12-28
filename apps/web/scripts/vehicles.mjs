// Original stylised models in metres. glTF +Y up, +Z forward.
import * as T from 'three'
import {GLTFExporter} from 'three/addons/exporters/GLTFExporter.js'
import {writeFile} from 'node:fs/promises'
globalThis.FileReader=class {
  async readAsArrayBuffer(blob){this.result=await blob.arrayBuffer();this.onloadend()}
}
const materials=new Map()
const white=0xe6edf2,navy=0x143050,blue=0x2368bf,amber=0xf5ab39,red=0xb43e2d,steel=0x8899aa
const cube=new T.BoxGeometry(),sphere=new T.SphereGeometry(1,24,16),tube=new T.CylinderGeometry(1,1,1,24)
let root
function part(geometry,color,x,y,z,w,h,d){
  if(!materials.has(color))materials.set(color,new T.MeshStandardMaterial({color,metalness:.16,roughness:.5}))
  const mesh=new T.Mesh(geometry,materials.get(color))
  mesh.position.set(x,y,z);mesh.scale.set(w,h,d)
  root.add(mesh)
  return mesh
}
const box=(...args)=>part(cube,...args)
const oval=(...args)=>part(sphere,...args)
function plane(kind){
  const prop=kind==='prop'
  oval(white,0,0,0,2,2,19)
  oval(navy,0,.55,16.9,.95,.42,1.15)
  box(blue,0,2.4,-15,.36,6,3.8).rotation.x=-.48
  box(amber,0,4.7,-16.3,.4,.6,3)
  for(const s of [-1,1]){
    for(let i=-11;i<14;i++)oval(navy,s*1.94*Math.sqrt(1-i*i/361),.42,i,.12,.19,.15)
    box(steel,s*9,prop?1.3:0,-1,18,.48,4.2).rotation.y=s*(prop?.05:.39)
    box(blue,s*17.1,.64,prop?-1.8:-4.3,.24,1.7,1.5).rotation.z=-s*.32
    box(white,s*3.8,1,-14,8,.35,2.1).rotation.y=s*.35
    for(const n of kind==='wide'?[6,11]:[6]){
      const z=prop?1:4-n*.4
      oval(blue,s*n,-1,z,1.14,1.14,2.7)
      oval(navy,s*n,-1,z+2,.85,.85,.45)
      if(prop)box(navy,s*n,-1,z+2.7,.28,5,.24).rotation.z=.62
    }
  }
  root.scale.setScalar(prop?.68:kind==='wide'?1.65:1)
}
function ship(kind){
  box(navy,0,3,-10,28,8,142)
  oval(navy,0,3,61,14,4,30)
  box(steel,0,7,-10,27,1,141)
  oval(steel,0,7,60,13.5,.5,28)
  box(red,0,1,-10,28.2,2,142)
  const ferry=kind==='ferry'
  box(white,0,15,ferry?0:-56,22,17,ferry?112:20)
  for(let i=0;i<4;i++)box(navy,0,12+i*3,ferry?0:-56,22.2,1.3,ferry?112.5:21)
  box(white,0,25,ferry?46:-54,26,4,10)
  box(navy,0,26,ferry?46:-54,26.4,1.6,10.4)
  box(amber,0,24,ferry?-10:-66,6,10,7)
  box(white,0,30,ferry?46:-54,.6,10,.6)
  if(kind==='cargo')for(let j=0;j<8;j++)for(let i=-2;i<=2;i++)
    box([red,blue,amber,white,navy][(j*3+i+5)%5],i*5,12,j*13-36,4.75,9,12.4)
  if(kind==='tanker'){
    box(red,0,8,12,24,1,106)
    for(let i=-1;i<=1;i++)box(white,i*4,9,12,.8,1,106)
    for(let i=0;i<7;i++)box(steel,0,10,i*14-30,20,1,1)
  }
  if(kind==='vessel')root.scale.set(.4,.42,.29)
}
function sat(kind){
  const science=kind==='science',nav=kind==='galileo'
  part(tube,science?steel:amber,0,0,0,1.3,science?6:2.5,1.3)
  part(tube,nav?white:navy,0,-1.3,0,1.2,.6,1.2)
  if(science)part(tube,navy,0,3,0,1.22,.15,1.22)
  if(kind==='resource')oval(navy,0,-1.6,0,.75,.9,.75)
  if(kind==='meteo')oval(white,0,1.6,0,1.8,.37,1.8)
  for(const s of [-1,1]){
    box(steel,2*s,0,0,2,.14,.14)
    for(let i=0;i<(nav?5:3);i++){
      box(steel,s*(2.6+i*1.1),0,0,1.08,.09,2.2)
      for(const z of [-.54,.54])box(0x22428a,s*(2.6+i*1.1),0,z,1.01,.12,1.02)
    }
    if(nav)box(white,s,1.8,0,.08,2,.08)
  }
}
for(const [make,types] of [[plane,['jet','wide','prop']],[ship,['cargo','ferry','tanker','vessel']],[sat,['science','resource','meteo','galileo']]]){
  for(const name of types){
    root=new T.Group();root.name=name;make(name)
    const glb=await new GLTFExporter().parseAsync(root,{binary:true})
    await writeFile(new URL('../public/assets/space/'+name+'.glb',import.meta.url),new Uint8Array(glb))
  }
}
