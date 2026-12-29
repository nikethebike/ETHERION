<script setup lang="ts">
import {ref,onMounted,onUnmounted} from 'vue'
const props=defineProps<{level:()=>number,count?:number}>()
const bars=ref<number[]>(Array(props.count??76).fill(0))
let frame=0,last=0
function sample(time:number){
  if(time-last>=40){
    bars.value.shift()
    bars.value.push(props.level())
    last=time
  }
  frame=requestAnimationFrame(sample)
}
onMounted(()=>frame=requestAnimationFrame(sample))
onUnmounted(()=>cancelAnimationFrame(frame))
</script>

<template>
  <div class="wave" aria-hidden="true">
    <i v-for="(v,i) in bars" :key="i" :style="{height:2+24*v+'px',opacity:.28+.72*v}"/>
  </div>
</template>

<style scoped>
.wave{display:flex;align-items:center;justify-content:space-between;height:28px;mask-image:linear-gradient(90deg,transparent,#000 20%,#000)}
.wave i{background:var(--accent);width:2px;border-radius:1px}
</style>
