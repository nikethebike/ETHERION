import {ref,computed,onUnmounted} from 'vue'

export function useTimeline(){
  const real=ref(Date.now()),now=ref(real.value),rate=ref(1),live=ref(true)
  let last=performance.now()
  const day=86400000
  function seek(t:number){
    if(!Number.isFinite(t))return
    live.value=false
    now.value=Math.min(Date.now()+day,Math.max(Date.now()-day,t))
    rate.value=0
  }
  function play(speed:number){
    last=performance.now()
    live.value=false
    rate.value=speed
  }
  function reset(){
    now.value=real.value=Date.now()
    rate.value=1
    live.value=true
  }
  const timer=window.setInterval(()=>{
    const tick=performance.now()
    real.value=Date.now()
    if(live.value)now.value=real.value
    else if(rate.value){
      const t=now.value+(tick-last)*rate.value
      if(Math.abs(t-real.value)>day)seek(t)
      else now.value=t
    }
    last=tick
  },1000)
  onUnmounted(()=>clearInterval(timer))
  const utc=computed(()=>new Date(now.value).toISOString().slice(0,19))
  return {real,now,live,rate,utc,seek,play,reset}
}
