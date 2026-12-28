<script setup lang="ts">
import {ref,watch,computed} from 'vue'
import {Maximize2,Minimize2,X} from '@lucide/vue'
import {providers,cameraTime,camerasAPI,type CameraState,type RoadCamera} from './orbitCameras'
import {temperatureAt} from './OrbitCameraTimeline'
import OrbitCameraPlayer from './OrbitCameraPlayer.vue'
const props=defineProps<{station:RoadCamera,now:number,live:boolean,big:boolean,index:number}>()
const emit=defineEmits<{preset:[id:string],media:[frame?:HTMLImageElement|HTMLVideoElement],close:[],expand:[],state:[state:CameraState,stamp:number,temperature?:number]}>()
const preset=ref(props.station.views[0]),labels=ref<Record<string,string>>({})
watch(preset,id=>emit('preset',id))
const readings=ref<[number,number][]>([]),meteo=ref<number>(),stamp=ref(0)
const temperature=computed(()=>temperatureAt(readings.value,stamp.value))
const tick=computed(()=>Math.floor(props.now/600000))
watch(tick,async(_,__,cleanup)=>{
  if(props.station.provider!=='fintraffic')return
  const job=new AbortController()
  cleanup(()=>job.abort())
  const path='/'+props.station.id
  void camerasAPI(path,job.signal).then(r=>r.json()).then(data=>{
    labels.value=data.labels
    meteo.value=data.meteo
  }).catch(()=>{})
  try{
    const result=await (await camerasAPI(path+'/weather',job.signal)).json()
    if(!job.signal.aborted)readings.value=result.values
  }catch{if(!job.signal.aborted)readings.value=[]}
},{immediate:true})
let current:CameraState='loading'
watch(temperature,value=>emit('state',current,stamp.value,value?.[1]))
function status(state:CameraState,time:number){
  current=state
  stamp.value=time
  emit('state',state,time,temperature.value?.[1])
}
</script>
<template>
  <div class="camera-card" :class="{big}">
    <div class="head">
      <b>{{index+1}}</b><strong>{{station.name}}</strong>
      <button @click="emit('expand')" :aria-label="big?'Вернуться к карте':'Развернуть камеру'">
        <Minimize2 v-if="big" :size="16"/><Maximize2 v-else :size="16"/>
      </button>
      <button aria-label="Закрыть камеру" @click="emit('close')"><X :size="18"/></button>
    </div>
    <OrbitCameraPlayer :preset="preset" :now="now" :live="live" @state="status" :hls="station.type==='hls'" :foreign="station.provider!=='fintraffic'" @media="emit('media',$event)"/>
    <div class="camera-data" v-if="station.provider==='fintraffic'">
      <select v-model="preset" aria-label="Ракурс камеры">
        <option v-for="id in station.views" :key="id" :value="id">{{id}} · {{labels[id]||'Ракурс '+id.slice(-2)}}</option>
      </select>
      <span v-if="temperature" :title="'Метеостанция '+meteo+' · '+cameraTime(temperature[0])">{{temperature[1]}} °C · {{cameraTime(temperature[0]).slice(6,11)}} UTC</span>
      <span v-else>Нет замера температуры</span>
    </div>
    <div class="credits">
      <a :href="providers[station.provider].url" target="_blank" rel="noopener noreferrer">{{providers[station.provider].name}}</a>
      <a v-if="station.provider==='fintraffic'" href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener noreferrer">CC BY 4.0</a>
      <span v-if="station.provider!=='fintraffic'">{{station.id}}</span>
      <span v-else>{{station.fault?'Сбой станции':'Снимки · ~10 мин'}}</span>
    </div>
  </div>
</template>
<style scoped>
.camera-card{background:#101010;color:#eee;border:1px solid #444;border-radius:5px;min-width:0;overflow:hidden;pointer-events:auto;font:500 13px var(--body);box-shadow:0 12px 24px #0006}
.head,.camera-data,.credits{display:flex;align-items:center;gap:8px;padding:7px 10px}
.head b{font:600 11px var(--mono);color:var(--accent)}
strong{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.head button{display:grid;place-items:center;width:22px;height:22px}
.camera-data,.credits{font:10px var(--mono);color:#bbb;flex-wrap:wrap}
.camera-data span,.credits span{margin-left:auto}
select{font:11px var(--mono);min-width:0;max-width:100%;flex:1;background:#202020;color:#fff;border:1px solid #444;padding:5px}
.credits{border-top:1px solid #292929}
a{color:#ccc}
a:hover,.camera-data span{color:var(--accent)}
.big{position:fixed;inset:0;z-index:75;display:flex;flex-direction:column;border:none;border-radius:0}
.big :deep(.frame){flex:1;aspect-ratio:auto}
.big .head,.big .credits,.big .camera-data{padding:12px 20px;font-size:14px}
</style>
