<script setup lang="ts">
import type {Viewer} from 'cesium'
import GlobePins from './GlobePins.vue'
import {badge,airTime,pollutants,type AirQuality,type AirPoint} from './orbitAir'
const props=defineProps<{viewer:Viewer,air:AirQuality,blocked:{x:number,y:number}[]}>()
function info(item:AirPoint){
  const b=badge(item,props.air.scale)
  return {...b,text:b.text+' · '+(item.source.startsWith('OpenAQ')?'OpenAQ':(props.air.scale==='us'?'US':'EU')+' · модель')}
}
</script>
<template>
  <GlobePins :symbol="()=>'airQuality'" :viewer="viewer" :rows="air.rows" :labels="air.labels" :info="info" :blocked="blocked" v-model:selected="air.selected"
    :square="item=>item.source.startsWith('OpenAQ')" v-slot="{item}">
      <strong>{{badge(item,air.scale).text}} · {{badge(item,air.scale).caption}}</strong>
      <small>{{item.source}} · {{item.indices[air.scale]!=null?(air.scale==='us'?'US AQI':'EU AQI')+' · модель':'станция'}}</small>
      <small>{{airTime(item.time)}}</small>
      <div v-for="r in item.readings" :key="r.key" class="value">
        {{pollutants[r.key]}} <span>{{r.value.toLocaleString('ru')}} {{r.unit}}</span>
        <small v-if="r.time!==item.time">{{airTime(r.time)}}</small>
      </div>
      <a v-if="item.source.startsWith('OpenAQ')" :href="'https://explore.openaq.org/locations/'+item.id" target="_blank" rel="noopener noreferrer">Открыть станцию ↗</a>
  </GlobePins>
</template>
<style scoped>
strong,a{color:var(--tone)}
.value{font:11px var(--mono)}
.value{display:grid;grid-template-columns:1fr auto;border-top:1px solid #ffffff20;padding-top:5px}
small{font:10px/1.6 var(--mono);color:#bfced5;grid-column:1/-1}
</style>
