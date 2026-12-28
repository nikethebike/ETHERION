<script setup lang="ts">
import {computed,ref,watch,onBeforeUnmount} from 'vue'
import {cameraTime,camerasAPI,captions,type CameraState} from './orbitCameras'
import {previousTime} from './OrbitCameraTimeline'

const props=defineProps<{preset:string,now:number,live:boolean,thumb?:boolean}>()
const emit=defineEmits<{state:[state:CameraState,stamp:number]}>()
const state=ref<CameraState>('loading'),src=ref(''),stamp=ref(0),retry=ref(0)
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
  if(live||!on)return
  const job=new AbortController()
  cleanup(()=>job.abort())
  try{
    const r=await camerasAPI('/'+id+'/history',job.signal)
    const result=await r.json()
    if(!job.signal.aborted)times.value=result.times
  }catch{if(!job.signal.aborted)historyFailed.value=true}
},{immediate:true})
const frame=computed(()=>props.live?refresh.value:historyFailed.value?-1:props.now>Date.now()?0:times.value?previousTime(times.value,props.now):null)
function report(next:CameraState,time=0){
  state.value=next
  stamp.value=time
  emit('state',next,time)
}
watch([frame,()=>props.preset,()=>props.live,visible,retry],([key,id,live,on],_,cleanup)=>{
  src.value=''
  report('loading')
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
      report(r.headers.get('X-Camera-State') as CameraState,Number(r.headers.get('X-Camera-Time')))
    }catch{if(!job.signal.aborted)report('unavailable')}
  },props.thumb?420:live?0:180)
  cleanup(()=>{clearTimeout(timer);job.abort();if(url)URL.revokeObjectURL(url)})
},{immediate:true})
</script>
<template>
  <div class="frame" :class="{thumb}">
    <img v-if="src" :src="src" :alt="'Fintraffic · '+preset+' · '+captions[state]"/>
    <div v-else class="notice">{{captions[state]}}
      <button v-if="!thumb&&state==='unavailable'" @click="retry++">Повторить</button>
    </div>
    <div v-if="src" class="stamp" :class="{warn:state==='stale'||state==='unknown'}">
      {{captions[state]}} · {{cameraTime(stamp)}}
    </div>
  </div>
</template>
<style scoped>
.frame{position:relative;display:grid;place-items:center;min-height:0;aspect-ratio:16/9;background:#080808;overflow:hidden;width:100%;font:11px var(--mono);color:#ccc}
img{position:absolute;width:100%;height:100%;object-fit:contain}
.stamp{position:absolute;bottom:6px;left:6px;color:#fff;padding:3px 6px;background:#000d;font-size:10px}
.warn{color:#ffb071}
.notice{text-align:center}
.notice button{display:block;color:var(--accent);margin:7px auto}
.thumb .stamp{font-size:9px;inset:auto 0 0;padding:2px}
.thumb{font-size:10px}
</style>
