<script setup lang="ts">
import {ref,computed} from 'vue'
import {Radio,Star,SkipBack,SkipForward,Square,Play,X} from '@lucide/vue'
import type {Point} from './orbit'
import {hasCoordinates} from './radioLocation'
import type {RadioPlayer,Station} from './useRadioPlayer'
import OrbitRadioSpectrum from './OrbitRadioSpectrum.vue'
import RadioTranscript from './RadioTranscript.vue'
const props=defineProps<{r:RadioPlayer,center:Point}>()
const emit=defineEmits<{open:[]}>()
const tabs={catalog:'Поиск',favorites:'★',history:'История',sdr:'SDR',weather:'Погода'}
const onlyGeo=ref(false)
const time=ref('07:00'),favoriteId=ref('')
const genres=computed(()=>[...new Set(props.r.favorites.flatMap(f=>f.tags.split(',').map(t=>t.trim()).filter(Boolean)))].slice(0,8))
const local=(s:Station)=>[s.country,s.region].filter(Boolean).join(' · ')
const quality=(s:Station)=>[s.codec,s.bitrate?s.bitrate+' кбит/с':''].filter(Boolean).join(' · ')
const active=computed(()=>props.r.current)
const canStop=computed(()=>props.r.playing&&!props.r.status.includes('▶')||props.r.status==='Подключение…')
const catalogs=[
  ['FM и AM · Radio-Locator','https://radio-locator.com/'],
  ['Международное вещание · расписания','https://www.shortwavedb.org/'],
  ['Спутниковое радио · LyngSat','https://www.lyngsat.com/freeradio/'],
  ['WebSDR · TRXdeck','https://trxdeck.com/websdr'],
  ['KiwiSDR · карта приёмников','https://rx.linkfanel.net/'],
  ['OpenWebRX · Receiverbook','https://www.receiverbook.de/map']
]
</script>
<template>
  <div class="radio">
    <button class="heading" :aria-expanded="r.open" @click="r.open?r.open=false:emit('open')"><Radio/> Радио <small>{{r.weather.active?'Погодное радио':r.playing?active?.name:'ИНТЕРНЕТ · SDR'}}</small><X v-if="r.open"/></button>
    <template v-if="r.open">
      <div v-if="active&&!r.weather.active" class="player">
        <div class="flex">
          <img v-if="r.logo" :src="r.logo" alt=""/><Radio v-else/>
          <div class="identity"><b>{{active.name}}</b><small>{{local(active)}} · {{quality(active)}}</small></div>
          <button v-if="!active.sdr" :aria-pressed="r.favorite(active)" aria-label="В избранное" @click="r.library(r.favorite(active)?'remove':'add',active)"><Star :fill="r.favorite(active)?'currentColor':'none'"/></button>
        </div>
        <small role="status">{{r.status}} · {{active.sdr?'SDR':'интернет-поток'}}</small>
        <small class="radio-location">{{r.finding?'Ищу координаты…':r.location?.label||'Координаты станции не указаны'}}</small>
        <button v-if="r.location" @click="r.fly?.(r.location.point,r.location.height)">Вернуться к {{r.location.overview?'стране':'точке на карте'}}</button>
        <details v-if="!active.sdr&&!hasCoordinates(active)" :key="active.id">
          <summary>Моя точка на карте</summary>
          <small>Наведите центр карты на нужное место. Точка сохранится в этом браузере для выбранной станции.</small>
          <button @click="r.setPoint(center)">Сохранить · {{center[1].toFixed(4)}}° / {{center[0].toFixed(4)}}°</button>
          <button v-if="r.personal.has(active.id)" @click="r.setPoint()">Удалить мою точку</button>
        </details>
        <div v-if="r.track">{{r.track}}</div>
        <OrbitRadioSpectrum v-if="r.playing&&r.analyser" :node="r.analyser"/>
        <div class="flex">
          <button aria-label="Предыдущая станция" @click="r.step(-1)"><SkipBack/></button>
          <button class="primary" :aria-label="canStop?'Остановить радио':'Включить радио'" @click="canStop?r.stop():r.play(active)"><Square v-if="canStop"/><Play v-else/></button>
          <button aria-label="Следующая станция" @click="r.step(1)"><SkipForward/></button>
          <input type="range" min="0" max="1" step=".01" v-model.number="r.volume" aria-label="Громкость радио"/>
          <small>{{Math.round(r.volume*100)}}%</small>
        </div>
        <details><summary>Эфир и таймер {{r.stopAt}}</summary>
          <small>{{active.language}} · {{active.tags}}</small>
          <small v-if="active.checked">Проверка Radio Browser · {{new Date(active.checked).toLocaleString('ru')}}</small>
          <div class="flex"><button v-for="m in [15,30,60]" :key="m" @click="r.sleep(m)">{{m}} мин</button><button v-if="r.stopAt" @click="r.sleep(0)">Сброс</button></div>
        </details>
        <RadioTranscript v-if="r.playing&&r.analyser" :key="active.id" :node="r.analyser"/>
      </div>
      <div class="flex"><label><input type="checkbox" v-model="r.labels"/>Подписи на карте</label><label><input type="checkbox" v-model="r.noise"/>Радиопомехи</label></div>
      <div class="flex tabs"><button v-for="(label,id) in tabs" :key="id" :aria-pressed="r.tab===id" @click="r.show(id)">{{label}}</button></div>
      <template v-if="r.tab==='weather'">
        <b>ETHERION Weather Radio</b>
        <small>Виртуальная станция · прогноз модели, не официальный эфир экстренных служб.</small>
        <form @submit.prevent="r.weather.find(r.weather.city)">
          <input v-model="r.weather.city" maxlength="90" placeholder="Город или регион" aria-label="Город погодного радио"/>
          <button type="submit" class="primary" :disabled="r.weather.resolving">Найти город и включить</button>
        </form>
        <button v-for="place in r.weather.choices" :key="place.id" @click="r.weather.start(place)">{{place.name}}</button>
        <small role="status">{{r.weather.status}}</small>
        <div v-if="r.weather.active" class="player">
          <b>{{r.weather.location?.name}}</b>
          <div class="flex">
            <button type="button" @click="r.weather.repeat()">▶ Повторить</button>
            <button type="button" @click="r.stop()">■ Остановить</button>
            <input type="range" min="0" max="1" step=".01" v-model.number="r.volume" aria-label="Громкость погодного радио"/>
          </div>
          <small v-if="r.weather.bulletin">{{r.weather.bulletin.text}}</small>
          <small>Сводка повторяется через минуту после окончания и обновляется каждые 15 минут.</small>
          <div class="flex"><button v-for="m in [15,30,60]" :key="m" @click="r.sleep(m)">{{m}} мин</button><button v-if="r.stopAt" @click="r.sleep(0)">Сброс {{r.stopAt}}</button></div>
        </div>
        <a href="https://open-meteo.com/en/docs" target="_blank" rel="noopener noreferrer">Источник: Open-Meteo ↗</a>
        <a href="https://meteoinfo.ru/hazardsbull/" target="_blank" rel="noopener noreferrer">Официальные предупреждения России: Гидрометцентр ↗</a>
      </template>
      <template v-else-if="r.tab==='sdr'">
        <div class="sdr-title"><b>KiwiSDR · AM</b><small>На карте · {{r.pins.length}}</small></div>
        <small>Точки показывают места приёма. Выберите частоту и нажмите на приёмник. Оператор увидит ваш IP. Некоторые соединения без шифрования.</small>
        <form class="dial" @submit.prevent="active?.sdr&&r.play(active)">
          <label>AM<input type="number" min="150" max="30000" step="1" required v-model.number="r.khz" aria-label="Частота SDR в кГц"/>кГц</label>
          <button type="submit" class="primary" :disabled="!active?.sdr">Настроить</button>
        </form>
        <div class="flex bands"><button v-for="f in [999,5000,10000,15000]" :key="f" :aria-pressed="r.khz===f" @click="r.khz=f">{{f}}</button></div>
        <input type="search" v-model="r.sdrQuery" placeholder="Название или место приёма" aria-label="Найти приёмник SDR"/>
        <small v-if="r.sdrStatus" role="status">{{r.sdrStatus}}</small>
        <div class="results">
          <button v-for="s in r.list" :key="s.id" :aria-pressed="active?.id===s.id" @click="r.play(s)">
            ◉ {{s.name}}<small>{{s.country}} · {{s.sdr?.low}}–{{s.sdr?.high}} кГц</small>
            <small>Занято по каталогу · {{s.sdr?.users}} / {{s.sdr?.capacity}}</small>
          </button>
        </div>
        <small>Доступность меняется. На свободной частоте может быть слышен только шум.</small>
        <a href="https://github.com/aethersdr/AetherSDR/blob/main/docs/kiwisdr-public-directory.md" target="_blank" rel="noopener noreferrer">Каталог KiwiSDR · AetherSDR ↗</a>
        <details><summary>Другие карты и справочники</summary>
          <a v-for="[label,url] in catalogs" :key="url" :href="url" target="_blank" rel="noopener noreferrer">{{label}} ↗</a>
        </details>
      </template>
      <template v-else>
        <form v-if="r.tab==='catalog'" @submit.prevent="r.search({...r.filters,geo:onlyGeo?'1':''})">
          <input v-model="r.filters.name" placeholder="Название станции" maxlength="90" aria-label="Название станции"/>
          <div class="flex">
            <input v-model="r.filters.city" placeholder="Город" aria-label="Город радио" maxlength="70"/>
            <input :value="r.filters.country" @input="r.filters.country=($event.target as HTMLInputElement).value.toUpperCase()" placeholder="RU, UA, JP" aria-label="Код страны" maxlength="2" pattern="[A-Za-z]{2}"/>
            <input v-model="r.filters.genre" placeholder="Жанр" aria-label="Жанр" maxlength="60"/>
          </div>
          <label><input type="checkbox" v-model="onlyGeo"/> Только с координатами</label>
          <div class="flex"><button type="submit" class="primary">Найти</button><button type="button" @click="r.search({geo:'1'})">На глобусе</button></div>
          <div v-if="genres.length"><small>По жанрам избранного</small><button v-for="g in genres" :key="g" type="button" @click="r.search({genre:g})">{{g}}</button></div>
        </form>
        <template v-if="r.tab==='favorites'&&r.favorites.length">
          <small>Будильник · один раз, пока вкладка открыта и компьютер не спит</small>
          <select v-model="favoriteId" aria-label="Станция будильника"><option value="">Выберите станцию</option><option v-for="f in r.favorites" :key="f.id" :value="f.id">{{f.name}}</option></select>
          <div class="flex"><input type="time" v-model="time"/><button :disabled="!time||!favoriteId" @click="r.alarm(time,r.favorites.find(s=>s.id===favoriteId))">Завести</button></div>
        </template>
        <button v-if="r.alarmAt" @click="r.alarm('')">{{r.alarmAt}} · {{r.alarmStation}} ×</button>
        <small v-if="r.loading">Запрос Radio Browser…</small>
        <small v-else>{{r.notice||('В списке '+r.list.length+' · на карте '+r.pins.length)}}</small>
        <button v-if="r.tab==='history'&&r.list.length" @click="r.library('clear')">Очистить историю</button>
        <div class="results">
          <button v-for="s in r.list" :key="s.id" :aria-pressed="active?.id===s.id" @click="r.play(s)">
            {{r.pinFor(s)?.approximate?'≈ ':r.pinFor(s)?'◉ ':''}}{{s.name}}<small>{{local(s)}} · {{quality(s)}}</small>
            <small v-if="r.tab==='history'&&s.played">{{new Date(s.played).toLocaleString('ru')}}</small>
          </button>
        </div>
        <a href="https://www.radio-browser.info/" target="_blank" rel="noopener noreferrer">Radio Browser ↗ · до 350 станций за запрос</a>
      </template>
    </template>
  </div>
</template>
<style scoped>
.radio,.player,form,details[open]{display:grid;gap:8px;min-width:0;grid-template-columns:minmax(0,1fr)}
.radio{padding:10px var(--gutter);border-block:1px solid var(--line);font-size:12px;overflow-wrap:anywhere}
.heading,.flex,label{display:flex;align-items:center;gap:6px;min-width:0}
.radio .heading{padding:4px 0;font:700 13px var(--mono);letter-spacing:.08em;background:none;text-transform:uppercase;color:var(--accent);justify-content:flex-start}
.heading small{margin-left:auto;max-width:60%;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.player{background:#1b1d1e;padding:10px;border-radius:8px;border:1px solid #343737}
.identity{flex:1;min-width:0}
.radio form{padding:0}
img{width:37px;height:37px;object-fit:contain}
button,input,select{border-radius:5px;border:0;background:#262829;color:#eee;font:inherit;min-width:0;padding:8px}
button{display:inline-flex;justify-content:center;cursor:pointer}
input:not([type=checkbox]),.tabs button{flex:1;width:100%}
input[type=range]{padding:0}
button:hover,a:hover,button[aria-pressed=true],summary{color:var(--accent)}
.radio button.primary,.tabs button[aria-pressed=true]{background:var(--accent);color:black;font-weight:700}
small,a{display:block;color:#aab1b5;font-size:11px;line-height:1.55}
summary{cursor:pointer}
.results{max-height:300px;overflow:auto;scrollbar-width:thin}
.results button{display:block;width:100%;text-align:left;background:none;border-bottom:1px solid #2a2a2a}
.sdr-title{display:flex;justify-content:space-between;color:var(--accent);font:600 12px var(--mono);margin-top:5px}
.radio .dial{grid-template-columns:minmax(0,1fr) auto;align-items:center}
.dial label{font:11px var(--mono)}
.dial input{font:600 15px var(--mono);color:var(--accent)}
.bands button{flex:1;font:11px var(--mono)}
.radio button:disabled{opacity:.45;cursor:default}
</style>
