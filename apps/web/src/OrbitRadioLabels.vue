<script setup lang="ts">
import {computed,ref,watch} from 'vue'
import type {Station} from './useRadioPlayer'

type Pin={x:number,y:number,station:Station,members:Station[]}
type Box={x:number,y:number,pin:Pin,item:Station,west:boolean}
const props=defineProps<{pins:Pin[],size:{width:number,height:number},selected?:string,playing:boolean,track:string}>()
const emit=defineEmits<{pick:[station:Station]}>()
const expanded=ref('')
const width=194,height=50,gap=28
const matches=(p:Pin,id?:string)=>p.members.find(s=>s.id===id)
const labels=computed(()=>{
  const {width:w,height:h}=props.size
  const bottom=h-(w>840?136:90)
  const boxes:Box[]=[]
  const limit=Math.max(1,Math.min(10,Math.floor(w*h/105000)))
  const priority=(p:Pin)=>matches(p,expanded.value)?3:matches(p,props.selected)?2:1-1/p.members.length
  const ranked=props.pins.map(pin=>({pin,rank:priority(pin)})).sort((a,b)=>b.rank-a.rank)
  for(const {pin,rank} of ranked){
    const y=Math.round(pin.y-height/2)
    if(y<52||y+height>bottom)continue
    for(const west of [pin.x<w/2,pin.x>=w/2]){
      const x=Math.round(pin.x+(west?-width-gap:gap))
      if(x<6||x+width>w-6)continue
      if(boxes.some(b=>Math.abs(b.x-x)<width+10&&Math.abs(b.y-y)<height+7))continue
      if(rank<2&&props.pins.some(p=>p!==pin&&p.x>x-15&&p.x<x+width+15&&Math.abs(p.y-pin.y)<height/2+15))continue
      boxes.push({pin,x,y,west,item:matches(pin,props.selected)||pin.station})
      break
    }
    if(boxes.length>=limit)break
  }
  return boxes
})
const group=computed(()=>expanded.value?labels.value.find(b=>matches(b.pin,expanded.value)&&b.pin.members.length>1):undefined)
watch(group,b=>{if(!b)expanded.value=''})
function pick(s:Station){
  expanded.value=''
  if(s.sdr||!props.playing||s.id!==props.selected)emit('pick',s)
}
function describe(s:Station){
  if(s.sdr)return 'SDR · '+s.sdr.low+'–'+s.sdr.high+' кГц'
  return [s.code||s.country,s.codec,s.bitrate?s.bitrate+' кбит/с':''].filter(Boolean).join(' · ')
}
</script>
<template>
  <div v-for="box in labels" :key="box.pin.station.id" class="radio-tag"
    :class="{west:box.west,selected:box.item.id===selected,expanded:box===group}"
    :style="{left:box.x+'px',top:box.y+'px',width:width+'px',height:height+'px'}">
    <button class="station" :title="box.item.name+' · '+describe(box.item)" @click="pick(box.item)">
      <b>{{box.item.id===selected&&playing?'● ':'▶ '}}{{box.item.approximate?'≈ ':''}}{{box.item.name}}</b>
      <small>{{box.item.id===selected&&playing&&track?track:describe(box.item)}}</small>
    </button>
    <button v-if="box.pin.members.length>1" class="more" :aria-expanded="box===group"
      :aria-label="'Станций в группе · '+box.pin.members.length" @click="expanded=box===group?'':box.pin.station.id">
      {{box===group?'×':'+'+(box.pin.members.length-1)}}
    </button>
    <div v-if="box===group" class="choices" :class="{above:box.y>size.height/2-50}"
      @wheel.stop @keydown.esc.stop="expanded=''">
      <button v-for="station in box.pin.members" :key="station.id" :aria-pressed="station.id===selected"
        @click="pick(station)">{{station.name}}<small>{{describe(station)}}</small></button>
    </div>
  </div>
</template>
<style scoped>
.radio-tag{position:absolute;display:flex;align-items:center;z-index:1;--tone:#71efd4;background:#0c1012f2;border:1px solid #ffffff3d;border-left:3px solid var(--tone);border-radius:4px;box-shadow:0 3px 12px #0007;color:#fff}
.radio-tag:before{content:'';position:absolute;top:50%;right:100%;width:18px;height:1px;background:var(--tone);pointer-events:none}
.west{border-left:1px solid #ffffff3d;border-right:3px solid var(--tone)}
.west:before{left:100%;right:auto}
.selected{--tone:var(--accent);border-color:var(--tone);z-index:2}
.radio-tag:hover,.expanded{border-color:var(--tone);z-index:3}
button{color:inherit;text-align:left;cursor:pointer;font:600 12px var(--body);padding:6px 9px}
.station{flex:1;min-width:0;height:100%}
b,small{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
b,.more,button:hover,button[aria-pressed=true]{color:var(--tone)}
small{margin-top:4px;font:10px var(--mono);color:#c6cfd0}
.more{font:600 11px var(--mono);border-left:1px solid #ffffff30}
.choices{position:absolute;top:calc(100% + 4px);left:-2px;right:-2px;background:#0e1215fa;max-height:min(190px,32cqh);overflow:auto;border:1px solid #ffffff44;scrollbar-width:thin;overscroll-behavior:contain}
.choices.above{top:auto;bottom:calc(100% + 4px)}
.choices button{display:block;width:100%;border-bottom:1px solid #ffffff1f;overflow-wrap:anywhere}
</style>
