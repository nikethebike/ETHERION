<script setup lang="ts">
import {computed,type UnwrapNestedRefs} from 'vue'
import {CarFront,MapPinned,RefreshCw} from '@lucide/vue'
import {country,laneText,roadTime,trafficLevels,trafficColors,type useRoads} from './orbitRoads'
import type {Point} from './orbit'
const props=defineProps<{roads:UnwrapNestedRefs<ReturnType<typeof useRoads>>,live:boolean}>()
defineEmits<{fly:[point:Point,height:number]}>()
const counts=computed(()=>trafficLevels.map((_,level)=>props.roads.traffic.rows.filter(t=>t.level===level).length))
const mapped=computed(()=>props.roads.ports.filter(p=>p.point))
</script>
<template>
  <div class="roads">
    <label><CarFront color="#ff9f45"/>Пробки <small>Мадрид</small><input type="checkbox" v-model="roads.traffic.enabled" aria-label="Пробки"/></label>
    <div v-if="roads.traffic.enabled&&live" class="box">
      <div class="line"><a href="https://informo.madrid.es/" target="_blank" rel="noopener noreferrer">Ayuntamiento de Madrid</a>
        <button aria-label="Обновить пробки" @click="roads.traffic.load"><RefreshCw/></button>
      </div>
      <p v-if="roads.traffic.status">{{roads.traffic.status}}</p>
      <template v-if="roads.traffic.time">
        <p>Замеры · {{roadTime(roads.traffic.time)}} · {{roads.traffic.rows.length}} датчиков</p>
        <div class="levels">
          <span v-for="(level,i) in trafficLevels" :key="level" :style="{color:trafficColors[i]}">{{level}} · {{counts[i]}}</span>
        </div>
        <select v-model.number="roads.threshold" aria-label="Загруженность дорог">
          <option :value="0">Все замеры</option><option :value="1">От замедления</option>
          <option :value="2">Заторы и пробки</option><option :value="3">Только пробки</option>
        </select>
        <button class="goto" @click="$emit('fly',[-3.7038,40.417],25000)">Показать Мадрид ↗</button>
        <p v-if="!roads.sensors.length">Нет замеров выбранного уровня</p>
      </template>
    </div>
    <label><MapPinned color="#90d5ff"/>КПП <small>Въезд в США</small><input type="checkbox" v-model="roads.borders.enabled" aria-label="КПП"/></label>
    <div v-if="roads.borders.enabled&&live" class="box">
      <div class="line"><a href="https://bwt.cbp.gov/" target="_blank" rel="noopener noreferrer">CBP · Border Wait Times</a>
        <button aria-label="Обновить КПП" @click="roads.borders.load"><RefreshCw/></button>
      </div>
      <p v-if="roads.borders.status">{{roads.borders.status}}</p>
      <template v-if="roads.borders.time">
        <p>Получено · {{roadTime(roads.borders.time)}}. Статус пункта и ожидание на обычных полосах обновляются отдельно.</p>
        <input type="search" aria-label="Поиск КПП" v-model="roads.portSearch" placeholder="КПП, страна или код"/>
        <select v-model="roads.state" aria-label="Статус КПП">
          <option value="all">Все статусы</option><option value="open">Открытые</option><option value="closed">Закрытые</option>
        </select>
        <p>В списке · {{roads.ports.length}}　На карте · {{mapped.length}}</p>
        <button v-if="mapped.length" class="goto" @click="$emit('fly',mapped[0].point!,mapped.length===1?8500:1800000)">К пунктам на карте ↗</button>
        <div class="list">
          <details v-for="port in roads.ports" :key="port.id">
            <summary><b :class="{closed:!port.open}">{{port.open?'Открыт':'Закрыт'}}</b> · {{port.name}}</summary>
            <p>{{country(port)}} → США · {{port.id}}</p>
            <p>Сводка · {{port.report}} местн.</p>
            <p v-if="port.hours">Режим · {{port.hours}}</p>
            <p v-if="port.cars">Легковые · {{laneText(port.cars)}}</p>
            <p v-if="port.trucks">Грузовые · {{laneText(port.trucks)}}</p>
            <button v-if="port.point" class="goto" @click="$emit('fly',port.point,7500)">Приблизить КПП ↗</button>
            <p v-else>Без координат</p>
          </details>
        </div>
      </template>
    </div>
    <p v-if="!live&&(roads.traffic.enabled||roads.borders.enabled)">Для пробок и КПП выберите «Сейчас». Архива нет.</p>
  </div>
</template>
<style scoped>
label,.line{display:flex;align-items:center;gap:8px}
label{cursor:pointer;min-height:33px}
input[type=checkbox]{margin-left:auto;accent-color:var(--accent)}
.box{background:#161616;padding:10px;font-size:12px;border-radius:4px}
p,a,small,.line{font:11px/1.5 var(--mono);color:#aaa;margin:5px 0}
.line{justify-content:space-between}
input[type=search],select,.goto{width:100%;margin:4px 0;color:#eee;background:#111;border:1px solid #444;border-radius:3px;padding:7px}
.goto:hover,summary:hover{color:var(--accent)}
.list{max-height:250px;overflow:auto;scrollbar-width:thin}
details{border-bottom:1px solid #333}
summary{cursor:pointer;padding:7px 0}
b{color:#71dfad}
.closed{color:#ff6771}
.levels{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin:9px 0;font:10px var(--mono)}
</style>
