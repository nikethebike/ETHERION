<script setup lang="ts">
import {imageryAssets,models,type IonSettings} from './ionLayers'
defineProps<{status:string}>()
const settings=defineModel<IonSettings>({required:true})
function select(key:'image'|'model',event:Event){
  const next={...settings.value,[key]:Number((event.target as HTMLSelectElement).value)}
  if(next.model===2275207&&next.image>0&&next.image<=4){
    if(key==='model')next.image=0
    else next.model=0
  }
  settings.value=next
}
</script>
<template>
  <div class="ion-controls">
    <strong>CESIUM ION</strong>
    <label>Подложка
      <select :value="settings.image" aria-label="Подложка Cesium ion" @change="select('image',$event)">
        <option v-for="[id,title] in imageryAssets" :key="id" :value="id">{{title}}</option>
      </select>
    </label>
    <label>Здания и города
      <select :value="settings.model" aria-label="Здания Cesium ion" @change="select('model',$event)">
        <option v-for="[id,title] in models" :key="id" :value="id">{{title}}</option>
      </select>
    </label>
    <label class="terrain"><input type="checkbox" :checked="settings.terrain" @change="settings={...settings,terrain:!settings.terrain}"/> Cesium World Terrain</label>
    <small v-if="status" role="status">{{status}}</small>
    <small v-else>Слои расходуют квоту ion. 3D и рельеф видны при приближении.</small>
    <button v-if="settings.image||settings.model||settings.terrain" @click="settings={image:0,model:0,terrain:false}">Отключить ion</button>
  </div>
</template>
<style scoped>
.ion-controls{display:grid;gap:8px;min-width:0;padding:12px 0;border-block:1px solid #333;font:600 12px var(--body)}
.ion-controls strong{color:var(--accent);font:700 12px var(--mono);letter-spacing:.08em}
.ion-controls label{display:grid;gap:4px;min-width:0}
.ion-controls select,.ion-controls button{box-sizing:border-box;min-width:0;width:100%;padding:8px;background:#191919;border:1px solid #444;color:#fff;border-radius:4px;font:inherit}
.ion-controls .terrain{display:flex;align-items:center;gap:7px}
.ion-controls small{color:#bbb;line-height:1.55}
</style>
