<script setup lang="ts">
import {computed,ref,watch,onBeforeUnmount} from 'vue'
import {cameraTime,camerasAPI,captions,type CameraState} from './orbitCameras'
import OrbitCameraLive from './OrbitCameraLive.vue'
import {previousTime} from './OrbitCameraTimeline'

const props=defineProps<{preset:string,now:number,live:boolean,thumb?:boolean,mini?:boolean,hls?:boolean,foreign?:boolean}>()
const emit=defineEmits<{state:[state:CameraState,stamp:number],media:[frame?:HTMLVideoElement|HTMLImageElement]}>()
const state=ref<CameraState>('loading'),src=ref(''),stamp=ref(0),retry=ref(0)
const failed=ref(false)
const stream=computed(()=>!!props.hls&&props.live&&!props.thumb&&!failed.value)
watch([()=>props.preset,()=>props.live],()=>failed.value=false)
const visible=ref(!document.hidden)
const visibility=()=>visible.value=!document.hidden
document.addEventListener('visibilitychange',visibility)
onBeforeUnmount(()=>document.removeEventListener('visibilitychange',visibility))
const historyFailed=ref(false)
const times=ref<number[]>()
const refresh=computed(()=>Math.floor(props.now/300000))
watch([()=>props.preset,()=>props.live,visible,retry],async([id,live,on],_,cleanup)=>{
  historyFailed.value=false
  times.value=undefined
  if(live||!on||props.foreign)return
  const job=new AbortController()
  cleanup(()=>job.abort())
  try{
    const r=await camerasAPI('/'+id+'/history',job.signal)
    const result=await r.json()
    if(!job.signal.aborted)times.value=result.times
  }catch{if(!job.signal.aborted)historyFailed.value=true}
},{immediate:true})
const frame=computed(()=>props.live?(stream.value?0:refresh.value):props.foreign?0:historyFailed.value?-1:props.now>Date.now()?0:times.value?previousTime(times.value,props.now):null)
function report(next:CameraState,time=0){
  state.value=next
  stamp.value=time
  emit('state',next,time)
}
watch([frame,()=>props.preset,()=>props.live,visible,retry,stream],([key,id,live,on],_,cleanup)=>{
  src.value=''
  emit('media')
  report('loading')
  if(stream.value)return
  if(!on||key===null)return
  if(key===-1){report('unavailable');return}
  if(!live&&!key){report('gap');return}
  const job=new AbortController()
  let url=''
  const timer=window.setTimeout(async()=>{
    try{
      const query=live?(props.thumb?'?thumbnail=1':''):'?at='+key
      const r=await camerasAPI('/'+id+'/frame'+query,job.signal)
      const blob=await r.blob()
      if(job.signal.aborted)return
      url=URL.createObjectURL(blob)
      const image=new Image()
      image.src=url
      await image.decode()
      if(job.signal.aborted)return
      src.value=url
      const status=r.headers.get('X-Camera-State') as CameraState
      report(failed.value?'fallback':status,Number(r.headers.get('X-Camera-Time')))
      emit('media',image)
    }catch{if(!job.signal.aborted)report('unavailable')}
  },props.thumb?420:live?0:180)
  cleanup(()=>{clearTimeout(timer);job.abort();if(url)URL.revokeObjectURL(url)})
},{immediate:true})
</script>
<template>
  <OrbitCameraLive v-if="stream&&visible" :key="preset" :preset="preset" @playing="video=>{report('live');emit('media',video)}" @failed="failed=true"/>
  <div v-else class="frame" :class="{thumb}">
    <img v-if="src" :src="src" :alt="'Камера · '+preset+' · '+captions[state]"/>
    <div v-else class="notice">{{foreign&&!live?'Источник без архива':captions[state]}}
      <button v-if="!thumb&&state==='unavailable'" @click="failed=false;retry++">Повторить</button>
    </div>
    <div v-if="src" class="stamp" :title="captions[state]+' · '+cameraTime(stamp)" :class="{warn:state==='stale'||state==='unknown'||failed}">
      <template v-if="mini">{{state==='stale'?'Старый · ':state==='archive'?'Архив · ':''}}{{stamp?cameraTime(stamp).slice(6,11)+' UTC':'Без времени'}}</template>
      <template v-else>{{captions[state]}} · {{cameraTime(stamp)||'время неизвестно'}}</template>
    </div>
    <button class="reconnect" v-if="failed&&src" @click="failed=false">Вернуть эфир</button>
  </div>
</template>
<style scoped>
.frame{position:relative;display:grid;place-items:center;min-height:0;aspect-ratio:16/9;background:#080808;overflow:hidden;width:100%;font:11px var(--mono);color:#ccc}
img{position:absolute;width:100%;height:100%;object-fit:contain}
.stamp{position:absolute;bottom:6px;left:6px;color:#fff;padding:3px 6px;background:#000d;font-size:10px}
.reconnect{position:absolute;top:6px;right:6px;background:#000c;color:var(--accent);padding:5px}
.warn{color:#ffb071}
.notice{text-align:center}
.notice button{display:block;color:var(--accent);margin:7px auto}
.thumb .stamp{font-size:9px;inset:auto 0 0;padding:2px}
.thumb{font-size:10px}
</style>
