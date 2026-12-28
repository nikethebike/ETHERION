import type {Viewer} from 'cesium'
import type {RoadCamera} from './orbitCameras'
// The bundled Cesium runtime exports Texture, but omits it from public typings.
type FrameTexture={copyFrom(options:{source:HTMLCanvasElement}):void,destroy():void}
declare const Cesium:typeof import('cesium') & {
  Texture:new (options:{context:unknown,source:HTMLCanvasElement})=>FrameTexture
}

export interface CameraProjection{
  station:RoadCamera
  media:HTMLImageElement|HTMLVideoElement
  heading:number
  tilt:number
  height:number
  fov:number
  opacity:number
}

// Reconstruct the visible surface from Cesium depth. Transform eye coordinates
// directly into the station's east/north/up frame to preserve metre precision.
const fragmentShader=`
uniform sampler2D colorTexture;
uniform sampler2D depthTexture;
uniform sampler2D cameraFrame;
uniform mat4 eyeToLocal;
uniform vec4 orientation;
uniform vec3 lens;
in vec2 v_textureCoordinates;
void main(){
  vec2 uv=v_textureCoordinates;
  out_FragColor=texture(colorTexture,uv);
  float depth=texture(depthTexture,uv).r;
  if(depth<=0.0||depth>=1.0)return;
  vec4 eye=czm_windowToEyeCoordinates(gl_FragCoord.xy,depth);
  vec3 p=(eyeToLocal*vec4(eye.xyz/eye.w,1.0)).xyz;
  float distanceM=length(p);
  if(distanceM>420.0)return;
  float rightM=dot(p.xy,vec2(orientation.y,-orientation.x));
  float ahead=dot(p.xy,orientation.xy);
  float forwardM=ahead*orientation.w-p.z*orientation.z;
  if(forwardM<=0.5)return;
  float upM=ahead*orientation.z+p.z*orientation.w;
  vec2 st=0.5+0.5*vec2(rightM,upM*lens.y)/(forwardM*lens.x);
  vec2 border=min(st,1.0-st);
  float edge=min(border.x,border.y);
  if(edge<0.0)return;
  vec3 rgb=texture(cameraFrame,st).rgb;
  rgb=mix(vec3(1.0,0.93,0.08),rgb,smoothstep(0.0,0.012,edge));
  out_FragColor.rgb=mix(out_FragColor.rgb,rgb,lens.z*(1.0-smoothstep(320.0,420.0,distanceM)));
}`

export function mountProjection(viewer:Viewer,initial:CameraProjection){
  const C=Cesium,scene=viewer.scene
  let config=initial
  const site=C.Cartographic.fromDegrees(...initial.station.point)
  const media=initial.media
  const video=media instanceof HTMLVideoElement
  const aspect=video?media.videoWidth/media.videoHeight:media.naturalWidth/media.naturalHeight
  const local=new C.Matrix4(),result=new C.Matrix4()
  const direction=new C.Cartesian4(),lens=new C.Cartesian3()
  let previousHeight=NaN
  // Keep the same GPU texture between frames. Reassigning an HTML video as a
  // post-process uniform leaves an empty sampler while Cesium queues the upload.
  const buffer=document.createElement('canvas')
  buffer.width=Math.min(800,video?media.videoWidth:media.naturalWidth)
  buffer.height=Math.round(buffer.width/aspect)
  const draw=buffer.getContext('2d',{alpha:false})!
  draw.drawImage(media,0,0,buffer.width,buffer.height)
  const texture=new C.Texture({context:(scene as typeof scene & {context:unknown}).context,source:buffer})
  const previousDepth=scene.globe.depthTestAgainstTerrain
  scene.globe.depthTestAgainstTerrain=true
  const stage=scene.postProcessStages.add(new C.PostProcessStage({
    fragmentShader,
    uniforms:{
      cameraFrame:()=>texture,
      eyeToLocal:()=>{
        const height=(scene.globe.getHeight(site)??0)+config.height
        if(height!==previousHeight){
          previousHeight=height
          const origin=C.Cartesian3.fromDegrees(...config.station.point,height)
          C.Matrix4.inverseTransformation(C.Transforms.eastNorthUpToFixedFrame(origin),local)
        }
        return C.Matrix4.multiply(local,viewer.camera.inverseViewMatrix,result)
      },
      orientation:()=>direction,
      lens:()=>lens
    }
  }))
  function update(next:CameraProjection){
    config=next
    const a=C.Math.toRadians(next.heading),b=C.Math.toRadians(next.tilt)
    C.Cartesian4.fromElements(Math.sin(a),Math.cos(a),Math.sin(b),Math.cos(b),direction)
    C.Cartesian3.fromElements(Math.tan(C.Math.toRadians(next.fov/2)),aspect,next.opacity/100,lens)
    scene.requestRender()
  }
  update(initial)
  let last=-1
  const timer=video?window.setInterval(()=>{
    if(document.hidden||viewer.isDestroyed()||!stage.ready||media.readyState<2||media.currentTime===last)return
    last=media.currentTime
    draw.drawImage(media,0,0,buffer.width,buffer.height)
    texture.copyFrom({source:buffer})
    scene.requestRender()
  },160):0
  return {update,close(){
    clearInterval(timer)
    texture.destroy()
    if(!viewer.isDestroyed()){
      scene.globe.depthTestAgainstTerrain=previousDepth
      scene.postProcessStages.remove(stage)
      scene.requestRender()
    }
  }}
}
