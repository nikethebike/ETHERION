<script setup lang="ts">
import type {UnwrapNestedRefs} from 'vue'
import type {useOrbitCameras} from './useOrbitCameras'
import OrbitCameraCard from './OrbitCameraCard.vue'
const props=defineProps<{cams:UnwrapNestedRefs<ReturnType<typeof useOrbitCameras>>,now:number,live:boolean}>()
function expand(id:string){
  props.cams.expanded=props.cams.expanded===id?'':id
}
</script>
<template>
  <div class="camera-grid" :class="{multiple:cams.opened.length>1,pair:cams.opened.length===2,compact:cams.projected}">
    <Teleport v-for="(station,index) in cams.opened" :key="station.id" to="body" :disabled="cams.expanded!==station.id">
      <OrbitCameraCard :station="station" :now="now" :live="live" :index="index" :big="cams.expanded===station.id"
        @expand="expand(station.id)" @close="cams.remove(station)"
        @media="frame=>cams.setMedia(station.id,frame)"
        @preset="cams.calibrate(station,$event)"
        @state="(state,time,temperature)=>cams.states[station.id]={state,time,temperature}"/>
    </Teleport>
  </div>
</template>
<style scoped>
.camera-grid{position:absolute;z-index:2;top:64px;left:14px;display:grid;align-items:start;gap:8px;width:min(410px,100% - 28px);pointer-events:auto;max-height:calc(100cqh - 190px);overflow:auto;scrollbar-width:thin}
@container(max-width:850px){.camera-grid{top:46px;max-height:calc(100cqh - 225px)}}
@container(max-height:500px){.camera-grid{top:4px;max-height:calc(100cqh - 85px);width:calc(100% - 28px)}}
.compact{top:60px;width:min(245px,28%);max-height:50%;pointer-events:auto}
@container(max-width:600px){.compact{width:160px;top:44px;max-height:36%}}
.multiple{position:relative;inset:auto;width:100%;max-height:none;min-height:0;flex:1;background:#080808;padding:6px;grid-template-columns:repeat(2,minmax(0,1fr));grid-template-rows:repeat(2,minmax(200px,1fr));align-items:stretch}
.pair{grid-template-rows:minmax(200px,1fr)}
.multiple :deep(.camera-card){display:flex;flex-direction:column;min-height:0}
.multiple :deep(.frame){flex:1;aspect-ratio:auto}
.multiple :deep(.head),.multiple :deep(.credits),.multiple :deep(.camera-data){padding:4px 8px}
@container(max-width:580px){.multiple{grid-template-columns:1fr;grid-template-rows:none;grid-auto-rows:minmax(270px,1fr)}}
</style>
