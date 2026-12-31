<script setup lang="ts">
import {visualKeys,visualPresets,type VisualPreset} from './orbitVisual'
import {languages,modes,type Mode,type Language} from './orbitMaps'
import {SlidersHorizontal,RotateCcw} from '@lucide/vue'
defineProps<{online:boolean,fallback:boolean,cloudDisabled:boolean,ionImage:number}>()
const preset=defineModel<VisualPreset>('preset',{required:true})
const mapMode=defineModel<Mode>('mapMode',{required:true})
const language=defineModel<Language>('language',{required:true})
const clouds=defineModel<boolean>('clouds',{required:true})
const lights=defineModel<boolean>('lights',{required:true})
const scope=defineModel<boolean>('scope',{required:true})
const contrast=defineModel<number>('contrast',{required:true})
function reset(){
  preset.value='normal'
  scope.value=false
  contrast.value=100
}
</script>

<template>
  <section class="visual-panel" aria-label="Визуальные режимы">
    <div class="visual-heading"><SlidersHorizontal/><div><b>VISUAL ENGINE</b><small>Отображение Орбиты</small></div></div>
    <h3>Визуальный стиль</h3>
    <div class="presets">
      <button v-for="(key,index) in visualKeys" :key="key" class="preset" :aria-pressed="preset===key" :aria-label="visualPresets[key].name" @click="preset=key">
        <span class="sample" :class="key" aria-hidden="true"><i/></span>
        <span class="preset-name">{{visualPresets[key].name}} <kbd>{{index+1}}</kbd></span>
        <small>{{visualPresets[key].label}}</small>
      </button>
    </div>
    <small class="note">Художественные цветовые фильтры, не данные приборов. Не меняют источники и координаты.</small>
    <h3>Эффекты</h3>
    <label class="row"><span>Виньетка</span><input type="checkbox" v-model="scope"/></label>
    <label class="slider"><span>Контраст <output>{{contrast}}%</output></span><input type="range" min="75" max="150" step="5" v-model.number="contrast"/></label>
    <button class="reset" @click="reset"><RotateCcw :size="14"/> Сбросить визуальные эффекты</button>
    <template v-if="!fallback">
      <h3>Карта и небо</h3>
      <slot/>
      <template v-if="online">
        <div class="segments" aria-label="Вид карты в Visual">
          <button v-for="(title,key) in modes" :key="key" :aria-pressed="!ionImage&&mapMode===key" @click="$emit('update:mapMode',key)">{{title}}</button>
        </div>
        <div v-if="mapMode!=='satellite'" class="segments" aria-label="Язык подписей в Visual">
          <button v-for="(title,key) in languages" :key="key" :aria-pressed="language===key" @click="language=key">{{title}}</button>
        </div>
      </template>
      <small v-else class="note">Для сетевых карт включите интернет.</small>
      <label class="row"><span>Статичные облака</span><input type="checkbox" :checked="clouds&&!cloudDisabled" :disabled="cloudDisabled" @change="clouds=!clouds"/></label>
      <small v-if="cloudDisabled" class="note">Статичный фон скрыт погодным слоем.</small>
      <label class="row"><span>Огни городов</span><input type="checkbox" v-model="lights"/></label>
    </template>
  </section>
</template>

<style scoped>
.visual-panel{padding:10px var(--gutter) 18px;display:grid;gap:8px;align-content:start}
.visual-heading{display:flex;gap:10px;align-items:center;padding:5px 0 8px;color:var(--accent)}
.visual-heading b{font:700 13px var(--mono);letter-spacing:.13em}
.visual-heading small{display:block;color:var(--muted);font:11px var(--body)}
h3{margin:8px 0 2px;color:var(--muted);font:500 11px var(--mono);text-transform:uppercase;letter-spacing:.12em;border-top:1px solid var(--line);padding-top:12px}
.presets{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:7px}
.preset{display:grid;gap:4px;padding:7px;text-align:left;background:#151515;border:1px solid #303030;min-width:0}
.preset[aria-pressed=true]{border-color:var(--accent);color:var(--accent);background:#22220e}
.sample{height:30px;overflow:hidden;background:radial-gradient(circle at 54% 36%,#183a50 0 24%,#0a1a2e 25% 51%,#06090c 53%);border-radius:3px;position:relative}
.sample i{position:absolute;inset:0;background:radial-gradient(ellipse at 42% 52%,#82ab89 0 8%,transparent 10%),radial-gradient(ellipse at 58% 30%,#92b98b 0 12%,transparent 14%)}
.sample.thermal{background:radial-gradient(circle at 60% 40%,#fff5ba,#fca843 18%,#872c9b 40%,#19082c 68%)}
.sample.thermal i{opacity:.15}.sample.nvg{filter:grayscale(1) sepia(1) hue-rotate(70deg) saturate(3) brightness(1.5)}
.sample.crt{filter:grayscale(1) sepia(1) hue-rotate(105deg) saturate(2)}
.sample.crt:after{content:'';position:absolute;inset:0;background:repeating-linear-gradient(transparent 0 2px,#0009 2px 3px)}
.sample.noir{filter:grayscale(1) contrast(1.5)}.sample.anime{filter:saturate(2) brightness(1.3)}
.preset-name{display:flex;justify-content:space-between;align-items:center;font:700 12px var(--mono)}
kbd{font:10px var(--mono);color:#aaa}.preset small,.note{color:var(--muted);font:11px/1.45 var(--body)}
.row,.slider span{display:flex;align-items:center;justify-content:space-between;gap:8px;font-size:12px}
.row input,.slider input{accent-color:var(--accent)}
.slider input{width:100%}.slider output{color:var(--accent);font:11px var(--mono)}
.reset,.segments button{border:1px solid #383838;background:#171717;padding:8px;font-size:12px}
.reset{display:flex;gap:7px;align-items:center;justify-content:center}
.segments{display:flex;gap:3px}.segments button{flex:1;padding:6px 2px}.segments button[aria-pressed=true]{background:var(--accent);color:#121212;font-weight:800}
</style>
