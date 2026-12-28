<script lang="ts">
// Keep only flat previews, never detached WebGL contexts or model trees.
const previews=new Map<string,HTMLCanvasElement>()
</script>
<script setup lang="ts">
import {ref,onMounted,onBeforeUnmount} from 'vue'
import * as T from 'three'
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js'
const props=defineProps<{model:string}>()
const canvas=ref<HTMLCanvasElement>()
const failed=ref(false)
let disposed=false
onBeforeUnmount(()=>{disposed=true})
onMounted(async()=>{
  let renderer:T.WebGLRenderer|undefined,root:T.Group|undefined
  try{
    if(!/^[a-z]+$/.test(props.model))throw Error()
    const preview=previews.get(props.model)
    if(preview){
      canvas.value!.getContext('2d')!.drawImage(preview,0,0)
      return
    }
    root=(await new GLTFLoader().loadAsync('/assets/space/'+props.model+'.glb')).scene
    if(disposed)return
    renderer=new T.WebGLRenderer({antialias:true,alpha:true,preserveDrawingBuffer:true})
    renderer.setSize(768,480)
    const scene=new T.Scene()
    const camera=new T.PerspectiveCamera(36,1.6,.01,10000)
    const bounds=new T.Box3().setFromObject(root)
    const radius=bounds.getBoundingSphere(new T.Sphere()).radius
    root.position.sub(bounds.getCenter(new T.Vector3()))
    camera.position.set(1,.74,1.25).setLength(radius*3.25)
    camera.lookAt(0,0,0)
    const sunlight=new T.DirectionalLight(0xffefd7,3.8)
    sunlight.position.set(3,5,4)
    const rim=new T.DirectionalLight(0xa6cfff,4)
    rim.position.set(-4,1,-2)
    scene.add(root,sunlight,rim,new T.HemisphereLight(0xe4f0ff,0xa7a0bd,1.6))
    renderer.render(scene,camera)
    const snapshot=document.createElement('canvas')
    snapshot.width=768
    snapshot.height=480
    snapshot.getContext('2d')!.drawImage(renderer.domElement,0,0)
    canvas.value!.getContext('2d')!.drawImage(snapshot,0,0)
    if(previews.size>=6)previews.delete(previews.keys().next().value!)
    previews.set(props.model,snapshot)
  }catch{failed.value=true}
  finally{
    root?.traverse(node=>{
      if(node instanceof T.Mesh){
        node.geometry.dispose()
        for(const m of [node.material].flat()){m.map?.dispose();m.dispose()}
      }
    })
    renderer?.dispose()
    renderer?.forceContextLoss()
  }
})
</script>
<template>
  <span v-if="failed">Модель недоступна</span>
  <canvas v-else ref="canvas" width="768" height="480" aria-label="Вид 3D-модели"/>
</template>
<style scoped>
canvas{width:100%;height:100%;object-fit:contain;display:block}
</style>
