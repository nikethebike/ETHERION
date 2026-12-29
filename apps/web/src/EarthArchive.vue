<script setup lang="ts">
import {computed,onBeforeUnmount,ref,shallowRef,watch} from 'vue'
import {dates,explain,metrics,sources,type ArchiveQuery,type Comparison,type Metric} from './earthArchive'
import type {Point} from './orbit'

const props=defineProps<{center:Point,phase:string,speechError:string}>()
const emit=defineEmits<{close:[],read:[message:string]}>()
const today=new Date().toISOString().slice(0,10)
const year=Number(today.slice(0,4))-(today.slice(5)<'08-30'?1:0)
const aral=ref(false)
const source=ref<keyof typeof sources>('landsat-c2-l2')
const before=ref((year-20)+'-08-15'),after=ref(year+'-08-15')
const firstYear=computed(()=>source.value==='landsat-c2-l2'?1982:2015)
const km=ref(40),days=ref(15),clouds=ref(30),divider=ref(50)
const metric=ref<Metric>('water'),highlight=ref(false)
const busy=ref(false),error=ref('')
const data=shallowRef<Comparison>()
const area=computed(()=>aral.value?'Аральское море':'Центр карты')
const point=computed(()=>aral.value?[59.6,45.5]:props.center)
const query=computed(()=>new URLSearchParams({
  lon:point.value[0].toFixed(4),lat:point.value[1].toFixed(4),km:String(km.value),
  clouds:String(clouds.value),days:String(days.value),before:before.value,after:after.value,source:source.value
}).toString())
const report=computed(()=>data.value?explain(data.value,metric.value,sources[source.value],area.value):'')
const change=computed(()=>data.value?.changes[metric.value])
let task:AbortController|undefined
function reset(){
  task?.abort()
  busy.value=false
  data.value=undefined
  error.value=''
}
watch(query,reset,{flush:'sync'})
onBeforeUnmount(reset)
function choose(preset:boolean){
  aral.value=preset
  km.value=preset?320:40
  if(preset)metric.value='water'
}
function timeline(value:string,y:number){
  const next=String(y)+(value.slice(4)||'-08-15')
  return y<firstYear.value?firstYear.value+'-01-01':next>today?today:
    new Date(next).toISOString().slice(0,10)===next?next:y+'-02-28'
}
watch(source,()=>{
  if(+before.value.slice(0,4)<firstYear.value)before.value=timeline(before.value,firstYear.value)
  if(after.value<=before.value)after.value=timeline(after.value,+today.slice(0,4))
})
async function load(signal?:AbortSignal){
  reset()
  if(!before.value||!after.value||before.value>=after.value||after.value>today||+before.value.slice(0,4)<firstYear.value){
    error.value='Проверьте даты. Для '+sources[source.value]+' выберите годы начиная с '+firstYear.value+'.'
    return error.value
  }
  task=new AbortController()
  const current=task
  busy.value=true
  try{
    const response=await fetch('/api/orbit/earth-archive?'+query.value,{
      headers:{'X-Etherion':'web'},signal:signal?AbortSignal.any([signal,current.signal]):current.signal})
    if(!response.ok)throw Error()
    const result=await response.json()
    if(current.signal.aborted||signal?.aborted)return ''
    if(result.error)return error.value=result.error
    data.value=result
    return report.value
  }catch{
    if(current.signal.aborted||signal?.aborted)return ''
    return error.value='Не удалось получить снимки. Проверьте сеть, расширьте окно дат или выберите другую область.'
  }finally{if(current===task)busy.value=false}
}
function start(request:ArchiveQuery,signal:AbortSignal){
  choose(request.aral)
  source.value='landsat-c2-l2'
  before.value=(year-request.years)+'-08-15'
  after.value=year+'-08-15'
  metric.value=request.metric
  return load(signal)
}
defineExpose({start})
</script>
<template>
  <div class="archive" role="region" aria-label="Архив снимков Земли">
    <main>
      <header><b>М.А.Р.К &nbsp; / &nbsp; EARTH ARCHIVE</b><button @click="emit('close')">К глобусу ×</button></header>
      <div class="image-area">
        <div v-if="data" class="pair">
          <img :src="'data:image/png;base64,'+data.images[1].png" alt="После"/>
          <img :src="'data:image/png;base64,'+data.images[0].png" alt="До" :style="{clipPath:'inset(0 '+(100-divider)+'% 0 0)'}"/>
          <img v-if="highlight&&change" :src="'data:image/png;base64,'+change.png" alt="Изменения"/>
          <span class="line" :style="{left:divider+'%'}"><i>‹ ›</i></span>
          <strong v-for="(image,i) in data.images" :key="i" :class="{end:i}">{{i?'ПОСЛЕ':'ДО'}}<br>{{dates(image)}}</strong>
          <input type="range" min="0" max="100" v-model.number="divider" aria-label="Разделитель до и после"/>
        </div>
        <div v-else class="intro" role="status">
          <b>{{area}}</b>
          <p>{{error||(busy?'Ищу сцены и собираю два снимка. Это может занять несколько минут.':'Настройте даты и нажмите «Сравнить».')}}</p>
          <progress v-if="busy"/>
        </div>
      </div>
      <footer>{{area}} · {{km}} × {{km}} км · {{sources[source]}}<br>
        <template v-if="highlight&&data"><span>■ Появилось</span> &nbsp; <em>■ Исчезло</em> · </template>Тёмный фон — нет данных
      </footer>
    </main>
    <aside>
      <h3>Архив снимков</h3>
      <div class="row"><button :aria-pressed="!aral" @click="choose(false)">Центр карты</button><button :aria-pressed="aral" @click="choose(true)">Арал</button></div>
      <small>{{point[1].toFixed(4)}}° / {{point[0].toFixed(4)}}° · Область и даты передаются Microsoft Planetary Computer.</small>
      <div class="row">
        <select v-model="source" aria-label="Спутник">
          <option v-for="(name,id) in sources" :key="id" :value="id">{{name}}</option>
        </select>
        <select v-model="km" aria-label="Ширина области"><option v-for="n in [10,40,100,320]" :key="n" :value="n">{{n}} км</option></select>
      </div>
      <label>До<input type="date" v-model="before" :min="firstYear+'-01-01'" :max="after"/></label>
      <input type="range" aria-label="Год до" :min="firstYear" :max="+today.slice(0,4)" :value="+before.slice(0,4)" @input="before=timeline(before,($event.target as HTMLInputElement).valueAsNumber)"/>
      <label>После<input type="date" v-model="after" :min="before" :max="today"/></label>
      <input type="range" aria-label="Год после" :min="firstYear" :max="+today.slice(0,4)" :value="+after.slice(0,4)" @input="after=timeline(after,($event.target as HTMLInputElement).valueAsNumber)"/>
      <label>Окно съёмки<select v-model="days"><option :value="0">Точно в дату</option><option :value="15">±15 дней</option><option :value="30">±30 дней</option></select></label>
      <label>Облачность сцены до {{clouds}} %<input type="range" v-model.number="clouds" step="5" min="0" max="100"/></label>
      <button class="primary" @click="busy?reset():load()">{{busy?'Отменить':'Сравнить'}}</button>
      <select v-model="metric" aria-label="Что сравнить"><option v-for="(name,id) in metrics" :value="id" :key="id">{{name}}</option></select>
      <template v-if="data&&change">
        <label><input type="checkbox" v-model="highlight"/>Выделить изменения</label>
        <b>{{change.before.toLocaleString('ru')}} % → {{change.after.toLocaleString('ru')}} %</b>
        <p>{{report}}</p>
        <button @click="emit('read',report)">{{phase==='speaking'?'Остановить речь':phase==='thinking'?'Остановить синтез':'Озвучить Марком'}}</button>
        <small v-if="speechError" role="alert">{{speechError}}</small>
        <details><summary>Источники и даты съёмки</summary>
          <div v-for="(frame,i) in data.images" :key="i"><h4>{{i?'После':'До'}}</h4>
            <a v-for="item in frame.items" :key="item.id" target="_blank" rel="noopener noreferrer"
              :href="'https://planetarycomputer.microsoft.com/api/stac/v1/collections/'+source+'/items/'+encodeURIComponent(item.id)">
              {{item.date}} · ☁ {{item.clouds}} % ↗<br>{{item.id}}</a>
          </div>
        </details>
      </template>
    </aside>
  </div>
</template>
<style scoped>
.archive{position:absolute;inset:0;z-index:6;display:grid;grid-template-columns:1fr clamp(320px,25vw,390px);background:#090b0d;color:#eee;font-size:13px;color-scheme:dark}
main{display:grid;grid-template-rows:auto 1fr auto;min-width:0;min-height:0;background:radial-gradient(circle,#17252a,transparent 72%)}
header,footer{padding:14px 20px;font:12px/1.6 var(--mono)}
header,.row,label{display:flex;align-items:center;justify-content:space-between;gap:8px}
header b,h3,aside b,summary{color:var(--accent)}
.image-area{display:grid;place-items:center;container-type:size;min-height:0;overflow:hidden}
.pair{position:relative;width:min(100cqw,100cqh);aspect-ratio:1;overflow:hidden}
img,.pair input{position:absolute;inset:0;width:100%;height:100%;margin:0}
.pair input{opacity:0;cursor:ew-resize;touch-action:none}
.pair:focus-within{outline:2px solid var(--accent);outline-offset:-2px}
.line{position:absolute;height:100%;border-left:2px solid var(--accent);filter:drop-shadow(0 1px 3px #000)}
i{position:absolute;top:50%;transform:translate(-50%,-50%);background:var(--accent);color:black;border-radius:50%;padding:8px;font:bold 16px monospace;white-space:nowrap}
strong{position:absolute;top:10px;left:8px;background:#090909dc;padding:8px;font:11px/1.5 var(--mono);max-width:45%}
.end{left:auto;right:8px;text-align:right}
.intro{max-width:370px;padding:24px;text-align:center}
.intro b{font-size:24px}
aside{display:flex;flex-direction:column;gap:12px;overflow:auto;background:#111;border-left:1px solid #333;padding:18px}
aside>*{flex-shrink:0}
h3,p{margin:0;line-height:1.55}
button,select,input[type=date]{background:#222529;border:1px solid #373b3d;color:#eee;border-radius:5px;padding:9px;font:inherit;cursor:pointer}
button[aria-pressed=true],.primary{background:var(--accent);color:#111;font-weight:800}
.row>*{flex:1}
input,progress{accent-color:var(--accent);min-width:0}
label input[type=range]{width:32%}
label:has(input[type=checkbox]){justify-content:flex-start}
small,footer{color:#b4bdc3;line-height:1.55}
footer span,a{color:#40e6d7}
em{color:#ff8b4d;font-style:normal}
summary{cursor:pointer}
a{display:block;overflow-wrap:anywhere;margin:10px 0;font:11px/1.5 var(--mono)}
@media(max-width:760px){.archive{grid-template-columns:1fr;grid-template-rows:55% 45%}header,footer{padding:5px 10px;font-size:10px}}
</style>
