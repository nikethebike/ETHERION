<script setup lang="ts">
import type {UnwrapNestedRefs} from 'vue'
import {Camera,Grid2X2,Plus,Minus,RefreshCw} from '@lucide/vue'
import type {useOrbitCameras} from './useOrbitCameras'
import OrbitCameraPlayer from './OrbitCameraPlayer.vue'
import {captions,providers,type Provider} from './orbitCameras'
const props=defineProps<{cams:UnwrapNestedRefs<ReturnType<typeof useOrbitCameras>>,now:number,live:boolean,fallback:boolean}>()
defineEmits<{seek:[time:number],current:[],}>()
const controls=[
  ['heading','Азимут',0,359,'°'],['tilt','Наклон вниз',1,80,'°'],
  ['height','Высота',3,90,' м'],['fov','Угол обзора',25,115,'°'],['opacity','Непрозрачность',10,100,'%']
] as const
function select(event:Event){
  props.cams.change((event.target as HTMLSelectElement).value as Provider)
}
</script>
<template>
  <div class="cameras">
    <div class="headline"><Camera :size="16"/> Дорожные камеры
      <button title="Обновить каталог" aria-label="Обновить каталог" @click="cams.load"><RefreshCw :size="14"/></button>
    </div>
    <select aria-label="Страна камер" :value="cams.provider" @change="select">
      <option v-for="(item,id) in providers" :key="id" :value="id">{{item.country}} · {{item.name}}</option>
    </select>
    <div class="actions" v-if="cams.provider==='vegvesen'">
      <button :aria-pressed="!cams.hls" @click="cams.hls=false">Все камеры</button>
      <button class="live" :aria-pressed="cams.hls" @click="cams.hls=true">● Только HLS</button>
    </div>
    <div class="counts">Станции · {{cams.matching.length}}　Ракурсы · {{cams.views}}</div>
    <div class="actions">
      <button @click="cams.change(cams.provider)">{{cams.source.country}}</button>
      <button :disabled="!cams.ordered.length" @click="cams.grid"><Grid2X2 :size="13"/> До 4 камер</button>
    </div>
    <div class="actions">
      <button v-if="cams.provider==='fintraffic'" @click="$emit('seek',Date.now()-3*3600000)" :aria-pressed="!live&&Math.abs(Date.now()-now-10800000)<60000">−3 часа</button>
      <button @click="$emit('current')" :aria-pressed="live">Сейчас</button>
    </div>
    <p v-if="cams.provider==='fintraffic'">Снимки каждые ~10 мин · архив 24 ч</p>
    <p v-else>{{live?'Без архива':'Архив недоступен. Выберите «Сейчас».'}} · <a :href="cams.source.url" target="_blank" rel="noopener noreferrer">{{cams.source.name}}</a></p>
    <p v-if="cams.provider==='fintraffic'"><a href="https://www.digitraffic.fi/en/road-traffic/#weather-cameras" target="_blank" rel="noopener noreferrer">Fintraffic / Digitraffic</a> · <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener noreferrer">CC BY 4.0</a></p>
    <button class="dismiss" v-if="cams.opened.length===1&&!fallback" :aria-pressed="cams.projected" @click="cams.project">
      {{cams.projected?'Закрыть проекцию':'Проекция на местность'}}
    </button>
    <div class="settings" v-if="cams.projected">
      <strong>Приблизительная проекция</strong>
      <p>{{cams.media?'Проверьте совмещение по дороге и ориентирам.':'Ожидание изображения…'}}</p>
      <label v-for="[key,title,min,max,unit] in controls" :key="key">
        {{title}} <b>{{cams.calibration[key]}}{{unit}}</b>
        <input type="range" :min="min" :max="max" v-model.number="cams.calibration[key]"/>
      </label>
    </div>
    <button class="dismiss" v-if="cams.opened.length" @click="cams.open([])">Закрыть просмотр · {{cams.opened.length}}</button>
    <div class="counts" v-if="cams.status||!cams.ordered.length">{{cams.status||'Нет совпадений'}}</div>
    <div v-for="(c,i) in cams.ordered.slice(0,cams.limit)" :key="c.id" class="row">
      <button class="station" :aria-pressed="cams.opened.some(v=>v.id===c.id)" @click="cams.pick(c)">
        <span>{{c.name}}</span>
        <small>{{c.id}} · {{c.type==='hls'?'HLS':c.views.length===1?'Фото':'Ракурсы · '+c.views.length}} {{c.fault?'· Сбой станции':cams.states[c.id]?'· '+captions[cams.states[c.id].state]:''}}</small>
        <OrbitCameraPlayer v-if="live&&cams.provider==='fintraffic'&&i<cams.budget&&!cams.opened.some(v=>v.id===c.id)" :preset="c.views[0]" :now="now" live thumb/>
      </button>
      <button class="pin" :disabled="cams.opened.length>=4&&!cams.opened.some(v=>v.id===c.id)"
        :aria-label="(cams.opened.some(v=>v.id===c.id)?'Убрать ':'Добавить ')+c.name" @click="cams.pick(c,true)">
        <Minus v-if="cams.opened.some(v=>v.id===c.id)" :size="16"/><Plus v-else :size="16"/>
      </button>
    </div>
    <button v-if="cams.limit<cams.ordered.length" class="dismiss" @click="cams.limit+=50">Показать ещё</button>
    <button class="dismiss" @click="cams.reset">Выключить слой камер</button>
  </div>
</template>
<style scoped>
.cameras{padding:14px var(--gutter);font-size:13px}
.headline,.actions,.actions button,.pin,.row{display:flex;align-items:center;gap:8px}
select{width:100%;margin:12px 0 4px;padding:8px;color:#eee;background:#161616;border:1px solid #444;font:12px var(--body)}
.settings{background:#171717;padding:12px;border-left:2px solid var(--accent)}
.settings label{display:block;font:11px var(--mono);margin-top:9px}
.settings b{float:right;color:var(--accent)}
.settings input{display:block;width:100%;accent-color:var(--accent);margin-top:4px}
.live[aria-pressed=true]{color:#67edb1}
.headline{font-weight:750}
.headline button{margin-left:auto}
.counts,.station small,p{font:11px/1.6 var(--mono);color:#aaa;margin:4px 0}
a{color:inherit}
.actions{margin:8px 0}
.actions button,.dismiss{border:1px solid #353535;padding:7px;border-radius:3px;flex:1;justify-content:center;font-size:12px}
[aria-pressed=true],.counts{color:var(--accent)}
.row{border-top:1px solid var(--line);padding:10px 0;align-items:flex-start}
.station{text-align:left;flex:1;display:grid;gap:2px;overflow-wrap:anywhere}
.pin{padding:6px;color:#ccc}
.pin:disabled{opacity:.3}
.dismiss{width:100%;margin:8px 0}
</style>
