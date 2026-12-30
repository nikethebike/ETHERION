<script setup lang="ts">
import {ref,watch} from 'vue'
import type {Viewer} from 'cesium'
import GlobePins from './GlobePins.vue'
import {layers,utc,type Connectivity,type Pin} from './connectivity'
declare const Cesium:typeof import('cesium')
const props=defineProps<{viewer:Viewer,net:Connectivity}>()
const emit=defineEmits<{reserve:[boxes:{x:number,y:number}[]]}>()
const index=ref(0)
watch(()=>[props.net.selected,props.net.pins],()=>index.value=0)
function currentEvent(pin:Pin){
  return pin.id===props.net.selected?pin.events[index.value]??pin.events[0]:pin.events[0]
}
function info(pin:Pin){
  const event=currentEvent(pin)
  const events=pin.events
  if(event.layer==='network')return {color:'#fff300',text:'IP · '+event.trace.location}
  const article=event.links?.[0]
  if(article)return {color:layers.news[1],text:article.publisher,headline:article.title}
  const types=[...new Set(events.map(e=>e.layer==='news'?'GDELT':e.layer.toUpperCase()))]
  return {color:layers[event.layer][1],text:types.join(' / ')+' · '+(events.length===1?events[0].count??1:events.length)}
}
watch(()=>props.net.cables,(rows,_,cleanup)=>{
  if(!rows.length)return
  const scene=props.viewer.scene
  const geometryInstances=[]
  for(const row of rows)for(const path of row.geometry.coordinates){
    if(path.length<2)continue
    const positions=path.map(([lon,lat])=>Cesium.Cartesian3.fromDegrees(lon,lat,450))
    const geometry=new Cesium.PolylineGeometry({positions,width:1.6,vertexFormat:Cesium.PolylineMaterialAppearance.VERTEX_FORMAT})
    geometryInstances.push(new Cesium.GeometryInstance({geometry}))
  }
  const material=Cesium.Material.fromType('Color',{color:Cesium.Color.fromCssColorString('#4edfe7aa')})
  const lines=scene.primitives.add(new Cesium.Primitive({geometryInstances,allowPicking:false,
    appearance:new Cesium.PolylineMaterialAppearance({material})}))
  scene.requestRender()
  cleanup(()=>{
    if(!scene.isDestroyed()){scene.primitives.remove(lines);scene.requestRender()}
  })
},{immediate:true})
</script>
<template>
  <GlobePins :symbol="pin=>currentEvent(pin).layer" :viewer="viewer" :rows="net.pins" :labels="net.labels" :info="info" v-model:selected="net.selected" @reserve="emit('reserve',$event)" v-slot="{item}">
    <nav v-if="item.events.length>1">
      <button @click="index=(index+item.events.length-1)%item.events.length">‹ Назад</button>
      {{index+1}} / {{item.events.length}}
      <button @click="index=(index+1)%item.events.length">Далее ›</button>
    </nav>
    <template v-for="e in item.events.slice(index,index+1)" :key="index">
      <template v-if="e.layer==='network'">
        <strong class="trace">СЕТЕВОЙ СЛЕД · RIPEstat</strong>
        <span v-if="e.trace.ip!==e.trace.query">IP · {{e.trace.ip}}</span>
        <span v-if="e.trace.prefix">Префикс · {{e.trace.prefix}}</span>
        <span v-if="e.trace.asns.length">{{e.trace.asns.map(n=>'AS'+n).join(' · ')}}</span>
        <span>Регистрация сети · {{e.trace.location}}</span>
        <small>Метка в центре страны. Физическое расположение сервера неизвестно.</small>
        <a :href="'https://stat.ripe.net/'+encodeURIComponent(e.trace.ip)" target="_blank" rel="noopener noreferrer">RIPEstat ↗</a>
      </template>
      <strong v-else :style="{color:layers[e.layer][1]}">{{e.source}} · {{layers[e.layer][0]}}</strong>
      <span v-if="e.country&&e.name">{{e.name}}</span>
      <small v-if="e.start">{{utc(e.start)}} · {{Math.round((e.duration||0)/60)}} мин по данным IODA</small>
      <small v-if="e.country">{{e.layer==='bgp'?'Страна регистрации AS':'Центр страны'}} · точное место сбоя неизвестно</small>
      <small v-if="e.layer==='bgp'">Снижение видимости маршрутов. Причина не установлена.</small>
      <small v-if="e.snapshot">Отдельный снимок RIPE RIS · {{e.snapshot.replace('T',' ')}} UTC</small>
      <span v-for="(v,k) in e.visibility" :key="k">IP{{k}} · видят {{v.ris_peers_seeing}} из {{v.total_ris_peers}} пиров</span>
      <small v-if="e.stamp">{{e.stamp.slice(6,8)}}.{{e.stamp.slice(4,6)}} · {{e.stamp.slice(8,10)}}:{{e.stamp.slice(10,12)}} UTC · публикаций {{e.count}}</small>
      <small v-if="e.layer==='radar'">За сутки · {{e.count}}</small>
      <small v-if="e.region">Город упомянут в заголовке. Место события может отличаться.</small>
      <article v-for="l in e.links" :key="l.url">
        <small v-if="l.published">{{utc(l.published)}}</small>
        <b dir="auto">{{l.title}}</b>
        <a :href="l.url" target="_blank" rel="noopener noreferrer">{{l.publisher}} ↗</a>
      </article>
      <a v-if="e.url" :href="e.url" target="_blank" rel="noopener noreferrer">Источник ↗</a>
    </template>
  </GlobePins>
</template>
<style scoped>
article{display:grid;gap:2px;line-height:1.45;overflow-wrap:anywhere;border-top:1px solid var(--line);padding-top:7px}
.trace{color:var(--accent);font:700 11px var(--mono)}
span{overflow-wrap:anywhere}
nav{display:flex;justify-content:space-between;align-items:center}
small,span{color:#c3d1dc;font:11px/1.5 var(--mono)}
a,button{color:#82ddeb;overflow-wrap:anywhere;padding:4px 0}
</style>
