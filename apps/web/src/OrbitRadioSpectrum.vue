<script setup lang="ts">
import {ref,onMounted,onBeforeUnmount} from 'vue'
const props=defineProps<{node:AnalyserNode}>()
const canvas=ref<HTMLCanvasElement>()
let id=0
onMounted(()=>{
  const ctx=canvas.value!.getContext('2d')!
  const spectrum=new Uint8Array(props.node.frequencyBinCount)
  let last=0
  function frame(t:number){
    id=requestAnimationFrame(frame)
    if(t-last<80)return
    last=t
    props.node.getByteFrequencyData(spectrum)
    ctx.clearRect(0,0,320,36)
    ctx.fillStyle='#ffef00'
    for(let i=0;i<64;i++){
      const h=1+Math.round(spectrum[Math.floor(126*(i/64)**2)]/255*34)
      ctx.fillRect(i*5,36-h,3,h)
    }
  }
  id=requestAnimationFrame(frame)
})
onBeforeUnmount(()=>cancelAnimationFrame(id))
</script>
<template><canvas ref="canvas" width="320" height="36" aria-label="Спектр аудиосигнала" style="width:100%"/></template>
