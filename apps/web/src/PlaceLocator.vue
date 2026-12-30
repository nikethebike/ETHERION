<script setup lang="ts">
import {computed} from 'vue'
import {geoGraticule10,geoOrthographic,geoPath} from 'd3-geo'
import {feature} from 'topojson-client'
import type {Topology} from 'topojson-specification'
import atlas from 'world-atlas/countries-110m.json'
import type {Point} from './orbit'
const props=defineProps<{point:Point,flag?:string}>()
const topology=atlas as unknown as Topology
const land=feature(topology,topology.objects.countries)
const paths=computed(()=>{
  const [lon,lat]=props.point
  const path=geoPath(geoOrthographic().rotate([-lon,-lat]).translate([160,100]).scale(94))
  return {land:path(land)||'',grid:path(geoGraticule10())||''}
})
</script>
<template>
  <svg viewBox="0 0 320 200" role="img" aria-label="Положение на глобусе">
    <circle cx="160" cy="100" r="94" fill="#14171a" stroke="#65696c"/>
    <path :d="paths.land" fill="#43474b" stroke="#101214" stroke-width=".55"/>
    <path :d="paths.grid" stroke="#ffffff30" stroke-width=".45" fill="none"/>
    <circle cx="160" cy="100" r="11" stroke="var(--accent)" fill="none"/>
    <circle cx="160" cy="100" r="4" fill="var(--accent)" stroke="#111"/>
    <image v-if="flag" :href="flag" x="14" y="156" width="40" height="30"/>
  </svg>
</template>
<style scoped>
svg{display:block;width:100%;height:100%}
</style>
