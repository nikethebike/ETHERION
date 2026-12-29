<script setup lang="ts">
import {computed} from 'vue'
import {Gift,Snowflake,Play,Pause,LocateFixed,Radio,X} from '@lucide/vue'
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
      <div class="status">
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
        <button @click="j.replay"><Play :size="13"/> Демо</button>
        <button :aria-pressed="!j.demo" @click="j.live">Сейчас</button>
        <button @click="emit('fly',j.frame.point)"><LocateFixed :size="13"/> К саням</button>
        <button :aria-pressed="j.tv" @click="j.tv=!j.tv"><Radio :size="13"/> TV</button>
      </div>
      <template v-if="j.demo">
        <input type="range" aria-label="Шкала праздничного путешествия" :min="j.route.start" :max="j.route.end" step="60000" :value="j.epoch" @input="j.seek(Number(($event.target as HTMLInputElement).value))"/>
        <div class="actions speeds">
          <button :aria-pressed="!j.speed" @click="j.play(0)" aria-label="Пауза путешествия"><Pause :size="13"/></button>
          <button v-for="r in [60,300,600,1800]" :key="r" :aria-pressed="j.speed===r" @click="j.play(r)">{{r}}×</button>
        </div>
      </template>
      <button class="read" @click="emit('read',j.say())">🎙 Сводка Марка</button>
      <FrostRadioPanel :comms="comms"/>
      <details>
        <summary>Маршрут · {{count}} городов</summary>
        <button v-for="(stop,i) in j.route.stops" :key="i" class="stop" :class="{visited:i<=j.frame.index&&j.frame.phase!=='waiting'}" @click="j.seek(stop.time);emit('fly',stop.point)">
          <span>{{stop.name}}</span><small>{{frostLocal(stop)}} местн.</small>
        </button>
      </details>
      <small class="notice">Сказочный маршрут и игровой счётчик. Не реальное движение транспорта или данные о людях. Временная шкала независима от остальных слоёв.</small>
    </template>
  </section>
</template>
<style scoped>
.frost-panel{margin:8px 12px 12px;padding:10px;border:1px solid #5a7d90;border-radius:8px;background:linear-gradient(145deg,#102b3c,#111a26 65%,#241814);display:grid;gap:8px;color:#e0f6ff}
.heading,.opening,.stats,.actions,.stop{display:flex;align-items:center;gap:8px}
.opening{width:100%;text-align:left;color:#c6efff}.opening span,.heading div{flex:1;min-width:0}
.heading b,.opening b{font:700 12px var(--mono);letter-spacing:.06em}.heading small,.opening small{display:block;color:#9ebdcf;font:10px var(--mono)}
.heading>svg,.opening>svg{color:#c6efff}.heading button{color:#bccfda}
.status{display:grid;gap:4px;padding:9px;border-radius:5px;background:#081822a8}.status span{color:#ffd594;font:10px var(--mono)}
.status b{font-size:13px}.status small,.notice{font:11px/1.5 var(--body);color:#abbbca}
.stats>div{flex:1;min-width:0;display:grid;gap:3px;padding:9px;border:1px solid #3b5064;background:#0c1d28;border-radius:6px}
.stats svg{color:#f6cb84}.stats b{font:700 20px var(--mono);color:#ffe0a2}.stats small,.stop small{font:10px var(--body);color:#a4bfce}
progress,input[type=range]{width:100%;accent-color:#ffd389}
.actions{flex-wrap:wrap;gap:4px}.actions button,.read{display:flex;align-items:center;justify-content:center;gap:4px;padding:7px;border:1px solid #506071;border-radius:4px;background:#182b36;color:#dcebf0;font:11px var(--body);flex:1}
.actions button[aria-pressed=true]{color:#10202a;background:#ffe0a2;border-color:#ffe0a2}.read{width:100%;color:#ffe0a2}
details{border-top:1px solid #405462;padding-top:6px}summary{cursor:pointer;font-size:12px}
.stop{width:100%;justify-content:space-between;padding:6px 1px;border-bottom:1px solid #394955;text-align:left;font-size:11px;color:#abbfca}
.stop.visited{color:#eacb87}.notice{display:block}
</style>
