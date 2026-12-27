<script setup lang="ts">
import { onMounted, onUnmounted, ref, watch } from 'vue'

const props = defineProps<{scanning:boolean, speaking:boolean, portrait:boolean, voiceLevel:()=>number}>()
const canvas = ref<HTMLCanvasElement>()
const tau = Math.PI * 2
const reduced = matchMedia('(prefers-reduced-motion: reduce)')
const points = Array.from({length:1050}, (_,i)=>{
  const y=1-2*(i+.5)/1050, r=Math.sqrt(1-y*y), t=i*2.39996323
  return {x:r*Math.cos(t),y,z:r*Math.sin(t)}
})
const dust = Array.from({length:190}, (_,i)=>({
  a:i*2.39996, distance:220+(i*79%143), delay:(i*17%73)/90, size:1+i%3
}))
let frame=0, previous=0, start=0, angle=0, volume=0, wave=0
const ease=(t:number)=>1-Math.pow(1-Math.min(1,Math.max(0,t)),3)
function draw(now:number) {
  if(!reduced.matches) frame=requestAnimationFrame(draw)
  if(document.hidden || (!reduced.matches && now-previous<25)) return
  const ctx=canvas.value?.getContext('2d')
  if(!ctx) return
  if(!start) start=now
  const age=reduced.matches?6:(now-start)/1000
  const dt=Math.min(.05,(now-previous)/1000)
  previous=now
  angle+=dt*(props.scanning?1.05:.17)
  ctx.setTransform(2,0,0,2,520,520)
  ctx.clearRect(-260,-260,520,520)
  const gold='#fff300'
  ctx.strokeStyle=ctx.fillStyle=gold
  ctx.lineCap='butt'
  const arc=(r:number,a:number,length:number,width:number,alpha:number,dash:number[]=[])=>{
    if(length<=0) return
    ctx.setLineDash(dash)
    ctx.globalAlpha=alpha
    ctx.lineWidth=width
    ctx.beginPath()
    ctx.arc(0,0,r,a,a+length)
    ctx.stroke()
  }
  // Opposing banks of radial scales unfold and lock into concentric tracks.
  const deploy=ease(age/.95)
  const seat=ease((age-.34)/1.12)
  const aperture=70+deploy*118
  for(let bank=0;bank<4;bank++){
    const a=bank*tau/4
    arc(aperture,a+(1-deploy)*tau,1.44*deploy,1.6,.9)
    arc(193-25*(1-seat),a+.34-angle,1.05*seat,.9,.42,[2,4])
    arc(162+55*(1-seat),a+angle*.6,1.48*seat,1,.65)
    arc(165,a+angle*.6,seat*.44,3.8,.85,[2,2])
    arc(202,a-.19,.38*seat,2.4,.74)
    arc(205,a-.125,.25*seat,.7,.5,[1,3])
  }
  ctx.setLineDash([])
  for(let i=0;i<120;i++){
    const t=ease((age-.18-(i%30)*.014)/.65)
    const length=i%10===0?13:i%5===0?8:4
    ctx.save()
    ctx.rotate(tau*i/120-angle*.32+(1-t)*1.25)
    ctx.globalAlpha=(i%5===0?.97:.5)*t
    ctx.fillRect(-.65,-(222-41*t),1.3,length)
    ctx.restore()
  }
  // The particles belong to the instrument, outside the photograph.
  if(age<2.1) for(const p of dust){
    const t=(age-p.delay)/1.25
    if(t<0||t>1) continue
    const a=p.a+ease(t)*.95
    const radius=164+(p.distance-164)*(1-ease(t))
    ctx.save()
    ctx.rotate(a)
    ctx.globalAlpha=Math.sin(t*Math.PI)*.82
    ctx.fillRect(radius,0,1+(1-t)*12,p.size*.55)
    ctx.restore()
  }
  if(!props.portrait){
    ctx.save()
    ctx.rotate(-.27)
    const c=Math.cos(angle), s=Math.sin(angle)
    for(const p of points) {
      const z=p.z*c-p.x*s, x=p.z*s+p.x*c
      const k=108*deploy/(1-z*.24)
      ctx.globalAlpha=(.15+.65*(z+1)/2)*deploy
      ctx.fillRect(x*k,p.y*k,1.5+z,1.5+z)
    }
    ctx.restore()
    arc(119,0,tau*deploy,1,.38)
  }
  for(let i=0;i<3;i++){
    const a=angle*2.1+i*tau/3+seat*3.1
    const x=Math.cos(a)*188,y=Math.sin(a)*188
    const glow=ctx.createRadialGradient(x,y,0,x,y,18)
    glow.addColorStop(0,'#ffffb3')
    glow.addColorStop(.14,'#fff300')
    glow.addColorStop(1,'#ffee0000')
    ctx.globalAlpha=seat
    ctx.fillStyle=glow
    ctx.fillRect(x-18,y-18,36,36)
    ctx.fillStyle='#fff'
    ctx.fillRect(x-2,y-2,4,4)
  }
  const level=props.speaking ? props.voiceLevel() : 0
  volume+=(level-volume)*(1-Math.exp(-dt*(level>volume?32:9)))
  if(!reduced.matches && (props.speaking || volume>.015)) {
    wave=(wave+dt*(.52+volume*.56))%1
    ctx.save()
    ctx.globalCompositeOperation='lighter'
    const radius=168+volume*15
    const halo=ctx.createRadialGradient(0,0,radius-24,0,0,radius+42)
    halo.addColorStop(0,'#ffb70000')
    halo.addColorStop(.4,'#ffe60096')
    halo.addColorStop(1,'#ffb70000')
    ctx.globalAlpha=volume*.88
    ctx.fillStyle=halo
    ctx.fillRect(-240,-240,480,480)
    ctx.shadowColor=gold
    ctx.shadowBlur=14
    for(let i=0;i<3;i++) {
      const t=(wave+i/3)%1
      arc(158+74*t,0,tau,1.2+volume*1.9,Math.sin(t*Math.PI)*(1-t)*volume)
    }
    arc(radius,0,tau,1+volume*2,volume*.9)
    ctx.restore()
    ctx.fillStyle=gold
    for(let i=-16;i<=16;i++){
      const n=(1+Math.cos(i*.19))*(1+volume*(7+4*Math.sin(now*.009+i*1.35)))
      ctx.fillRect(i*4-1,213-n/2,2,n)
    }
  }
  ctx.globalAlpha=1
}
function reset(){
  cancelAnimationFrame(frame)
  previous=start=0
  frame=requestAnimationFrame(draw)
}
watch(()=>props.portrait,()=>{ if(reduced.matches) reset() })
onMounted(()=>{ reduced.addEventListener('change',reset); reset() })
onUnmounted(()=>{ reduced.removeEventListener('change',reset); cancelAnimationFrame(frame) })
</script>
<template><canvas ref="canvas" width="1040" height="1040" aria-hidden="true"></canvas></template>
