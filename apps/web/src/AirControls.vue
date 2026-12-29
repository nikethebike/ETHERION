<script setup lang="ts">
import {Wind,RefreshCw} from '@lucide/vue'
import {badge,legend,airTime,type AirQuality} from './orbitAir'
import type {Point} from './orbit'
defineProps<{air:AirQuality,live:boolean}>()
defineEmits<{fly:[p:Point,h:number]}>()
</script>
<template>
  <section class="air">
    <label><Wind color="#80e4bb"/>Качество воздуха · AQI<input type="checkbox" v-model="air.enabled"/></label>
    <template v-if="air.enabled">
      <small v-if="!live">Доступно в режиме «Сейчас».</small>
      <template v-else>
        <div class="row">
          <button :aria-pressed="!air.area" @click="air.focus(false)">Города мира</button>
          <button :aria-pressed="!!air.area" @click="air.focus(true)">Центр карты</button>
          <button :disabled="air.busy" aria-label="Обновить качество воздуха" @click="air.load(true)"><RefreshCw/></button>
        </div>
        <small>«Центр карты» передаёт координаты Open-Meteo и при наличии ключа OpenAQ. После перемещения нажмите ещё раз.</small>
        <small v-if="air.area">{{air.area[1].toFixed(4)}}° / {{air.area[0].toFixed(4)}}° · станции до 25 км</small>
        <div class="row">
          <button :aria-pressed="air.scale==='us'" @click="air.scale='us'">US AQI</button>
          <button :aria-pressed="air.scale==='european'" @click="air.scale='european'">EU AQI</button>
          <label><input type="checkbox" v-model="air.labels"/>Подписи</label>
        </div>
        <div class="legend"><span v-for="l in legend(air.scale)" :key="l.color" :style="{background:l.color}" :title="l.name">{{l.range}}</span></div>
        <small v-if="air.busy">Получаю данные…</small>
        <small v-if="air.error" role="alert">{{air.error}}</small>
        <small>{{air.status}}</small>
        <details v-if="air.rows.length">
          <summary>Точки · {{air.rows.length}} / {{airTime(air.rows[0].time)}}</summary>
          <div class="points"><button v-for="s in air.rows" :key="s.id" @click="air.selected=s.id;$emit('fly',s.point,air.area?65000:370000)">
            {{s.name}} <b :style="{color:badge(s,air.scale).color}">{{badge(s,air.scale).text}}</b>
          </button></div>
        </details>
        <small><a target="_blank" rel="noopener noreferrer" href="https://open-meteo.com/en/docs/air-quality-api">Модель · CAMS / Open-Meteo</a> ·
          <a target="_blank" rel="noopener noreferrer" href="https://explore.openaq.org/">Замеры · OpenAQ</a></small>
      </template>
    </template>
  </section>
</template>
<style scoped>
.air{padding:10px var(--gutter);border-block:1px solid var(--line);display:grid;gap:8px;grid-template-columns:minmax(0,1fr)}
label,.row,.legend,.points button{display:flex;align-items:center;gap:7px}
label{cursor:pointer;font-weight:700}
.air>label input{margin-left:auto}
small,summary,.row{font-size:11px;line-height:1.55;color:#bdc6c9}
a{color:inherit}
button{background:#242629;padding:7px 5px;border-radius:4px;flex:auto;cursor:pointer}
button[aria-pressed=true]{color:#111;background:var(--accent)}
.legend{gap:2px}
.legend span{font:600 9px var(--mono);color:#101010;text-align:center;padding:4px 0;flex:1}
.points{max-height:210px;overflow:auto}
summary{cursor:pointer;color:var(--accent)}
.points button{width:100%;justify-content:space-between;font-size:12px;margin-top:3px;text-align:left}
</style>
