<script setup lang="ts">
import {ref,computed} from 'vue'
import {MapPinned} from '@lucide/vue'
import type {Point} from './orbit'
import {keys,groups,tracks,type Place,type Layer,type World} from './orbitWorld'
const props=defineProps<{world:World,live:boolean}>()
const emit=defineEmits<{fly:[p:Point,h:number]}>()
const descriptions={
  nuclear:'GEM · 08.2026 / IAEA PRIS · по странам',
  hydro:'Росгидромет / УкрГМЦ · каждые 30 мин',
  masts:'© OpenStreetMap · радиус 10 км',
  rail:'OpenRailwayMap · приблизьте карту',
  trains:'Бостон · MassDOT / MBTA · каждые 30 с',
  birds:'Movebank · белые аисты · архив 2020',
  venues:'OSM · площадки без оценки посещаемости'
}
const query=ref('')
const items=computed(()=>props.world.rows.filter(p=>[p.name,p.label,...p.lines].join(' ').toLowerCase().includes(query.value.toLowerCase().trim())))
const limits=ref(40)
function pick(p:Place){
  props.world.selected=p.id
  emit('fly',p.point,p.kind==='birds'?2300000:p.kind==='trains'?22000:p.kind==='masts'?3200:p.kind==='venues'?5000:55000)
}
function total(k:Layer){return props.world.rows.filter(r=>r.kind===k).length}
</script>
<template>
  <section class="world" aria-label="Энергетика, транспорт и природа">
    <strong><MapPinned :size="16"/>МИР НА КАРТЕ</strong>
    <div v-for="k in keys" :key="k">
      <label><i :style="{background:groups[k][1]}"/>{{groups[k][0]}}<b v-if="total(k)">{{total(k)}}</b>
        <input v-model="world.enabled[k]" type="checkbox" :disabled="(k==='trains'||k==='hydro')&&!live" :aria-label="groups[k][0]"/>
      </label>
      <small>{{descriptions[k]}}</small>
      <small v-if="k==='nuclear'||k==='trains'" role="status">{{world.status[k]}}</small>
      <template v-if="k==='hydro'">
        <small v-if="!live">Для сводок выберите «Сейчас»</small>
        <template v-else-if="world.enabled.hydro">
          <small role="status">{{world.hydro.status}}</small>
          <a v-for="r in world.hydro.bulletin?.reports" :key="r.source" :href="r.url" target="_blank" rel="noopener noreferrer">
            {{r.source}} ↗ · {{r.error?'Недоступно':(r.date||'Без даты')+' · '+r.rows.length}}
          </a>
          <label>Только заторы и зажоры<input type="checkbox" v-model="world.hydro.iceOnly"/></label>
          <small>Голубой — наблюдение, оранжевый — прогноз. Метки указывают пост или населённый пункт. Сверяйте сведения с первоисточником.</small>
          <button v-for="p in world.hydro.results.pins" :key="p.id" @click="pick(p)" class="report">
            {{p.name}}<small :style="{color:p.color}">{{p.label}}</small>
          </button>
          <details v-if="world.hydro.results.unmapped.length">
            <summary>Без координат · {{world.hydro.results.unmapped.length}}</summary>
            <a v-for="(row,i) in world.hydro.results.unmapped" :key="i" :href="row.url" target="_blank" rel="noopener noreferrer">
              {{row.name}} · {{row.source}} ↗<small>{{row.text}}</small>
            </a>
          </details>
          <small v-if="world.hydro.bulletin&&!world.hydro.results.pins.length&&!world.hydro.results.unmapped.length">В доступных сводках совпадений не найдено</small>
        </template>
      </template>
      <template v-if="k==='masts'">
        <small>При включении Overpass получит центр карты.</small>
        <template v-if="world.enabled.masts">
          <label>Только с отметкой сотовой связи<input v-model="world.onlyMobile" type="checkbox"/></label>
          <button :disabled="world.mastBusy" @click="world.scanMasts">{{world.mastBusy?'Поиск…':'Искать вокруг центра'}}</button>
          <button v-if="world.mastCenter" @click="emit('fly',world.mastCenter,25000)">К области ↗</button>
          <small role="status">{{world.mastStatus}}</small>
        </template>
      </template>
      <small v-if="k==='rail'&&world.enabled.rail&&world.railError">Часть тайлов железных дорог недоступна.</small>
      <small v-if="k==='trains'&&!live">Выберите «Сейчас» для поездов</small>
      <button v-else-if="k==='trains'&&world.enabled.trains" @click="emit('fly',[-71.06,42.355],125000)">К поездам Бостона ↗</button>
      <template v-if="k==='birds'&&world.enabled.birds">
        <button @click="emit('fly',[-6,27],3500000)">Португалия → Мали ↗</button>
        <input type="range" min="0" max="100" step=".1" v-model.number="world.progress" aria-label="Прогресс по замерам"/>
        <small>Прогресс по замерам · {{world.progress}} %</small>
        <small v-for="p in world.rows.filter(r=>r.kind==='birds')" :key="p.id" :style="{color:tracks.find(t=>t.id===p.id)?.color}">{{p.name}} · {{p.lines[1]}}</small>
      </template>
    </div>
    <template v-if="world.rows.length">
      <label>Таблички на глобусе<input type="checkbox" v-model="world.labels"/></label>
      <input type="search" v-model="query" @input="limits=40" placeholder="Объект, страна или маршрут" aria-label="Поиск по включённым слоям"/>
      <div class="list">
        <button v-for="p in items.slice(0,limits)" :key="p.id" @click="pick(p)" :aria-pressed="world.selected===p.id">
          {{p.name}}<small :style="{color:p.color??groups[p.kind][1]}">{{p.label}}</small>
        </button>
        <button v-if="items.length>limits" @click="limits+=40">Показать ещё</button>
        <small v-if="!items.length">Совпадений нет</small>
      </div>
    </template>
  </section>
</template>
<style scoped>
.world{padding:14px var(--gutter);display:grid;grid-template-columns:minmax(0,1fr);gap:11px;border-bottom:1px solid var(--line);font:600 12px var(--body)}
strong,label{display:flex;align-items:center;gap:7px}
strong,b,button:hover,button[aria-pressed=true]{color:var(--accent)}
strong{font:700 12px var(--mono);letter-spacing:.04em}
label{cursor:pointer}
i{width:7px;height:7px;border-radius:50%}
input{accent-color:var(--accent);margin-left:auto}
input[type=range],input[type=search]{width:100%;margin:6px 0 0}
input[type=search],button{padding:7px;border-radius:3px;background:var(--panel);border:1px solid var(--line);text-align:left}
button{margin-top:5px}
small{display:block;color:var(--muted);font:10px/1.5 var(--mono);overflow-wrap:anywhere}
.list{max-height:210px;overflow:auto;scrollbar-width:thin}
.list button{width:100%;overflow-wrap:anywhere;background:none;border:none;border-bottom:1px solid var(--line)}
.report{width:100%;display:block}
.world a,summary{display:block;color:#9bd6ff;font:11px/1.5 var(--mono);padding:5px 0;cursor:pointer}
.world a:hover,summary:hover{color:var(--accent)}
</style>
