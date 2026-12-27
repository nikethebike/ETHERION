<script setup lang="ts">
import { ref } from 'vue'
defineProps<{ text:string }>()
const copied = ref(-1)
async function copy(code:string, i:number) {
  await navigator.clipboard.writeText(code)
  copied.value = i
  setTimeout(() => copied.value = -1, 1600)
}
</script>
<template>
  <div class="message-text">
    <template v-for="(part,i) in text.split('```')" :key="i">
      <div v-if="i%2" class="code">
        <div>{{ part.split('\n')[0] }}<button @click="copy(part.slice(part.indexOf('\n')+1),i)">{{copied===i?'Скопировано':'Копировать'}}</button></div>
        <pre>{{ part.slice(part.indexOf('\n')+1) }}</pre>
      </div>
      <template v-else>{{part}}</template>
    </template>
  </div>
</template>
