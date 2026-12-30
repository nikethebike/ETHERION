<script setup lang="ts">
import {computed,ref,watch} from 'vue'
import type {RoadCamera} from './orbitCameras'
import OrbitCameraPlayer from './OrbitCameraPlayer.vue'

type Pin={x:number,y:number,station:RoadCamera,members:RoadCamera[]}
type Box={x:number,y:number,west:boolean,pin:Pin,item:RoadCamera,index:number}
const props=defineProps<{pins:Pin[],size:{width:number,height:number},priority:string,selected?:string,preset?:string,live:boolean,now:number}>()
const emit=defineEmits<{pick:[station:RoadCamera]}>()
const browsing=ref('')
watch(()=>props.selected,()=>browsing.value='')
const width=144,height=104
function next(box:Box){
  const members=box.pin.members
  browsing.value=members[(box.index+1)%members.length].id
}
const boxes=computed(()=>{
  const {width:w,height:h}=props.size
  const limit=Math.min(6,Math.max(1,Math.floor(w*h/150000)))
  const placed:Box[]=[]
  const ranked=props.pins.map(pin=>{
    const selected=pin.members.find(c=>c.id===props.selected)
    const item=pin.members.find(c=>c.id===browsing.value)??selected??pin.members.find(c=>!c.fault)??pin.station
    const rank=pin.station.id===props.priority?4:selected?3:pin.members.length===1?2:1
    return {pin,item,rank,d:Math.hypot(pin.x-w/2,pin.y-h/2)}
  }).sort((a,b)=>b.rank-a.rank||a.d-b.d)
  for(const {pin,item,rank} of ranked){
    const y=Math.round(Math.max(8,Math.min(h-height-8,pin.y-height/2)))
    if(!item.views.length||y+height>h||pin.y<8||pin.y>h-8)continue
    for(const west of [pin.x>w/2,pin.x<=w/2]){
      const gap=west||pin.members.length===1?24:42
      const x=Math.round(pin.x+(west?-width-gap:gap))
      if(x<6||x+width>w-6)continue
      if(placed.some(b=>Math.abs(b.x-x)<width+10&&Math.abs(b.y-y)<height+10))continue
      if(rank<3&&placed.length){
        if(y<48||y+height>h-112)continue
        if(props.selected&&x<438&&y<420)continue
        if(props.pins.some(p=>p!==pin&&p.x>x-12&&p.x<x+width+12&&p.y>y-12&&p.y<y+height+12))continue
      }
      placed.push({pin,item,index:pin.members.indexOf(item),west,x,y})
      break
    }
    if(placed.length===limit)break
  }
  return placed
})
</script>
<template>
  <div v-for="box in boxes" :key="box.item.id" class="camera-preview"
    :class="{west:box.west,grouped:box.pin.members.length>1,selected:box.item.id===selected}"
    :style="{left:box.x+'px',top:box.y+'px',width:width+'px','--anchor':box.pin.y-box.y+'px'}">
    <button class="shot" :title="box.item.name" :aria-label="'Открыть камеру · '+box.item.name" @click="emit('pick',box.item)">
      <OrbitCameraPlayer thumb mini :live="live" :now="now" :foreign="box.item.provider!=='fintraffic'"
        :preset="box.item.id===selected&&preset?preset:box.item.views[0]"/>
      <span>{{box.item.name}}</span>
    </button>
    <button v-if="box.pin.members.length>1" class="cycle" aria-label="Следующая камера в группе"
      @click="next(box)">{{box.index+1}} / {{box.pin.members.length}} ›</button>
  </div>
</template>
<style scoped>
.camera-preview{position:absolute;pointer-events:auto;background:#090909;color:#fff;border:1px solid #fff30099;border-radius:4px;box-shadow:0 3px 14px #000b;font:600 10px var(--mono);box-sizing:border-box}
.camera-preview::before{content:'';position:absolute;top:var(--anchor);right:100%;width:13px;border-top:1px solid var(--accent)}
.grouped:not(.west)::before{width:30px}
.west::before{left:100%;right:auto}
.camera-preview:hover,.camera-preview:focus-within,.selected{border-color:var(--accent);z-index:2}
button{color:inherit;background:none;border:0;padding:0;cursor:pointer;font:inherit}
.shot{display:block;width:100%;text-align:left}
.shot span{display:block;padding:0 6px;line-height:22px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.shot:hover span,.selected span{color:var(--accent)}
.shot:hover span,.shot:focus-visible span{white-space:normal;overflow-wrap:anywhere;line-height:15px;padding-block:4px}
.shot :deep(.stamp){inset:auto auto 3px 3px;padding:2px 4px;line-height:12px}
.cycle{position:absolute;right:3px;top:3px;background:#090909ef;color:var(--accent);padding:4px 6px;border-radius:2px}
.cycle:hover{background:var(--accent);color:black}
</style>
