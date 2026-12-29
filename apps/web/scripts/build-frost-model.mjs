// Original low-poly holiday illustration. No third-party model or textures.
// Run from apps/web: node scripts/build-frost-model.mjs
import * as T from 'three'
import {GLTFExporter} from 'three/addons/exporters/GLTFExporter.js'
import {mkdir,writeFile} from 'node:fs/promises'
import {fileURLToPath} from 'node:url'
globalThis.FileReader ??= class {
  async readAsArrayBuffer(blob){
    this.result=await blob.arrayBuffer()
    this.onloadend?.()
  }
}
const root=new T.Group()
const palette={blue:0x165ca1,ice:0x3089bd,gold:0xe9bd60,white:0xffffff,skin:0xf5c598,brown:0x805034,dark:0x392c2a,red:0xcb293b,green:0x428656,silver:0xcad3dc}
const material=Object.fromEntries(Object.entries(palette).map(([k,color])=>[k,new T.MeshStandardMaterial({color,roughness:.8,metalness:k==='gold'?.22:0,flatShading:true})]))
const cube=new T.BoxGeometry(1,1,1),sphere=new T.SphereGeometry(1,12,8),cyl=new T.CylinderGeometry(1,1,1,10),cone=new T.ConeGeometry(1,1,12)
function mesh(geometry,color,p,s,r=[0,0,0]){
  const m=new T.Mesh(geometry,material[color]);m.position.set(...p);m.scale.set(...s);m.rotation.set(...r);root.add(m);return m
}
const box=(c,p,s,r)=>mesh(cube,c,p,s,r),ball=(c,p,s)=>mesh(sphere,c,p,s),column=(c,p,s,r)=>mesh(cyl,c,p,s,r)
function rod(color,a,b,radius){
  const u=new T.Vector3(...a),v=new T.Vector3(...b),dir=v.clone().sub(u)
  const m=column(color,u.clone().add(v).multiplyScalar(.5).toArray(),[radius,dir.length(),radius])
  m.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),dir.normalize())
}
// The sleigh faces +X. Gold runners and blue raised sides.
box('blue',[-3.4,.8,0],[4.2,.65,2.4])
box('ice',[-5.25,1.35,0],[.45,1.25,2.55],[0,0,.12])
for(const z of [-1.15,1.15]){
  box('blue',[-3.5,1.25,z],[3.9,.75,.19])
  rod('gold',[-5.35,1.65,z],[-1.45,1.65,z],.085)
  rod('gold',[-5.65,.12,z],[-1.45,.12,z],.08)
  rod('gold',[-1.45,.12,z],[-.9,.55,z],.08)
  rod('gold',[-.9,.55,z],[-.84,.85,z],.08)
  rod('silver',[-4.8,.12,z],[-4.4,.55,z],.07)
  rod('silver',[-2.25,.12,z],[-2.65,.55,z],.07)
}
// Ded Moroz: long blue robe, fur border, mittens, boots, white beard and hat.
ball('blue',[-3.3,1.67,0],[.68,.78,.62])
box('white',[-3.26,1.12,0],[1.24,.17,1.17])
ball('skin',[-3.24,2.46,0],[.36,.41,.35])
ball('white',[-2.98,2.20,0],[.25,.40,.30])
ball('white',[-3.06,2.43,0],[.15,.095,.31])
ball('blue',[-3.27,2.82,0],[.40,.26,.41])
ball('white',[-3.26,2.67,0],[.42,.09,.43])
ball('white',[-3.30,3.04,0],[.12,.12,.12])
for(const z of [-.23,.23]){ball('dark',[-2.96,2.52,z],[.045,.055,.05]);ball('dark',[-2.88,1.14,z],[.26,.14,.18])}
for(const z of [-.55,.55]){rod('blue',[-3.4,1.92,z],[-2.7,1.66,z],.18);ball('white',[-2.69,1.66,z],[.19,.17,.17])}
rod('silver',[-2.7,.98,.85],[-2.7,3.42,.85],.055)
ball('ice',[-2.7,3.48,.85],[.18,.18,.18])
// Sack and gifts.
ball('red',[-4.57,1.58,0],[.65,.76,.76])
ball('gold',[-4.58,2.32,0],[.19,.13,.19])
for(const [x,z,c] of [[-4.8,-.72,'green'],[-4.18,.72,'red'],[-4.95,.62,'ice']]){
  box(c,[x,1.15,z],[.55,.65,.5]);box('gold',[x,1.48,z],[.57,.045,.53]);box('gold',[x,1.17,z],[.09,.68,.52])
}
// Three stylised winter horses (troika). Shape, not animation.
for(const [x,z,color] of [[2.3,-1.7,'brown'],[3.2,0,'white'],[2.3,1.7,'brown']]){
  ball(color,[x,1.15,z],[1.07,.59,.42])
  rod(color,[x+.65,1.36,z],[x+1.1,2.0,z],.30)
  ball(color,[x+1.34,2.0,z],[.42,.29,.26])
  ball('dark',[x+1.59,1.95,z],[.18,.19,.24])
  for(const dz of [-.14,.14])mesh(cone,color,[x+1.07,2.34,z+dz],[.10,.25,.10])
  for(const dx of [-.68,.72])for(const dz of [-.27,.27]){
    const a=[x+dx,1.02,z+dz],b=[x+dx+(dx>0?.22:-.22),.46,z+dz],c=[x+dx+(dx>0?.48:-.48),.13,z+dz]
    rod(color,a,b,.10);rod(color,b,c,.08);box('dark',c,[.24,.16,.17])
  }
  rod('dark',[x-.9,1.25,z],[x-1.6,.65,z],.11)
  rod('red',[x-.72,1.16,z-.46],[x+.54,1.16,z-.46],.055)
  rod('red',[x-.72,1.16,z+.46],[x+.54,1.16,z+.46],.055)
  rod('gold',[x-.95,.93,z],[-1.15,1.05,z*.5],.027)
}
const glb=await new GLTFExporter().parseAsync(root,{binary:true})
const folder=fileURLToPath(new URL('../public/assets/models/',import.meta.url))
await mkdir(folder,{recursive:true})
await writeFile(folder+'frost-sleigh.glb',Buffer.from(glb))
console.log('Generated original frost-sleigh.glb',glb.byteLength,'bytes')
