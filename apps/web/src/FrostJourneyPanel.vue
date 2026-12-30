<script setup lang="ts">
import {computed} from 'vue'
import {Gift,Mic,Snowflake,Play,Pause,LocateFixed,Radio,X} from '@lucide/vue'
import {frostTime,frostLocal,type FrostPoint} from './frostJourney'
import type {UnwrapNestedRefs} from 'vue'
import type {useFrostJourney} from './useFrostJourney'
import type {useFrostRadio} from './useFrostRadio'
import FrostRadioPanel from './FrostRadioPanel.vue'
const props=defineProps<{journey:UnwrapNestedRefs<ReturnType<typeof useFrostJourney>>,comms:UnwrapNestedRefs<ReturnType<typeof useFrostRadio>>}>()
const emit=defineEmits<{fly:[point:FrostPoint],read:[text:string],open:[],close:[]}>()
const j=props.journey
const count=computed(()=>j.route.stops.length-2)
const countdown=computed(()=>{
  const seconds=Math.max(0,Math.floor((j.route.start-j.real)/1000))
  return Math.floor(seconds/3600)+' ч '+Math.floor(seconds%3600/60)+' мин'
})
const title=computed(()=>j.frame.phase==='waiting'?'Готовится в Великом Устюге':j.frame.phase==='home'?'Вернулся в Великий Устюг':'Следующая остановка · '+j.frame.next?.name)
</script>
<template>
  <section class="frost-panel" aria-label="Путешествие Деда Мороза">
    <button v-if="!j.enabled" class="opening" @click="emit('open')"><Snowflake/><span><b>ДЕД МОРОЗ</b><small>Праздничное путешествие</small></span><Play :size="16"/></button>
    <template v-else>
      <div class="heading"><Snowflake/><div><b>ПУТЕШЕСТВИЕ ДЕДА МОРОЗА</b><small>НОВЫЙ ГОД {{j.route.year+1}} · СИМУЛЯЦИЯ</small></div><button aria-label="Закрыть путешествие Деда Мороза" @click="emit('close')"><X/></button></div>
      <div class="journey-state">
        <span>{{j.demo?'ДЕМО · ВИРТУАЛЬНОЕ ВРЕМЯ':'СЦЕНАРИЙ · ТЕКУЩЕЕ ВРЕМЯ'}}</span>
        <b>{{title}}</b>
        <small>{{frostTime(j.epoch)}}</small>
        <small v-if="j.frame.phase==='waiting'&&!j.demo">До старта: {{countdown}}</small>
      </div>
      <div class="stats">
        <div><Gift/><b data-testid="frost-gifts">{{j.frame.gifts.toLocaleString('ru-RU')}}</b><small>условных подарков</small></div>
        <div><LocateFixed/><b>{{j.frame.visited}} / {{count}}</b><small>остановок</small></div>
      </div>
      <progress :value="j.frame.progress" max="1" aria-label="Прогресс путешествия"/>
      <div class="actions">
        <button :aria-pressed="j.demo" @click="j.replay"><Play :size="13"/> Демо</button>
        <button :aria-pressed="!j.demo" @click="j.live">Сейчас</button>
        <button @click="emit('fly',j.frame.point)"><LocateFixed :size="13"/> К саням</button>
        <button :aria-pressed="j.tv" @click="j.television(!j.tv)"><Radio :size="13"/> TV</button>
      </div>
      <small v-if="j.tv">TV · автоматическая камера · {{j.demo?'демонстрация':'сезонный маршрут'}}</small>
      <template v-if="j.demo">
        <input type="range" aria-label="Шкала праздничного путешествия" :min="j.route.start" :max="j.route.end" step="60000" :value="j.epoch" @input="j.seek(Number(($event.target as HTMLInputElement).value))"/>
        <div class="actions speeds">
          <button :aria-pressed="!j.speed" @click="j.play(0)" aria-label="Пауза путешествия"><Pause :size="13"/></button>
          <button v-for="r in [60,300,600,1800]" :key="r" :aria-pressed="j.speed===r" @click="j.play(r)">{{r}}×</button>
        </div>
      </template>
      <button class="read" @click="emit('read',j.say())"><Mic/> Сводка Марка</button>
      <FrostRadioPanel :comms="comms"/>
      <details>
        <summary>Маршрут · {{count}} городов</summary>
        <button v-for="(stop,i) in j.route.stops" :key="i" class="stop" :class="{visited:i<=j.frame.index&&j.frame.phase!=='waiting'}" @click="j.seek(stop.time);emit('fly',stop.point)">
          <span>{{stop.name}}</span><small>{{frostLocal(stop)}} местн.</small>
        </button>
      </details>
      <small class="journey-note">Сказочный маршрут и условные подарки. Часы путешествия работают независимо от карты.</small>
    </template>
  </section>
</template>
<style scoped>
.frost-panel{display:grid;grid-template-columns:minmax(0,1fr);gap:10px;padding:14px var(--gutter);border-bottom:1px solid var(--line);font:600 12px/1.45 var(--body)}
.heading,.opening,.stats,.stop,.actions button,.read{display:flex;align-items:center;gap:7px}
.heading,.opening{color:var(--accent);text-align:left}
.opening span,.heading div{flex:1;min-width:0}
.heading b,.opening b{font:700 12px/1.4 var(--mono);letter-spacing:.04em}
.heading small,.opening small,.journey-state small,.journey-state span,.stop small{display:block;color:var(--muted);font:10px/1.6 var(--mono)}
.heading button{padding:5px;color:var(--muted)}
.frost-panel svg{width:16px;height:16px;flex-shrink:0}
.journey-state{display:grid;gap:3px;padding:10px 12px;border-left:2px solid var(--accent);background:var(--panel)}
.journey-state span{color:var(--accent);letter-spacing:.04em}
.journey-state b{font:750 15px/1.4 var(--body);text-wrap:balance}
.stats{gap:0}
.stats>div{flex:1;min-width:0;display:grid;grid-template-columns:16px 1fr;align-items:center;gap:1px 8px}
.stats>div+div{padding-left:12px;border-left:1px solid var(--line)}
.stats svg,.stop.visited,.read{color:var(--accent)}
.stats b{font:600 18px var(--mono)}
.stats small{grid-column:2;font:11px var(--body);color:var(--muted)}
progress,input[type=range]{width:100%;margin:0;accent-color:var(--accent)}
progress{appearance:none;display:block;height:3px;border:0;background:var(--line)}
progress::-webkit-progress-bar{background:var(--line)}
progress::-webkit-progress-value{background:var(--accent)}
.actions{display:grid;grid-template-columns:1fr 1fr 1.15fr .8fr;gap:4px}
.speeds{grid-template-columns:repeat(5,1fr)}
.actions button,.read{justify-content:center;gap:4px;min-height:32px;border:1px solid #333;border-radius:3px;background:#191919;font:700 11px var(--body);white-space:nowrap}
.actions svg{width:13px;height:13px}
button:hover,summary:hover{color:var(--accent);border-color:var(--accent)}
.actions button[aria-pressed=true]{color:#090909;background:var(--accent);border-color:var(--accent)}
details{border-top:1px solid var(--line);padding-top:10px}
summary{cursor:pointer}
.stop{width:100%;justify-content:space-between;padding:7px 0;border-bottom:1px solid var(--line);text-align:left}
.journey-note{font:11px/1.5 var(--body);color:var(--muted)}
</style>
