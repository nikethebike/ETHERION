<script setup lang="ts">
import {onMounted,ref,onBeforeUnmount} from 'vue'
import {camerasAPI} from './orbitCameras'
import type Hls from 'hls.js'
const props=defineProps<{preset:string}>()
const emit=defineEmits<{playing:[video:HTMLVideoElement],failed:[]}>()
const video=ref<HTMLVideoElement>(),playing=ref(false)
const job=new AbortController()
let hls:Hls|undefined,timer=0
function fail(){if(!job.signal.aborted)emit('failed')}
function waitForFrame(){
  clearTimeout(timer)
  if(!job.signal.aborted)timer=window.setTimeout(fail,30000)
}
function started(){
  playing.value=true
  emit('playing',video.value!)
  waitForFrame()
}
onMounted(async()=>{
  const el=video.value!
  waitForFrame()
  try{
    const data=await (await camerasAPI('/'+props.preset+'/stream',job.signal)).json()
    if(job.signal.aborted)return
    if(data.type!=='hls'||!/^NO-\d+_\d+$/.test(props.preset)||
      data.url!=='https://kamera.vegvesen.no/public/'+props.preset.slice(3)+'/manifest.m3u8')return fail()
    if(el.canPlayType('application/vnd.apple.mpegurl')){
      el.src=data.url
      await el.play()
      return
    }
    const {default:Hls}=await import('hls.js')
    if(job.signal.aborted)return
    if(!Hls.isSupported())return fail()
    hls=new Hls({lowLatencyMode:false,maxBufferLength:25,maxMaxBufferLength:45,backBufferLength:5,
      capLevelToPlayerSize:true,liveSyncDurationCount:2,liveMaxLatencyDurationCount:5})
    hls.on(Hls.Events.ERROR,(_,info)=>{if(info.fatal)fail()})
    hls.on(Hls.Events.MANIFEST_PARSED,()=>{void el.play().catch(fail)})
    hls.loadSource(data.url)
    hls.attachMedia(el)
  }catch{fail()}
})
onBeforeUnmount(()=>{
  job.abort()
  clearTimeout(timer)
  hls?.destroy()
  const el=video.value!
  el.pause()
  el.removeAttribute('src')
  el.load()
})
</script>
<template>
  <div class="frame">
    <video ref="video" muted autoplay playsinline crossorigin="anonymous" @playing="started" @timeupdate="waitForFrame" @ended="fail" @error="fail"/>
    <span v-if="!playing">Подключаю эфир…</span>
    <b v-else>● ЭФИР · HLS</b>
  </div>
</template>
<style scoped>
.frame{position:relative;display:grid;place-items:center;min-height:0;aspect-ratio:16/9;background:#080808;overflow:hidden;width:100%;font:11px var(--mono);color:#ccc}
video{position:absolute;width:100%;height:100%;object-fit:contain}
span,b{position:relative;background:#000d;padding:4px 8px}
b{position:absolute;bottom:6px;left:6px;color:#67edb1}
</style>
