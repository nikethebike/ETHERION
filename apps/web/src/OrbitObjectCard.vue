<script setup lang="ts">
import {computed,ref,onBeforeUnmount} from 'vue'
import {X,Volume2,Scan,ArrowUpRight,RefreshCw} from '@lucide/vue'
import type {OrbitObject} from './orbitRegistry'
import PlaceLocator from './PlaceLocator.vue'
import OrbitModel from './OrbitModel.vue'
const props=defineProps<{object:OrbitObject,loading:boolean,partial:boolean,phase:string}>()
defineEmits<{close:[],project:[],speak:[],refresh:[],missing:[]}>()
const tabs=['Обзор','Характеристики','Медиа','Источники']
const tab=ref(0),model=ref(false)
const body=ref<HTMLElement>()
function switchTab(index:number){
  tab.value=index
  if(index===2)body.value?.scrollTo(0,0)
}
const photo=computed(()=>props.object.media.photo)
// Let a fast photo lookup finish before parsing a second GLB for the preview.
const previewDue=ref(false)
const previewTimer=window.setTimeout(()=>previewDue.value=true,500)
onBeforeUnmount(()=>clearTimeout(previewTimer))
const rows=computed(()=>{
  const {metadata:m,identity:i,telemetry:t}=props.object
  if(tab.value===1)return {...i,...m,...t}
  const keys=['Статус','Часовой пояс','Высота местности','Погода сейчас','Ветер','Влажность','Валюта','Телефонный код','До выбранной точки','Категория','Описание','История миссии','Оператор','Статус SATCAT','Дата запуска','Орбита',
    'Авиакомпания','Модель','Вылет · справочно','Прилёт · справочно','Тип','Флаг','Страна MMSI','Пункт назначения']
  return {...i,...Object.fromEntries(keys.filter(k=>m[k]).map(k=>[k,m[k]])),...t}
})
const country=computed(()=>{const m=props.object.metadata;return m['Флаг']||m['Страна регистрации']||m['Страна · UCS 2023']||m['Страна MMSI']})
const sources=computed(()=>[...props.object.sources,...(photo.value?[{name:photo.value.license+' · '+photo.value.author,url:photo.value.source}]:[])])
</script>
<template>
  <section class="intel" aria-label="Карточка выбранного объекта">
    <div class="bar"><span>{{object.kind}} &nbsp; / &nbsp; {{object.placeKind?object.iso||'GEO':object.id.slice(1).toUpperCase()}}</span>
      <button aria-label="Снять выбор" @click="$emit('close')"><X/></button>
    </div>
    <div class="body" ref="body">
      <figure>
        <PlaceLocator v-if="object.point" :point="object.point" :flag="object.flag"/>
        <a v-else-if="photo&&!model" :href="photo.source" target="_blank" rel="noopener noreferrer">
          <img :src="photo.src" :alt="object.name" referrerpolicy="no-referrer" @error="$emit('missing')"/>
        </a>
        <OrbitModel v-else-if="model||!loading||previewDue" :key="object.media.model" :model="object.media.model"/>
        <span v-else>Загрузка изображения…</span>
      </figure>
      <div class="credit">
        <template v-if="photo&&!model">
          <a :href="photo.source" target="_blank" rel="noopener noreferrer">{{photo.author}}</a> ·
          <a :href="photo.licenseUrl" target="_blank" rel="noopener noreferrer">{{photo.license}}</a>
        </template>
        <template v-else>{{object.media.caption}}</template>
      </div>
      <h2>{{object.name}}</h2>
      <div class="country" v-if="country"><img v-if="object.flag" :src="object.flag" alt=""/>
        {{object.identity.MMSI&&!object.metadata['Флаг']?'MMSI · ':''}}{{country}}</div>
      <div class="actions">
        <button :disabled="phase!=='ready'" @click="$emit('speak')"><Volume2/>{{phase==='speaking'?'Говорю':phase==='thinking'?'Синтез…':'Рассказать'}}</button>
        <button :disabled="phase!=='ready'" @click="$emit('project')"><Scan/>Проекция</button>
      </div>
      <div class="tabs">
        <button v-for="(label,i) in tabs" :key="label" :aria-pressed="tab===i" @click="switchTab(i)">{{label}}</button>
      </div>
      <div class="content">
        <small v-if="loading" role="status">Загружаю справку…</small>
        <button v-else-if="partial" class="retry" @click="$emit('refresh')"><RefreshCw/>Часть данных недоступна · повторить</button>
        <dl v-if="tab<2">
          <div v-for="(value,key) in rows" :key="key" :class="{long:(value?.length||0)>48}"><dt>{{key}}</dt><dd>{{value}}</dd></div>
        </dl>
        <small v-if="tab<2&&object.point&&object.identity['Население']">Население по справочнику GeoNames. Год оценки может отличаться от даты обновления записи.</small>
        <template v-if="tab===2">
          <p v-if="object.point">Жёлтая метка показывает {{object.placeKind==='country'?'ориентировочный центр территории':'координаты населённого пункта'}}.</p>
          <button v-else-if="photo" class="choice" @click="model=!model">{{model?'Показать снимок':'Показать модель'}}</button>
          <p v-else-if="!loading">Подтверждённое фото недоступно.</p>
          <p v-if="!object.point">{{object.media.caption}}. Внешний вид и масштаб могут отличаться.</p>
        </template>
        <template v-else-if="tab===3">
          <a v-for="s in sources" :key="s.url" class="source" :href="s.url" target="_blank" rel="noopener noreferrer">{{s.name}}<ArrowUpRight/></a>
          <p v-if="object.identity.NORAD">Положение и скорость рассчитаны по SGP4. Данные UCS относятся к архиву и могут устареть.</p>
          <p v-if="object.identity.MMSI">Страна выдачи MMSI может отличаться от текущего флага.</p>
        </template>
      </div>
    </div>
    <div class="foot"><slot/></div>
  </section>
</template>
<style scoped>
.intel{min-height:0;min-width:0;background:#0d0d0d;display:flex;flex-direction:column;border-right:1px solid var(--line);font-size:13px;overflow-wrap:anywhere}
.bar,.actions,.source,.tabs,.actions button,.retry{display:flex;align-items:center;justify-content:space-between;gap:7px}
.bar{padding:10px 16px;font:500 11px var(--mono);letter-spacing:.13em;text-transform:uppercase;color:var(--accent)}
.bar button{padding:4px;color:#ddd}
.body{overflow:auto;flex:1;scrollbar-width:thin;scrollbar-color:#454545 transparent}
figure{margin:0;aspect-ratio:1.6;overflow:hidden;background:radial-gradient(ellipse at 42% 45%,#2c333b,#111419 66%,#070707)}
figure a,img{display:block;width:100%;height:100%;object-fit:contain}
.credit,.country,.content small,.retry{font:11px/1.5 var(--mono);color:var(--muted)}
.credit,.country{padding:5px 16px}
.country{display:flex;align-items:center;gap:7px}
.country img{width:20px;height:15px}
h2{font:800 21px/1.25 var(--body);margin:10px 16px 0}
.actions{padding:12px 16px}
.actions button,.choice{flex:1;justify-content:center;background:#232323;padding:9px 5px;font-weight:700}
.actions button:first-child{background:var(--accent);color:#101010}
.intel figure :deep(svg){width:100%;height:100%}
.intel :deep(svg){width:16px;height:16px}
.tabs{font-size:11px;padding:0 10px;border-bottom:1px solid #333;position:sticky;top:0;background:#0d0d0d;gap:2px}
.tabs button{padding:10px 1px;border-radius:0;border-bottom:2px solid transparent;color:#bbb}
.tabs [aria-pressed=true]{color:var(--accent);border-color:currentColor}
.content{padding:12px 16px}
dl{margin:0}
dl div{display:grid;grid-template-columns:39% 1fr;gap:8px;border-bottom:1px solid #252525;padding:8px 0}
dt{color:#aaa;font-size:12px}
dd{margin:0;text-align:right;font-weight:650}
dl .long{grid-template-columns:1fr;gap:4px}
.long dd{text-align:left}
a{color:inherit}
.source{padding:10px 0;text-decoration:none;border-bottom:1px solid #333}
a:hover,.retry:hover{color:var(--accent)}
.foot{border-top:1px solid #333;padding:10px 16px}
.foot :deep(button){font-size:12px;padding:6px;color:var(--accent)}
@media(max-height:700px){figure{max-height:150px;width:100%}}
@media(max-width:800px){
  figure{height:clamp(90px,15dvh,145px);width:100%;aspect-ratio:auto}
  h2{font-size:17px;margin-top:3px}
  .bar,.actions,.foot{padding:5px 12px}
  .tabs{font-size:clamp(10px,3vw,12px)}
}
</style>
