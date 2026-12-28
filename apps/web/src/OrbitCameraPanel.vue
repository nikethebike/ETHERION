<script setup lang="ts">
import type {UnwrapNestedRefs} from 'vue'
import {Camera,Grid2X2,Plus,Minus,RefreshCw} from '@lucide/vue'
import type {useOrbitCameras} from './useOrbitCameras'
import OrbitCameraPlayer from './OrbitCameraPlayer.vue'
import {captions} from './orbitCameras'
defineProps<{cams:UnwrapNestedRefs<ReturnType<typeof useOrbitCameras>>,now:number,live:boolean}>()
defineEmits<{seek:[time:number],current:[],finland:[]}>()
</script>
<template>
  <div class="cameras">
    <div class="headline"><Camera :size="16"/> Дорожные метеокамеры
      <button title="Обновить каталог" aria-label="Обновить каталог" @click="cams.load"><RefreshCw :size="14"/></button>
    </div>
    <div class="counts">{{cams.matching.length}} станций · {{cams.views}} ракурсов</div>
    <div class="actions">
      <button @click="$emit('finland')">Финляндия</button>
      <button :disabled="!cams.ordered.length" @click="cams.grid"><Grid2X2 :size="13"/> До 4 камер</button>
    </div>
    <div class="actions">
      <button @click="$emit('seek',Date.now()-3*3600000)" :aria-pressed="!live&&Math.abs(Date.now()-now-10800000)<60000">−3 часа</button>
      <button @click="$emit('current')" :aria-pressed="live">Сейчас</button>
    </div>
    <p>Снимки каждые ~10 мин · архив 24 ч</p>
    <p><a href="https://www.digitraffic.fi/en/road-traffic/#weather-cameras" target="_blank" rel="noopener noreferrer">Fintraffic / Digitraffic</a> · <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener noreferrer">CC BY 4.0</a></p>
    <button class="dismiss" v-if="cams.opened.length" @click="cams.open([])">Закрыть просмотр · {{cams.opened.length}}</button>
    <div class="counts" v-if="cams.status||!cams.ordered.length">{{cams.status||'Нет совпадений'}}</div>
    <div v-for="(c,i) in cams.ordered.slice(0,cams.limit)" :key="c.id" class="row">
      <button class="station" :aria-pressed="cams.opened.some(v=>v.id===c.id)" @click="cams.pick(c)">
        <span>{{c.name}}</span>
        <small>{{c.id}} · {{c.views.length}} {{c.fault?'· Сбой станции':cams.states[c.id]?'· '+captions[cams.states[c.id].state]:'ракурсов'}}</small>
        <OrbitCameraPlayer v-if="live&&i<cams.budget&&!cams.opened.some(v=>v.id===c.id)" :preset="c.views[0]" :now="now" live thumb/>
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
