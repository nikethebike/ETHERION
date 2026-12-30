<script setup lang="ts">
import {computed, defineAsyncComponent, onBeforeUnmount, onMounted, ref, watch} from 'vue'
import {ArrowUpRight, Volume2, VolumeX, Square, X, Radio, RotateCw} from '@lucide/vue'
import Globe from './Globe.vue'
import {assembleSound, dockSound, duckSound, effects, retractSound, toggleEffects} from './projectionSound'
import AssistantMark from './AssistantMark.vue'
import {link, summary, type Brief} from './research'

const props=defineProps<{data:Brief, phase:string, current:number, error:string, voiceLevel:()=>number}>()
defineEmits<{close:[], stop:[], play:[]}>()
const PlaceLocator=defineAsyncComponent(()=>import('./PlaceLocator.vue'))
const OrbitModel=defineAsyncComponent(()=>import('./OrbitModel.vue'))
const failedImage=ref(false)
const photo=computed(()=>{
  const p=props.data.photo
  if(failedImage.value)return null
  if(props.data.orbit&&p&&/^https:\/\/(?:t\.plnspttrs\.net|(?:thumb|upload)\.wikimedia\.org)\//.test(p.src)
    &&/^https:\/\/(?:www\.planespotters\.net\/photo|commons\.wikimedia\.org\/wiki)\//.test(p.source))return p
  return p && /^data:image\/(?:jpeg|png);base64,/.test(p.src) &&
    p.source.startsWith('https://commons.wikimedia.org/wiki/File:') ? p : null
})
const sequence=ref(0)
const closeButton=ref<HTMLButtonElement>()
onMounted(()=>{
  closeButton.value?.focus({preventScroll:true})
  assembleSound(props.phase==='speaking')
})
watch(()=>props.phase, phase=>duckSound(phase==='speaking'))
onBeforeUnmount(retractSound)
function rebuild() {
  sequence.value++
  assembleSound(props.phase==='speaking')
}
const active=computed(()=>props.phase!=='ready')
const stage=computed(()=>!props.data.complete ? props.error?'Поиск прерван':'Сбор данных' :
  props.phase==='speaking'?'Говорю':props.phase==='thinking'?'Синтез речи':'Обзор')
const steps=computed(()=>props.data.orbit?[
  ['Объект',true],['Параметры',true],['Источники',true],['Проекция',true]
]:[
  ['Запрос',true],['Википедия',!!props.data.wiki],['Google Новости',!!props.data.news?.length],
  ['Проекция',props.data.complete]
])
</script>

<template>
  <div class="projection" role="dialog" aria-modal="true" aria-label="Проекция М.А.Р.К">
    <div class="p-head">
      <div class="brand"><AssistantMark mark compact/>HIGH <b>М.А.Р.К</b></div>
      <span class="code-label">ПРОЕКЦИЯ</span>
      <div class="controls">
        <button aria-label="Звуки проекции" :aria-pressed="effects"
                :title="effects?'Отключить звуки проекции':'Включить звуки проекции'"
                @click="toggleEffects(phase==='speaking')">
          <Volume2 v-if="effects"/><VolumeX v-else/>
        </button>
        <button aria-label="Повторить сборку" title="Повторить сборку" @click="rebuild"><RotateCw/></button>
        <button ref="closeButton" aria-label="Закрыть проекцию" @click="$emit('close')"><X/></button>
      </div>
    </div>
    <div class="board" :key="sequence">
      <div class="horizon" aria-hidden="true"></div>
      <svg class="wires" viewBox="0 0 1000 500" preserveAspectRatio="none" fill="none" aria-hidden="true">
        <g v-for="side in [1,-1]" :key="side" :transform="side===1?'':'translate(1000 0) scale(-1 1)'">
          <g v-for="(d,i) in ['M372 220 L334 182 V151 L313 130 H265','M348 250 H264','M372 280 L334 318 V345 L313 366 H265']"
             :key="i" :style="{'--n':i}">
            <path :d="d" pathLength="1" class="wire"/>
            <path :d="d" pathLength="1" class="signal"/>
          </g>
        </g>
      </svg>
      <div class="focus">
        <h1>{{data.subject}}</h1>
        <div class="code-label live" role="status"><Radio/> {{stage}}</div>
        <div class="sphere">
          <Globe :scanning="!data.complete" :speaking="phase==='speaking'" :portrait="!!photo||!!data.orbit" :voice-level="voiceLevel"/>
          <div v-if="data.orbit&&!photo" class="model"><PlaceLocator v-if="data.orbit.point" :point="data.orbit.point" :flag="data.orbit.flag"/><OrbitModel v-else :model="data.orbit.media.model"/></div>
          <AssistantMark v-if="!photo&&!data.orbit" mark class="projection-mark"
                         :phase="!data.complete?'thinking':phase"/>
          <div class="reticle" aria-hidden="true"><i v-for="i in 4" :key="i"></i></div>
          <template v-if="photo">
            <a class="portrait" :class="{wide:!!data.orbit}" :href="photo.source" target="_blank" rel="noopener noreferrer">
              <img referrerpolicy="no-referrer" @error="failedImage=true" :src="photo.src" :alt="data.wiki?.title || data.subject"/>
            </a>
            <svg class="bracket" viewBox="0 0 200 260" preserveAspectRatio="none" aria-hidden="true">
              <path d="M1 43 V17 L17 1 H52 M148 1 H199 V43 M199 217 V243 L183 259 H148 M52 259 H1 V217"
                    pathLength="1" stroke="currentColor" stroke-width="2" fill="none"/>
            </svg>
          </template>
        </div>
        <div class="credit">
          <template v-if="photo">
            <a :href="photo.source" target="_blank" rel="noopener noreferrer">{{photo.author}}</a>
            · <a :href="photo.licenseUrl.startsWith('https://creativecommons.org/') ? photo.licenseUrl : photo.source"
                 target="_blank" rel="noopener noreferrer">{{photo.license}}</a>
          </template>
          <template v-else-if="data.orbit">{{data.orbit.media.caption}}</template>
          <template v-else-if="!data.complete">Поиск изображения</template>
          <template v-else>Без фотографии</template>
        </div>
        <button class="listen" v-if="active||data.complete" @click="active?$emit('stop'):$emit('play')">
          <Square v-if="active" fill="currentColor"/><Volume2 v-else/>
          {{active?'Остановить':'Озвучить справку'}}
        </button>
        <div v-if="error" class="error" role="alert">{{error}}</div>
      </div>
      <div class="stack facts">
        <div class="code-label">01 &nbsp; / &nbsp; Справка</div>
        <template v-if="data.orbit">
          <div class="fragment" v-for="(fact,i) in summary(data)" :key="i" :class="{lit:current===i&&phase==='speaking'}" :style="{'--n':i}">
            <div class="code-label">{{data.orbit.kind}} · 0{{i+1}}</div>{{fact}}
          </div>
        </template>
        <template v-else-if="data.wiki">
          <a class="fragment" v-for="(fact,i) in data.wiki.facts" :key="i" @animationstart.self="dockSound(i,false)"
             :class="{lit:current===i && phase==='speaking'}" :style="{'--n':i}"
             :href="link(data.wiki.url)" target="_blank" rel="noopener noreferrer">
            <div class="code-label">Википедия &nbsp; · &nbsp; 0{{i+1}} <ArrowUpRight/></div>
            {{fact}}
          </a>
        </template>
        <p v-else-if="data.wiki===undefined && !error" class="loading">Ищу статью</p>
        <p v-else>{{data.failed.includes('wiki')?'Википедия недоступна.':'Нет однозначной справки. Уточните имя или название.'}}</p>
      </div>
      <div class="stack press">
        <div class="code-label">02 &nbsp; / &nbsp; {{data.orbit?'Параметры':'Google Новости'}}</div>
        <template v-if="data.orbit">
          <div class="fragment">{{Object.values(data.orbit.identity).join(' · ')}}</div>
          <div class="fragment">{{Object.entries(data.orbit.telemetry).map(([k,v])=>k+' '+v).join(' · ')}}</div>
          <div class="fragment"><div class="code-label">Источники</div>
            <a v-for="s in data.orbit.sources" :key="s.url" class="reference" :href="s.url.startsWith('https://')?s.url:undefined" target="_blank" rel="noopener noreferrer">{{s.name}} ↗ </a>
          </div>
        </template>
        <template v-else-if="data.news?.length">
          <a class="fragment" v-for="(item,i) in data.news" :key="item.url" @animationstart.self="dockSound(i,true)" :style="{'--n':i}"
             :class="{lit:!data.wiki && !i && current===1 && phase==='speaking'}"
             :href="link(item.url)" target="_blank" rel="noopener noreferrer">
            <div class="code-label">{{item.publisher}} &nbsp; {{item.date}} <ArrowUpRight/></div>
            {{item.title}}
          </a>
        </template>
        <p v-else-if="data.news===undefined && !error" class="loading">Запрашиваю публикации</p>
        <p v-else>{{data.failed.includes('news')?'Google Новости недоступны.':'Публикации не найдены.'}}</p>
      </div>
    </div>
    <div class="p-foot" :key="'foot'+sequence">
      <p class="subtitle" aria-live="polite">{{phase==='speaking'?summary(data)[current]:
        data.orbit?'Снимок карточки из Орбиты':!data.complete?'Поиск открытых источников':data.wiki?'Текст из Википедии · CC BY-SA. Откройте карточку, чтобы прочитать источник.':summary(data)[0]}}</p>
      <div class="track">
        <span v-for="[name,done] in steps" :key="String(name)" :class="{done}">{{name}}</span>
      </div>
      <div class="stamp">{{new Date(data.timestamp).toLocaleString('ru-RU')}} &nbsp; · &nbsp; {{data.orbit?'Орбита · М.А.Р.К':'Заголовки приведены по данным изданий'}}</div>
    </div>
  </div>
</template>

<style scoped>
.projection {
  position:fixed;inset:0;z-index:10;overflow:auto;isolation:isolate;
  background:radial-gradient(ellipse at center,#25250875,transparent 58%),#090a09;
  display:flex;flex-direction:column;--edge:#565418;
}
.projection:before {content:'';position:fixed;inset:0;pointer-events:none;z-index:-1;
  background:linear-gradient(#fff1 1px,transparent 1px),linear-gradient(90deg,#fff1 1px,transparent 1px);
  opacity:.25;background-size:48px 48px;mask-image:radial-gradient(ellipse,black,transparent 90%)}
.p-head,.code-label,.listen,.track {display:flex;align-items:center}
.p-head {justify-content:space-between;border-bottom:1px solid var(--line);padding:16px 3vw;background:#0a0a0a}
.controls {display:flex;gap:8px}
.controls [aria-pressed=true] {color:var(--accent)}
.controls [aria-pressed=false] {color:var(--muted)}
@media(max-width:440px){.p-head .code-label {display:none}}
.p-head button {padding:8px;border:1px solid #444}
.code-label,.track,.stamp {font:12px/1.5 var(--mono);letter-spacing:.08em;text-transform:uppercase;color:#b9b9af}
.board {position:relative;isolation:isolate;flex:1;display:grid;align-items:center;grid-template-columns:1fr 1.15fr 1fr;gap:4vw;
  padding:24px 4vw;width:min(100%,1650px);margin:auto;perspective:1500px}
.focus {grid-column:2;grid-row:1;text-align:center;min-width:0}
h1 {font-size:clamp(24px,2.4vw,48px);font-weight:800;line-height:1.16;letter-spacing:-.03em;
  text-transform:uppercase;margin:0 0 12px;overflow-wrap:anywhere;animation:arrive .5s ease both}
.live {justify-content:center;gap:9px;color:var(--accent);letter-spacing:.2em}
.sphere {position:relative;margin:10px auto 16px;max-width:min(47vh,460px);aspect-ratio:1;isolation:isolate}
canvas {position:absolute;inset:-12.5%;display:block;width:125%;pointer-events:none;filter:drop-shadow(0 0 6px #fff30041)}
.projection-mark {position:absolute;inset:38%;width:24%;background:#090a09;border-radius:20%}
.portrait {position:absolute;inset:19% 26%;display:block;clip-path:polygon(9% 0,100% 0,100% 94%,91% 100%,0 100%,0 6%);background:#080909}
.portrait img {display:block;width:100%;height:100%;object-fit:cover;object-position:50% 32%}
.bracket {position:absolute;inset:17.5% 24.5%;width:51%;height:65%;color:var(--accent);pointer-events:none;filter:drop-shadow(0 0 4px #fff30060)}
.bracket path {stroke-dasharray:1;animation:draw .72s ease both}
.credit {height:22px;font:11px/1.3 var(--mono);letter-spacing:.03em;color:#b9b9af;
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-bottom:6px}
.credit a {color:inherit;text-underline-offset:3px;text-decoration-color:#696958}
.credit a:hover {color:var(--accent)}
.reticle {position:absolute;inset:5%;pointer-events:none;color:var(--accent);animation:lock 1.4s cubic-bezier(.15,.7,.2,1) both}
.reticle i {position:absolute;width:7%;height:7%;border:solid;border-width:2px 0 0 2px}
.reticle i:nth-child(1){top:0;left:0}
.reticle i:nth-child(2){top:0;right:0;transform:rotate(90deg)}
.reticle i:nth-child(3){bottom:0;right:0;transform:rotate(180deg)}
.reticle i:nth-child(4){bottom:0;left:0;transform:rotate(270deg)}
.horizon {position:absolute;inset:0;z-index:-1;overflow:hidden;pointer-events:none}
.horizon:before {content:'';position:absolute;inset:57% -30% -32%;background:
  linear-gradient(#ccc33726 1px,transparent 1px),linear-gradient(90deg,#ccc33726 1px,transparent 1px);
  background-size:48px 36px;transform:perspective(330px) rotateX(66deg);
  mask-image:radial-gradient(ellipse at center,#000,transparent 63%);animation:grid 1.25s ease both}
.horizon:after {content:'';position:absolute;inset:0;
  background:radial-gradient(ellipse at center,#fff30017 0%,transparent 52%);animation:energy 2.4s ease both}
.wires {position:absolute;inset:0;z-index:-1;width:100%;height:100%;pointer-events:none;stroke:var(--accent)}
.wire {stroke-dasharray:1;stroke-width:1;opacity:.5;animation:draw .7s calc(.55s + var(--n)*.12s) ease both}
.signal {stroke-dasharray:.075 .925;stroke-width:2.5;filter:drop-shadow(0 0 5px #ffe300);
  animation:packet 2.9s calc(.65s + var(--n)*.25s) linear infinite backwards}
.listen {padding:10px 18px;border:1px solid var(--edge);gap:10px;margin:auto;font-size:14px}
.listen:hover {border-color:var(--accent)}
.error {font-size:14px;margin-top:12px}
.stack {position:relative;display:grid;gap:12px;min-width:0}
.facts {--entry:22%;--yaw:-32deg;grid-column:1;grid-row:1;transform:rotateY(7deg)}
.press {--entry:-22%;--yaw:32deg;transform:rotateY(-7deg)}
.fragment {display:block;background:linear-gradient(120deg,#1d1e16,#10110f);border:1px solid #404035;
  border-left:3px solid #8e892c;padding:15px 18px;color:white;text-decoration:none;
  font-size:clamp(14px,1.08vw,18px);line-height:1.48;overflow-wrap:anywhere;
  clip-path:polygon(0 0,calc(100% - 13px) 0,100% 13px,100% 100%,0 100%);
  position:relative;overflow:hidden;
  animation:dock .88s cubic-bezier(.16,.78,.26,1) both;animation-delay:calc(.74s + var(--n)*.19s)}
.fragment:after {content:'';position:absolute;inset:0;pointer-events:none;
  background:linear-gradient(105deg,transparent 28%,#fff30025 48%,#ffff9980 50%,transparent 53%);
  animation:shine .83s calc(.93s + var(--n)*.19s) ease both}
.stack>.code-label {animation:arrive .45s .68s both}
.track:before {transform-origin:left;animation:stretch 1.65s ease-out both}
.track span {animation:arrive .45s ease both}
.track span:nth-child(2) {animation-delay:.45s}
.track span:nth-child(3) {animation-delay:.9s}
.track span:nth-child(4) {animation-delay:1.35s}
.fragment .code-label {color:#e4dd75;font-size:11px;margin-bottom:8px;justify-content:space-between;gap:6px}
.fragment .lucide {width:15px;height:15px}
.fragment.lit,.fragment:hover,.fragment:focus-visible {border-color:var(--accent);background:#292906;box-shadow:inset 0 0 22px #fff30010}
.fragment.lit .code-label {color:var(--accent)}
.loading {background:linear-gradient(90deg,#141414,#292906,#141414);background-size:230% 100%;padding:24px;
  animation:flow 1.3s linear infinite;border-left:2px solid var(--accent)}
.stack p {color:var(--muted)}
.p-foot {width:min(94%,1060px);margin:auto;text-align:center;padding:0 12px 24px}
.subtitle {margin:0 auto 28px;font-size:15px;max-width:820px;min-height:44px;text-wrap:balance}
.track {justify-content:space-between;position:relative;letter-spacing:.04em}
.track:before {content:'';position:absolute;top:0;left:12.5%;right:12.5%;border-top:1px dashed var(--edge)}
.track span {width:25%;display:grid;justify-items:center;gap:10px;position:relative}
.track span:before {content:'';width:9px;height:9px;background:#555;border-radius:50%;margin-top:-4px}
.track .done:before {background:var(--accent);box-shadow:0 0 12px #fff3007a}
.track .done {color:var(--accent)}
.stamp {margin-top:22px;font-size:10px}
@keyframes arrive {from {opacity:0;transform:translateY(14px)}to{opacity:1;transform:translateY(0)}}
@keyframes flow {to {background-position:230% 0}}
@keyframes draw {from {stroke-dashoffset:1}to {stroke-dashoffset:0}}
@keyframes packet {0%{stroke-dashoffset:.08;opacity:0} 8%{opacity:1} 42%,100%{stroke-dashoffset:-1;opacity:0}}
@keyframes lock {0%{transform:scale(.35);opacity:0}48%{transform:scale(1.09);opacity:1}78%{transform:scale(.97)}100%{transform:scale(1)}}
@keyframes grid {from {background-position:0 110px;opacity:0}to{background-position:0 0;opacity:1}}
@keyframes energy {0%{opacity:0;transform:scale(.1)}40%{opacity:1;transform:scale(1.4)}to{opacity:.55}}
@keyframes stretch {from {transform:scaleX(0)}to{transform:scaleX(1)}}
@keyframes dock {
  0% {opacity:0;transform:perspective(800px) translateX(var(--entry)) rotateY(var(--yaw)) scaleY(.035)}
  24% {opacity:.85;transform:perspective(800px) translateX(4%) scaleY(.035);background-color:#fff300}
  68% {opacity:1;transform:perspective(800px) translateX(0) scaleY(1.03)}
  100% {opacity:1;transform:none}
}
@keyframes shine {from {transform:translateX(-110%)}to{transform:translateX(110%)}}
/* Fold panels into the connection lines, then collapse the instrument. */
.retract-leave-active {
  pointer-events:none;
  animation:power-down .78s linear both;
}
.retract-leave-active :is(.p-head,.p-foot,.live,h1,.credit,.listen,.error,.horizon) {
  animation:dim .24s ease-in both;
}
.retract-leave-active .stack {
  transform-origin:center;
  animation:fold .34s cubic-bezier(.58,.04,.76,.35) both;
}
.retract-leave-active .stack.facts {transform-origin:right center;--pull:18%}
.retract-leave-active .stack.press {transform-origin:left center;--pull:-18%}
.retract-leave-active .wire {animation:rewind .32s .16s ease-in forwards}
.retract-leave-active .signal {display:none}
.retract-leave-active .portrait {visibility:hidden}
.retract-leave-active :is(canvas,.reticle,.bracket) {
  animation:collapse .46s .18s cubic-bezier(.62,0,.8,.42) forwards;
}
.retract-leave-active .sphere:after {
  content:'';position:absolute;inset:calc(50% - 1px) -6% auto;height:2px;
  background:linear-gradient(90deg,transparent,#fff300,#fff,#fff300,transparent);
  box-shadow:0 0 15px #fff30095;
  animation:afterglow .36s .39s ease-out both;
}
@keyframes dim {to{opacity:0}}
@keyframes fold {
  55% {transform:translateX(var(--pull)) scale(1,.018);opacity:.85}
  to {transform:translateX(var(--pull)) scale(.02,.01);opacity:0}
}
@keyframes rewind {to{stroke-dashoffset:1;opacity:0}}
@keyframes collapse {
  30% {transform:scale(1.04)}
  80% {transform:scale(.35,.03);opacity:.92}
  to {transform:scale(.02);opacity:0}
}
@keyframes afterglow {
  0% {transform:scaleX(.05);opacity:0}
  40% {transform:scaleX(1);opacity:.95}
  95% {transform:scaleX(.015);opacity:.8}
  100% {transform:scaleX(0);opacity:0}
}
@keyframes power-down {0%,62%{opacity:1}100%{opacity:0}}
@media(prefers-reduced-motion:reduce){
 .fragment:after,.signal,.retract-leave-active .sphere:after {display:none}
 .projection *:before,.projection *:after {animation:none!important}
}
@media(max-width:930px){
 .board {overflow:hidden;flex:none}
 .board {grid-template-columns:1fr 1fr;align-items:start}
 .focus {grid-column:span 2;width:100%}
 .facts,.press {grid-column:auto;grid-row:auto;transform:none}
 .wires {display:none}
 .sphere {max-width:300px}
}
@media(max-width:620px){
 .p-head .code-label {font-size:10px;letter-spacing:0;text-align:center}
 .p-head button {padding:6px}
 .controls {gap:4px}
 .board {display:flex;overflow:hidden;flex:none;flex-direction:column;gap:22px;padding:24px 18px}
 .stack {width:100%}
 .sphere {max-width:260px}
 .track {font-size:9px}
}
.model,.portrait.wide{position:absolute;inset:23% 13%;display:grid;place-items:center}
.portrait.wide img{object-fit:contain}
.reference{display:block;color:inherit;font-size:12px}
</style>
