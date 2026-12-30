<script setup lang="ts">
import {Globe} from '@lucide/vue'
import {computed,ref,onBeforeUnmount} from 'vue'
import {keys,layers,lookup,utc,type Connectivity} from './connectivity'
import type {Point} from './orbit'
const props=defineProps<{net:Connectivity,live:boolean}>()
const emit=defineEmits<{fly:[p:Point,h:number]}>()
const q=ref(''),answer=ref(''),filter=ref('')
const headlines=computed(()=>{
  const seen=new Set<string>()
  return props.net.newsRows.flatMap(row=>(row.links??[]).flatMap(article=>{
    if(seen.has(article.title))return []
    seen.add(article.title)
    return [{...article,point:row.point,place:row.name}]
  }))
})
let request:AbortController|undefined
function cancel(){
  request?.abort()
  answer.value=''
  const net=props.net
  if(net.trace?.point?.join(',')===net.selected)net.selected=''
  net.trace=undefined
}
function locate(){
  const point=props.net.trace?.point
  if(!point)return
  props.net.selected=point.join(',')
  emit('fly',point,3500000)
}
onBeforeUnmount(cancel)
async function find(){
  cancel()
  const {signal}=request=new AbortController()
  answer.value='Запрос…'
  try{
    const result=await lookup(q.value.trim(),signal)
    if(signal.aborted)return
    props.net.trace=result
    answer.value=result.summary+' · '+(result.location?'Регистрация сети — '+result.location:'Страна регистрации неизвестна. Метки нет.')
    locate()
  }catch{if(!signal.aborted)answer.value='Проверьте публичный IP или домен. Данные не получены.'}
}
</script>
<template>
  <section class="connectivity">
    <strong><Globe :size="16"/>ИНТЕРНЕТ И НОВОСТИ</strong>
    <small v-if="!live">Для событий выберите «Сейчас»</small>
    <div v-for="k in keys" :key="k">
      <label><i :style="{background:layers[k][1]}"/>
        {{layers[k][0]}}
        <input type="checkbox" v-model="net.feeds[k].enabled" :disabled="!live&&k!=='cables'"/>
      </label>
      <small>{{layers[k][2]}}
        <template v-if="net.feeds[k].fetched"> · {{k==='cables'?net.cables.length:k==='news'?net.newsRows.length:net.feeds[k].rows.length}} · {{utc(net.feeds[k].fetched)}}</template>
        <span v-if="net.feeds[k].busy"> · загрузка…</span>
      </small>
      <small v-if="net.feeds[k].error" role="alert">{{net.feeds[k].error}}</small>
      <details v-if="k==='cables'&&net.cables.length">
        <summary>Трассы · TeleGeography</summary>
        <a href="https://www.submarinecablemap.com/" target="_blank" rel="noopener noreferrer">Submarine Cable Map ↗</a> ·
        <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noopener noreferrer">CC BY-SA 4.0</a>
        <input v-model="filter" type="search" placeholder="Название кабеля" aria-label="Название кабеля"/>
        <div class="list">
          <button v-for="c in net.cables.filter(c=>c.properties.name.toLowerCase().includes(filter.toLowerCase())).slice(0,40)"
            :key="c.properties.id" @click="$emit('fly',c.geometry.coordinates[0][0],2400000)">{{c.properties.name}}</button>
        </div>
      </details>
    </div>
    <small v-if="net.feeds.bgp.enabled">До 10 сетей. Страна регистрации AS. Снимок RIS и время сбоя могут различаться.</small>
    <template v-if="net.feeds.news.enabled&&live">
      <div class="regions">
        <button v-for="(name,code) in {'':'Все',RU:'Россия',UA:'Украина'}" :key="code"
          :aria-pressed="net.region===code" @click="net.region=code;net.selected=''">{{name}}</button>
      </div>
      <small>RSS · {{net.coverage||'—'}} лент · за 48 ч {{net.regional.busy?'· загрузка…':''}}<br/>
        Россия и Украина · по упоминанию города в заголовке. «Все» включает GDELT.</small>
      <small v-if="net.regional.error" role="alert">{{net.regional.error}}</small>
      <div v-if="headlines.length" class="list headlines">
        <button v-for="a in headlines" :key="a.title" @click="net.selected=a.point.join(',');emit('fly',a.point,1800000)">
          <small>{{a.place}} · {{a.publisher}}</small>
          <b dir="auto">{{a.title}}</b>
        </button>
      </div>
      <small v-else-if="!net.regional.busy&&!net.feeds.news.busy">Нет заголовков с координатами.</small>
    </template>
    <template v-if="net.pins.length">
      <label>Таблички на глобусе<input type="checkbox" v-model="net.labels"/></label>
      <details>
        <summary>Места · {{net.pins.length}}</summary>
        <div class="list"><button v-for="p in net.pins" :key="p.id" @click="net.selected=p.id;$emit('fly',p.point,1800000)">
          {{p.name}} · {{p.events.length}}
        </button></div>
      </details>
    </template>
    <details>
      <summary>Сетевой след · IP / домен</summary>
      <small>Домен передаётся Google DNS, один публичный IP — RIPEstat. Метка указывает центр страны регистрации сети.</small>
      <form @submit.prevent="find">
        <input type="text" aria-label="Публичный IP или домен" v-model="q" maxlength="253" placeholder="example.org" @input="cancel"/>
        <button :disabled="!q.trim()">Найти</button>
      </form>
      <output>{{answer}}</output>
      <div v-if="net.trace" class="trace-actions">
        <button v-if="net.trace.point" @click="locate">На карте ↗</button>
        <button @click="cancel();q=''">Очистить</button>
      </div>
    </details>
  </section>
</template>
<style scoped>
.connectivity{padding:14px var(--gutter);display:grid;grid-template-columns:minmax(0,1fr);gap:11px;border-bottom:1px solid var(--line);font:12px var(--body)}
.trace-actions{display:flex;justify-content:space-between}
.trace-actions button:first-child{color:var(--accent)}
strong{display:flex;align-items:center;gap:7px;color:var(--accent);font:700 12px var(--mono);letter-spacing:.04em}
label{font-weight:700}
label i{width:7px;height:7px;border-radius:50%}
input[type=checkbox]{accent-color:var(--accent);margin-left:auto}
summary:hover,button:hover,a:hover{color:var(--accent)}
.list button{overflow-wrap:anywhere;border-bottom:1px solid var(--line)}
form button{padding:6px 9px;border:1px solid var(--line);border-radius:3px}

label,form{display:flex;align-items:center;gap:6px;cursor:pointer}
small,output{display:block;color:var(--muted);font:10px/1.6 var(--mono);overflow-wrap:anywhere;margin-top:3px}
small[role=alert]{color:#ffb36b}
summary,a,button{cursor:pointer;color:var(--fg);text-align:left;padding:5px 0}
.list{display:grid;max-height:152px;overflow:auto}
.regions{display:flex;gap:4px}
.regions button{flex:1;text-align:center;border:1px solid var(--line);border-radius:3px}
.regions button[aria-pressed=true]{color:var(--accent);border-color:currentColor}
.list.headlines{max-height:260px;overscroll-behavior:contain;line-height:1.45}
.headlines small{color:#86e6ab;margin-bottom:3px}
input:not([type=checkbox]){background:#ffffff08;border:1px solid #ffffff36;min-width:0;width:100%;padding:6px;color:white}
</style>
