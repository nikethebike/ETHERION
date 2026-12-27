<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(defineProps<{
  mark?: boolean
  compact?: boolean
  phase?: string
  admin?: boolean
}>(), {phase: 'static'})

// Ray lengths and weights from the supplied «Эфирион и Марк» design.
const rays = computed(() => {
  if (props.mark) return {count:8, start:84, end:48, width:8, length:22, low:8, high:36, center:7}
  if (props.compact) return {count:12, start:78, end:24, width:9, length:32, low:12, high:54, center:9}
  return {count:12, start:86, end:58, width:6, length:16, low:6, high:28, center:6}
})
</script>

<template>
  <svg class="mk" :class="[phase, {admin: admin && !mark}]" viewBox="0 0 200 200"
       fill="none" stroke="currentColor" aria-hidden="true">
    <polygon v-if="mark" class="plate" points="34,14 186,14 186,152 152,186 14,186 14,48"
             stroke-width="3.5" stroke-linejoin="round"/>
    <template v-if="!compact">
      <circle v-if="!mark" class="adm" cx="100" cy="100" r="96" stroke-width="3" stroke-dasharray="10 6"/>
      <circle class="orbit" cx="100" cy="100" :r="mark?68:86" stroke-width="1.5" stroke-dasharray="2 7" :opacity="mark?0.6:0.7"/>
      <g v-if="!mark" class="g-nodes">
        <circle v-for="angle in [0,120,240]" :key="angle" cx="100" cy="14" r="5" fill="currentColor"
                stroke="none" :transform="'rotate('+angle+' 100 100)'"/>
      </g>
      <g v-if="!mark" class="g-arcs">
        <circle cx="100" cy="100" r="64" stroke-width="6" stroke-linecap="round"
                stroke-dasharray="96 38.04" transform="rotate(-45 100 100)"/>
      </g>
      <circle class="halo" cx="100" cy="100" r="60" stroke-width="2"/>
    </template>
    <g class="rays">
      <line v-for="i in rays.count" :key="i" class="ray" x1="100" x2="100"
            :style="{'--i':i-1,'--d':rays.length,'--lo':rays.low,'--hi':rays.high}"
            :y1="rays.start" :y2="rays.end" :stroke-width="rays.width" stroke-linecap="round"
            :stroke-dasharray="rays.length+' 60'" :transform="'rotate('+((i-1)*360/rays.count)+' 100 100)'"/>
    </g>
    <circle cx="100" cy="100" :r="rays.center" fill="currentColor" stroke="none"/>
  </svg>
</template>

<style scoped>
.mk {display:block;flex:none;aspect-ratio:1}
.mk{color:#FFF300}
.mk.fault{color:#fff}
.g-nodes,.g-arcs,.rays,.adm,.halo,.orbit{transform-box:view-box;transform-origin:100px 100px}
.adm{opacity:0}
.admin .adm{opacity:1;animation:spin 8s linear infinite}
.halo{opacity:0}
@keyframes spin{to{transform:rotate(360deg)}}
@keyframes spinr{to{transform:rotate(-360deg)}}
@keyframes breathe{50%{transform:scale(1.07)}}
@keyframes ripin{from{transform:scale(1.15);opacity:.8}to{transform:scale(.45);opacity:0}}
@keyframes ripout{from{transform:scale(.6);opacity:.8}to{transform:scale(1.3);opacity:0}}
@keyframes eq{0%,100%{stroke-dasharray:var(--lo) 60}50%{stroke-dasharray:var(--hi) 60}}
@keyframes soft{50%{stroke-dasharray:calc(var(--hi)*.8) 60}}
@keyframes blink{50%{opacity:.25}}
@keyframes shake{25%{transform:translateX(-4px)}75%{transform:translateX(4px)}}
@keyframes grow{from{stroke-dasharray:.1 60}to{stroke-dasharray:var(--d) 60}}
@keyframes pop{from{opacity:0;transform:scale(.3)}to{opacity:1}}
.ready .g-arcs{animation:spin 28s linear infinite}
.ready .g-nodes{animation:spinr 16s linear infinite}
.ready .rays{animation:breathe 4s ease-in-out infinite}
.listening .g-arcs{animation:spin 28s linear infinite}
.listening .halo{animation:ripin 1.8s ease-out infinite}
.listening .ray{animation:soft 2s ease-in-out infinite;animation-delay:calc(var(--i)*-.17s)}
.thinking .g-arcs{animation:spin 2.2s linear infinite}
.thinking .g-nodes{animation:spinr 1.4s linear infinite}
.thinking .rays{animation:spin 6s linear infinite}
.speaking .ray{animation:eq .9s ease-in-out infinite;animation-delay:calc(var(--i)*-.23s)}
.speaking .halo{animation:ripout 1.6s ease-out infinite}
.confirm .orbit{stroke-dasharray:none;animation:blink 1s infinite}
.confirm .halo{animation:ripout 1.2s ease-out infinite}
.fault{animation:shake .5s 2}
.fault .g-arcs{opacity:.5}
.boot .orbit,.boot .g-arcs,.boot .g-nodes,.boot .plate{animation:pop .7s ease-out backwards}
.boot .ray{animation:grow .8s ease-out backwards;animation-delay:calc(var(--i)*.07s)}
@media (prefers-reduced-motion:reduce){.mk,.mk *{animation:none!important}}
</style>
