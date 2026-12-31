<script setup lang="ts">
import {onMounted,onBeforeUnmount} from 'vue'
import type {CameraDelta} from './station'

const emit=defineEmits<{adjust:[delta:CameraDelta],zoom:[factor:number],reset:[]}>()
type Pointer={x:number,y:number,button:number}
const pointers=new Map<number,Pointer>()
function start(e:PointerEvent){
  const el=e.currentTarget as HTMLElement
  el.focus({preventScroll:true})
  el.setPointerCapture(e.pointerId)
  pointers.set(e.pointerId,{x:e.clientX,y:e.clientY,button:e.button})
}
function move(e:PointerEvent){
  const p=pointers.get(e.pointerId)
  if(!p)return
  const h=Math.max(1,(e.currentTarget as HTMLElement).clientHeight)
  const dx=(e.clientX-p.x)/h,dy=(e.clientY-p.y)/h
  const other=[...pointers.values()].find(q=>q!==p)
  if(other){
    const before=Math.hypot(p.x-other.x,p.y-other.y)
    const after=Math.hypot(e.clientX-other.x,e.clientY-other.y)
    if(before>5&&after>5){
      emit('zoom',after/before)
      const angle=Math.atan2(e.clientY-other.y,e.clientX-other.x)-Math.atan2(p.y-other.y,p.x-other.x)
      emit('adjust',{right:-dx,up:dy,roll:-angle})
    }
  }else if(p.button===2||e.shiftKey)emit('adjust',{right:-dx*2,up:dy*2})
  else if(p.button===1||e.altKey)emit('adjust',{forward:-dy*2,roll:dx*Math.PI})
  else emit('adjust',{yaw:dx,pitch:-dy})
  p.x=e.clientX
  p.y=e.clientY
}
const keys=new Set<string>()
let frame=0,last=0
function tick(now:number){
  const step=Math.min(.05,Math.max(0,(now-last)/1000))
  last=now
  const axis=(a:string,b:string)=>(Number(keys.has(a))-Number(keys.has(b)))*step
  emit('adjust',{right:axis('KeyD','KeyA'),forward:axis('KeyW','KeyS'),up:axis('KeyR','KeyF'),
    roll:axis('KeyE','KeyQ'),yaw:axis('ArrowRight','ArrowLeft'),pitch:axis('ArrowUp','ArrowDown')})
  frame=requestAnimationFrame(tick)
}
function release(){
  keys.clear()
  cancelAnimationFrame(frame)
  frame=0
}
function keydown(e:KeyboardEvent){
  if(e.ctrlKey||e.altKey||e.metaKey||e.isComposing)return
  if(e.target instanceof HTMLElement&&(e.target.isContentEditable||e.target.closest('input,textarea,select')))return
  if(e.code==='Digit0'||e.code==='Numpad0'){release();emit('reset');return}
  if(!/^(Key[WASDRFQE]|Arrow(Left|Right|Up|Down))$/.test(e.code))return
  e.preventDefault()
  keys.add(e.code)
  if(!frame){last=performance.now();frame=requestAnimationFrame(tick)}
}
function keyup(e:KeyboardEvent){
  if(keys.delete(e.code)&&!keys.size)release()
}
onMounted(()=>{
  window.addEventListener('keydown',keydown)
  window.addEventListener('keyup',keyup)
  window.addEventListener('blur',release)
  document.addEventListener('focusin',release)
})
onBeforeUnmount(()=>{
  release()
  window.removeEventListener('keydown',keydown)
  window.removeEventListener('keyup',keyup)
  window.removeEventListener('blur',release)
  document.removeEventListener('focusin',release)
})
</script>
<template>
  <div class="flight-input" tabindex="0" aria-label="Управление камерой спутника"
    @contextmenu.prevent @pointerdown="start" @pointermove="move" @lostpointercapture="pointers.delete($event.pointerId)"
    @wheel.prevent="emit('zoom',Math.exp(-Math.max(-1,Math.min(1,$event.deltaY/100))*.18))"
    @dblclick="emit('reset')"/>
</template>
<style scoped>
.flight-input{position:absolute;inset:0;cursor:grab;touch-action:none;user-select:none;outline:none}
.flight-input:active{cursor:grabbing}
</style>
