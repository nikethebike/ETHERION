<script setup lang="ts">
import type {aboveHorizon} from './orbitObserver'
import type {Target} from './orbit'
defineProps<{sky:ReturnType<typeof aboveHorizon>}>()
defineEmits<{select:[target:Target]}>()
function position(t:ReturnType<typeof aboveHorizon>[number]){
  const r=46*(1-t.altitude/90),a=t.bearing*Math.PI/180
  return {left:50+r*Math.sin(a)+'%',top:50-r*Math.cos(a)+'%'}
}
</script>
<template>
  <div class="sky-chart" role="group" aria-label="Карта неба. Север сверху, зенит в центре">
    <span>С</span><span>В</span><span>Ю</span><span>З</span>
    <button v-for="t in sky" :key="t.id" :class="{starlink:t.id.startsWith('l')}" :title="t.name" :aria-label="t.name" @click="$emit('select',t)" :style="position(t)"/>
  </div>
</template>
<style scoped>
.sky-chart{position:relative;width:min(70%,196px);aspect-ratio:1;margin:26px auto;border:1px solid #626262;border-radius:50%;background:radial-gradient(circle,transparent 34%,#484848 35%,transparent 36%),linear-gradient(90deg,transparent 49.6%,#444 50%,transparent 50.4%),linear-gradient(transparent 49.6%,#444 50%,transparent 50.4%)}
span{position:absolute;font:11px var(--mono);color:#aaa}
span:nth-child(1){top:-18px;left:48%}
span:nth-child(2){right:-16px;top:47%}
span:nth-child(3){bottom:-18px;left:48%}
span:nth-child(4){left:-16px;top:47%}
.sky-chart button{position:absolute;transform:translate(-50%,-50%);width:10px;height:10px;padding:0;border:1px solid black;border-radius:50%;background:var(--accent)}
.sky-chart button.starlink{width:5px;height:5px;background:#8cc7f9}
.sky-chart button:hover,.sky-chart button:focus-visible{background:white;z-index:1;outline:2px solid white}
</style>
