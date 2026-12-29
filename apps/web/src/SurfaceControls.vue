<script setup lang="ts">
import type {UnwrapNestedRefs} from 'vue'
import {Flame,Layers,TrafficCone,RefreshCw} from '@lucide/vue'
import RoadControls from './RoadControls.vue'
import {surfaceTime,fireView,type useSurface} from './orbitSurface'
import type {Point} from './orbit'
defineProps<{s:UnwrapNestedRefs<ReturnType<typeof useSurface>>,live:boolean}>()
defineEmits<{fly:[point:Point,height:number]}>()
</script>
<template>
  <section class="surface">
    <h3>На поверхности</h3>
    <label><Flame color="#ff7038"/>Пожары <b v-if="s.active">{{s.fires.length.toLocaleString('ru')}}</b>
      <input type="checkbox" v-model="s.points" aria-label="Пожары"/>
    </label>
    <label><Layers color="#ffbc5c"/>Тепловая карта<input type="checkbox" v-model="s.heat" aria-label="Тепловая карта"/></label>
    <label><Flame color="#ff8856"/>Контуры пожаров · США<input type="checkbox" v-model="s.perimeters" aria-label="Контуры пожаров"/></label>
    <div v-if="s.perimeters" class="options">
      <p v-if="!live">Доступно в режиме «Сейчас»</p>
      <template v-else>
        <div class="line"><b>NIFC · WFIGS · {{s.borders.length}}</b><button aria-label="Обновить контуры пожаров" @click="s.loadPerimeters"><RefreshCw/></button></div>
        <p>До 100 обновлённых периметров за 7 суток. Граница может включать уже выгоревшую площадь. Серым отмечены потушенные пожары.</p>
        <p v-if="s.perimeterStatus">{{s.perimeterStatus}}</p>
        <div class="perimeters">
          <button v-for="(f,i) in s.borders" :key="i" class="goto" @click="$emit('fly',...fireView(f))">
            {{f.name}} · {{f.acres==null?'—':(f.acres*.404686).toLocaleString('ru',{maximumFractionDigits:1})+' га'}} ↗
            <small>{{surfaceTime(f.time)}}{{f.out?' · потушен':''}}</small>
          </button>
        </div>
      </template>
    </div>
    <div v-if="s.active" class="options">
      <div class="line"><a href="https://firms.modaps.eosdis.nasa.gov/active_fire/" target="_blank" rel="noopener noreferrer">NASA FIRMS · VIIRS NOAA-20</a>
        <button aria-label="Обновить FIRMS" @click="s.load"><RefreshCw/></button>
      </div>
      <p v-if="s.fireStatus">{{s.fireStatus}}</p>
      <p v-if="s.latest">Последний замер · {{surfaceTime(s.latest)}}</p>
      <label>Подписи термоточек<input type="checkbox" v-model="s.labels"/></label>
      <p>Наведите на точку для сводки. Нажмите, чтобы увидеть замеры в радиусе 5 км.</p>
      <p v-if="!live">Только доступные наблюдения до времени на шкале UTC.</p>
      <div class="windows">
        <button v-for="h in [6,12,24]" :key="h" :aria-pressed="s.hours===h" @click="s.hours=h">{{h}} ч</button>
      </div>
      <div class="line">Мощность FRP <b>от {{s.minimum}} МВт</b></div>
      <input type="range" min="0" max="500" step="1" :value="s.minimum" aria-label="Минимальная мощность" @change="s.minimum=Number(($event.target as HTMLInputElement).value)"/>
      <label>Высокая достоверность<input type="checkbox" v-model="s.reliable"/></label>
      <label v-if="s.heat">Контуры тепловой карты<input type="checkbox" v-model="s.contours"/></label>
      <p v-if="s.heat">Изолинии · 25, 50 и 75 % интенсивности свечения. Зависят от масштаба, мощности и плотности точек.</p>
      <p>Термоточки FIRMS могут иметь другие причины. Площадь пожара по свечению определить нельзя.</p>
      <button class="goto" v-if="s.fires.length" @click="$emit('fly',[s.fires[0][0],s.fires[0][1]],85000)">К максимуму · {{s.fires[0][2]}} МВт ↗</button>
      <p v-else-if="!s.fireStatus">Нет наблюдений в выбранном интервале</p>
    </div>
    <label><TrafficCone color="#84ddc2"/>Светофоры <b v-if="s.area">{{s.signals.length}}{{s.limited?'+':''}}</b>
      <input type="checkbox" v-model="s.lights" aria-label="Светофоры"/>
    </label>
    <p>При включении Overpass получит центр карты.</p>
    <div class="options" v-if="s.lights">
      <p>Радиус 1,5 км · только расположение, без фаз сигнала</p>
      <p v-if="s.signalStatus">{{s.signalStatus}}</p>
      <button class="goto" @click="s.scan">Искать вокруг центра карты</button>
      <button v-if="s.area" class="goto" @click="$emit('fly',s.area,4200)">К району · {{s.area[1]}}° / {{s.area[0]}}° ↗</button>
      <p v-if="s.limited">Показаны первые 500 узлов</p>
      <p v-if="s.area&&!s.signals.length">В этом районе светофоры не отмечены</p>
      <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">© OpenStreetMap contributors</a>
    </div>
    <RoadControls :roads="s.roads" :live="live" @fly="(p,h)=>$emit('fly',p,h)"/>
  </section>
</template>
<style scoped>
.surface{padding:12px var(--gutter);border-bottom:1px solid var(--line);font-size:13px}
h3{font:600 11px var(--mono);letter-spacing:.1em;color:#aaa;text-transform:uppercase;margin:0 0 7px}
label,.line,.windows{display:flex;align-items:center;gap:8px}
label{cursor:pointer;min-height:33px}
input[type=checkbox]{margin-left:auto;accent-color:var(--accent)}
b,[aria-pressed=true],.goto:hover{color:var(--accent)}
.options{background:#161616;padding:10px;font-size:12px;border-radius:4px}
p,a,.line{font:11px/1.5 var(--mono);color:#aaa;margin:5px 0}
.line{justify-content:space-between}
input[type=range]{width:100%;accent-color:white;background:linear-gradient(90deg,#db3930,#ff9d28,#fff7ad);height:5px;appearance:none}
.windows button,.goto{border:1px solid #444;border-radius:3px;padding:6px;flex:1}
.windows{margin:8px 0}
.goto{width:100%;margin-bottom:5px}
.perimeters{max-height:180px;overflow:auto;scrollbar-width:thin}
.perimeters small{display:block;color:#bbb;margin-top:3px}
</style>
