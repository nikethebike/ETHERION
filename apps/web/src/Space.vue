<script setup lang="ts">
import {onMounted,onBeforeUnmount,ref,watch} from 'vue'
import * as T from 'three'
import type {Viewer} from 'cesium'
import {bodies,unit} from './space'
import {createSky} from './sky'

const props=defineProps<{viewer:Viewer,paused:boolean,google:boolean}>()
const canvas=ref<HTMLCanvasElement>()
const error=ref('')
let cleanup=()=>{}
let pick=(x:number,y:number):string|undefined=>undefined
defineExpose({pickAt:(x:number,y:number)=>pick(x,y)})
onBeforeUnmount(()=>cleanup())

function glowMap() {
  const c=document.createElement('canvas')
  c.width=c.height=256
  const ctx=c.getContext('2d')!
  const g=ctx.createRadialGradient(128,128,0,128,128,128)
  for(const [r,a] of [[0,1],[.12,.85],[.23,.38],[.4,.11],[.65,.03],[1,0]])
    g.addColorStop(r,'rgba(255,255,255,'+a+')')
  ctx.fillStyle=g
  ctx.fillRect(0,0,256,256)
  return new T.CanvasTexture(c)
}

function start(el:HTMLCanvasElement) {
  const renderer=new T.WebGLRenderer({canvas:el,antialias:true,powerPreference:'low-power'})
  // Bound the background buffer independently of Cesium and the UI.
  const pixelRatio=(w:number,h:number)=>Math.min(1.5,devicePixelRatio,Math.sqrt(3_000_000/(w*h)))
  const scene=new T.Scene()
  const camera=new T.PerspectiveCamera(42,1,.025,1800)
  const loader=new T.TextureLoader()
  const glow=glowMap()
  const maps=[glow as T.Texture]
  function texture(file:string) {
    const t=loader.load('/assets/space/'+file,()=>{if(!props.viewer.isDestroyed()) props.viewer.scene.requestRender()},undefined,()=>{error.value='Не удалось загрузить часть текстур'})
    t.colorSpace=T.SRGBColorSpace
    maps.push(t)
    return t
  }
  const sky=createSky(props.viewer,()=>{error.value='Не удалось загрузить каталог или панораму'})
  scene.add(sky.group)
  const system=new T.Group(), spiral=new T.Group(), deep=new T.Group()
  scene.add(system,spiral,deep)
  function halo(parent:T.Object3D,color:number,size:number,intensity:number) {
    const sprite=new T.Sprite(new T.SpriteMaterial({map:glow,color,transparent:true,opacity:intensity,
      blending:T.AdditiveBlending,depthWrite:false}))
    sprite.scale.setScalar(size)
    parent.add(sprite)
    return sprite
  }
  system.add(new T.AmbientLight(0xb6cdfc,.31),new T.PointLight(0xfff1de,2.4,0,0))
  const corona=halo(system,0xff721b,44,1)
  const flare=halo(system,0xffb429,25,.94)
  const unitSphere=new T.SphereGeometry(1,72,48)
  const objects=new Map<string,T.Mesh>()
  const orbitLines=new T.Group()
  system.add(orbitLines)
  const orbitMaterial=new T.LineBasicMaterial({color:0x8db6de,transparent:true,opacity:.23,depthWrite:false})
  for(const b of bodies) {
    const surface=b.id==='sun'?new T.MeshBasicMaterial({color:new T.Color(2,1.42,1)})
      :new T.MeshStandardMaterial({roughness:1})
    const mesh=new T.Mesh(unitSphere,surface)
    mesh.scale.setScalar(b.radius)
    mesh.rotation.order='ZXY'
    mesh.rotation.z=T.MathUtils.degToRad(-b.tilt)
    mesh.name=b.id
    mesh.position.set(Math.cos(b.angle)*b.orbit,0,Math.sin(b.angle)*b.orbit)
    if(b.id==='moon') mesh.position.add(objects.get('earth_daymap')!.position)
    objects.set(b.id,mesh)
    system.add(mesh)
    if(b.orbit) {
      const points=Array.from({length:256},(_,i)=>new T.Vector3(Math.cos(i*Math.PI/128)*b.orbit,0,Math.sin(i*Math.PI/128)*b.orbit))
      const line=new T.LineLoop(new T.BufferGeometry().setFromPoints(points),orbitMaterial)
      if(b.id==='moon') line.position.copy(objects.get('earth_daymap')!.position)
      orbitLines.add(line)
    }
    if(b.id==='saturn') {
      const ring=new T.RingGeometry(1.15,2.28,192)
      const pos=ring.attributes.position
      for(let i=0;i<pos.count;i++) ring.attributes.uv.setXY(i,(Math.hypot(pos.getX(i),pos.getY(i))-1.15)/1.13,.5)
      const rings=new T.Mesh(ring,new T.MeshBasicMaterial({transparent:true,
        side:T.DoubleSide,depthWrite:false,opacity:.92}))
      rings.rotation.x=Math.PI/2
      mesh.add(rings)
    }
  }

  function loadSystem(){
    for(const mesh of objects.values()){
      const material=mesh.material as T.MeshBasicMaterial|T.MeshStandardMaterial
      material.map=texture(mesh.name+'.jpg')
      material.needsUpdate=true
    }
    const ring=objects.get('saturn')!.children[0] as T.Mesh<T.RingGeometry,T.MeshBasicMaterial>
    ring.material.map=texture('ring.png')
    ring.material.needsUpdate=true
    particles(system,3500,false)
  }

  // A seeded star field, with a warmer bulge and four trailing arms.
  let seed=714
  const rand=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)
  function particles(parent:T.Group,n:number,disk:boolean,size=1.4) {
    const xyz=[],rgb=[]
    for(let i=0;i<n;i++) {
      const r=disk?53*rand()**1.35:19+rand()*2.2
      const spread=rand()+rand()+rand()-1.5
      const a=disk?i%4*Math.PI/2+Math.log(1+r*.22)*3.1+spread*(i%3?.48:2.4):rand()*Math.PI*2
      const height=disk?(.75+5*Math.exp(-r*.15))*(rand()+rand()-1):spread*.46
      xyz.push(Math.cos(a)*r,height,Math.sin(a)*r)
      const color=new T.Color(disk?(r<9?0xffcd93:i%9===0?0xffbdf0:0x85bcff):0xceac8f)
      color.multiplyScalar((.2+rand()**3)*(disk?1-r/68:1))
      rgb.push(color.r,color.g,color.b)
    }
    const geo=new T.BufferGeometry()
    geo.setAttribute('position',new T.Float32BufferAttribute(xyz,3))
    geo.setAttribute('color',new T.Float32BufferAttribute(rgb,3))
    parent.add(new T.Points(geo,new T.PointsMaterial({map:glow,size:disk?size:.22,
      vertexColors:true,transparent:true,blending:T.AdditiveBlending,depthWrite:false})))
  }
  function loadGalaxy(){
    particles(spiral,68000,true,9.8)
    halo(spiral,0xffb876,47,.85)
    halo(spiral,0xffeed9,18,1)
    for(let i=0;i<60;i++) {
      const nebula=halo(spiral,i%3?0x688cff:0xff68ba,12+rand()*12,.14)
      const r=9+rand()*33,a=i%4*Math.PI/2+Math.log(1+r*.22)*3.1
      nebula.position.set(r*Math.cos(a),0,r*Math.sin(a))
    }
    // Share each small galaxy's geometry across the cluster.
    const island=new T.Group()
    particles(island,4200,true,2.1)
    halo(island,0xffdb9c,45,1)
    const palettes=[0xffbb86,0x93bdff,0xd7baff,0xffdb9c]
    for(let i=0;i<52;i++) {
      const galaxyModel=island.clone()
      const angle=i*2.4,r=i===0?0:62+rand()*137
      galaxyModel.position.set(r*Math.cos(angle),i===0?0:rand()*90-45,r*Math.sin(angle))
      galaxyModel.rotation.set(rand()*2,rand()*6,rand()*2)
      const scale=i===0 ? .64 : .04+rand()*.19
      galaxyModel.scale.setScalar(scale)
      // Three.js point sizes are in screen units, independent of the parent scale.
      const stars=galaxyModel.children[0] as T.Points<T.BufferGeometry,T.PointsMaterial>
      stars.material=stars.material.clone()
      stars.material.size=scale*5.4*34
      stars.material.opacity=scale*.75
      stars.material.color.setHex(palettes[i%4])
      galaxyModel.position.y=i===0?0:Math.sign(galaxyModel.position.y)*Math.min(15,Math.abs(galaxyModel.position.y))
      deep.add(galaxyModel)
    }
    const dust=[],tints=[]
    for(let i=0;i<18000;i++) {
      const a=rand()*6.28,r=30+rand()*186
      const clump=Math.sin(6*a+r*.065)
      dust.push(r*Math.cos(a),clump*35+(rand()+rand()-1)*31,r*Math.sin(a))
      tints.push(.44,.55,.88)
    }
    const field=new T.BufferGeometry()
    field.setAttribute('position',new T.Float32BufferAttribute(dust,3))
    field.setAttribute('color',new T.Float32BufferAttribute(tints,3))
    deep.add(new T.Points(field,new T.PointsMaterial({size:88,map:glow,vertexColors:true,
      transparent:true,blending:T.AdditiveBlending,depthWrite:false})))
  }


  const earth=objects.get('earth_daymap')!
  system.position.copy(earth.position).negate()
  const ray=new T.Raycaster()
  pick=(x,y)=>{
    if(!system.visible) return
    ray.setFromCamera(new T.Vector2(x/el.clientWidth*2-1,1-y/el.clientHeight*2),camera)
    const hit=ray.intersectObjects([...objects.values()].filter(o=>o.visible),false)[0]
    return hit?.object.name
  }
  const viewer=props.viewer
  const sceneCamera=viewer.camera
  const direction=new T.Vector3()
  let timer=0,elapsed=0,last=0
  function animate(){
    timer=0
    if(document.hidden||props.paused)return
    sync()
  }
  function sync() {
    if(document.hidden)return
    const now=performance.now()
    const w=el.clientWidth,h=el.clientHeight
    if(!w||!h) return
    const ratio=pixelRatio(w,h)
    if(ratio!==renderer.getPixelRatio())renderer.setPixelRatio(ratio)
    if(el.width!==Math.floor(w*ratio)||el.height!==Math.floor(h*ratio)) renderer.setSize(w,h,false)
    const p=sceneCamera.positionWC,d=sceneCamera.directionWC,u=sceneCamera.upWC
    camera.position.set(p.y,p.z,p.x).divideScalar(unit)
    camera.up.set(u.y,u.z,u.x)
    camera.lookAt(direction.set(d.y,d.z,d.x).add(camera.position))
    camera.aspect=w/h
    camera.fov=T.MathUtils.radToDeg(('fovy' in sceneCamera.frustum && sceneCamera.frustum.fovy)||Math.PI/3)
    const range=camera.position.length()
    camera.near=Math.max(.005,range*.0001)
    camera.far=Math.max(1800,range*3)
    camera.updateProjectionMatrix()
    sky.update(camera.position)
    // Keep the real Cesium surface at the origin until the disc is small.
    earth.visible=!viewer.scene.globe.show&&!props.google
    const wide=earth.visible?1:T.MathUtils.smoothstep(range,6,20)
    for(const b of bodies) {
      if(b.id==='earth_daymap') continue
      const base=b.id==='moon' ? .66 : .36
      objects.get(b.id)!.scale.setScalar(b.radius*T.MathUtils.lerp(base,1,wide))
    }
    const lightScale=T.MathUtils.lerp(.36,1,wide)
    corona.scale.setScalar((44+Math.sin(elapsed*1.7)*1.3)*lightScale)
    flare.scale.setScalar(25*lightScale)
    system.visible=earth.visible && range<500
    orbitLines.visible=range>8
    orbitMaterial.opacity=T.MathUtils.smoothstep(range,8,35)*.28
    spiral.visible=range>135 && range<5000
    spiral.scale.setScalar(7)
    deep.visible=range>1400
    deep.scale.setScalar(34)
    if(system.visible&&!system.userData.loaded){
      loadSystem()
      system.userData.loaded=true
    }
    if((spiral.visible||deep.visible)&&!spiral.children.length)loadGalaxy()
    const animated=!props.paused&&(system.visible||spiral.visible||deep.visible)
    if(animated){
      const dt=Math.min(.1,(now-last)/1000)
      elapsed+=dt
      for(const b of bodies)objects.get(b.id)!.rotation.y+=dt*.04*b.spin
      spiral.rotation.y+=dt*.022
      deep.rotation.y+=dt*.014
    }
    last=now
    renderer.render(scene,camera)
    // Cesium already synchronizes camera moves. Only animate visible bodies between renders.
    clearTimeout(timer)
    if(animated)timer=window.setTimeout(animate,50)
  }
  const stopWatching=watch(()=>[props.paused,props.google],()=>viewer.scene.requestRender())
  const off=viewer.scene.postRender.addEventListener(sync)
  viewer.scene.requestRender()
  return ()=>{
    clearTimeout(timer)
    stopWatching()
    off()
    sky.dispose()
    scene.traverse(o=>{
      if(o instanceof T.Mesh||o instanceof T.Points||o instanceof T.Line||o instanceof T.Sprite) {
        o.geometry.dispose()
        o.material.dispose()
      }
    })
    maps.forEach(t=>t.dispose())
    renderer.dispose()
  }
}
onMounted(()=>{
  try {cleanup=start(canvas.value!)}
  catch {error.value='Для космической сцены нужен WebGL 2. Проверьте аппаратное ускорение браузера.'}
})
</script>
<template>
  <canvas ref="canvas" class="sky" aria-hidden="true"></canvas>
  <small v-if="error" role="alert">{{error}}</small>
</template>
<style scoped>
.sky{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;background:black}
small{position:absolute;left:15px;bottom:75px;z-index:2}
</style>
