import * as T from 'three'
import type {Viewer} from 'cesium'
declare const Cesium:typeof import('cesium')

// Catalogue and cube share J2000 equatorial axes (+X equinox, +Z north).
export function createSky(viewer:Viewer,onError:()=>void) {
  const group=new T.Group()
  const abort=new AbortController()
  const redraw=()=>{if(!abort.signal.aborted) viewer.scene.requestRender()}
  const panorama=new T.CubeTextureLoader().load(
    ['px','nx','py','ny','pz','nz'].map(f=>'/assets/space/milkyway_'+f+'.webp'),redraw,undefined,onError)
  const dome=new T.Mesh(new T.SphereGeometry(860,32,24),new T.ShaderMaterial({
    uniforms:{panorama:{value:panorama}},side:T.BackSide,depthWrite:false,
    vertexShader:`
      varying vec3 direction;
      void main(){
        direction=position;
        gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
      }`,
    fragmentShader:`
      varying vec3 direction;
      uniform samplerCube panorama;
      void main(){
        vec3 milky=textureCube(panorama,normalize(direction)).rgb;
        gl_FragColor=vec4(milky*.54+vec3(.002,.004,.012),1.);
      }`
  }))
  dome.renderOrder=-2
  group.add(dome)
  fetch('/assets/space/bright_stars.json',{signal:abort.signal}).then(r=>r.json()).then(({stars})=>{
    if(abort.signal.aborted) return
    if(stars.length!==9096*4) throw Error()
    const vertices=[],sizes=[],colors=[]
    for(let i=0;i<stars.length;i+=4) {
      const ra=stars[i]*Math.PI/180, dec=stars[i+1]*Math.PI/180
      const strength=T.MathUtils.clamp((6.8-stars[i+2])/7,0,1)
      const bv=T.MathUtils.clamp(((stars[i+3]??.6)+.25)/2,0,1)
      const tint=new T.Color().lerpColors(new T.Color(.65,.8,1),new T.Color(1,.72,.48),bv)
      tint.multiplyScalar(.24+strength*.95)
      colors.push(tint.r,tint.g,tint.b)
      sizes.push(2+strength*5)
      vertices.push(800*Math.cos(dec)*Math.cos(ra),800*Math.cos(dec)*Math.sin(ra),800*Math.sin(dec))
    }
    const geometry=new T.BufferGeometry()
    geometry.setAttribute('position',new T.Float32BufferAttribute(vertices,3))
    geometry.setAttribute('size',new T.Float32BufferAttribute(sizes,1))
    geometry.setAttribute('tint',new T.Float32BufferAttribute(colors,3))
    group.add(new T.Points(geometry,new T.ShaderMaterial({
      depthWrite:false,transparent:true,blending:T.AdditiveBlending,
      vertexShader:`
        attribute float size;
        attribute vec3 tint;
        varying vec3 light;
        void main(){
          light=tint;
          gl_PointSize=size;
          gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
        }`,
      fragmentShader:`
        varying vec3 light;
        void main(){
          vec2 uv=gl_PointCoord-.5;
          gl_FragColor=vec4(light,exp(-14.*dot(uv,uv)));
        }`
    })))
    redraw()
  }).catch(()=>{if(!abort.signal.aborted)onError()})
  const matrix=new T.Matrix4()
  let last=0
  return {group,update(position:T.Vector3){
    group.position.copy(position)
    if(Date.now()-last<500) return
    last=Date.now()
    const time=viewer.clock.currentTime
    const m=Cesium.Transforms.computeIcrfToFixedMatrix(time)??Cesium.Transforms.computeTemeToPseudoFixedMatrix(time)
    matrix.set(m[1],m[4],m[7],0,m[2],m[5],m[8],0,m[0],m[3],m[6],0,0,0,0,1)
    group.setRotationFromMatrix(matrix)
  },dispose(){abort.abort();panorama.dispose()}}
}
