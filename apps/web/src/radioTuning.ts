/** A short dial sweep. All transients share one envelope and a hard time limit. */
export function radioTuning(ctx:AudioContext,volume:number){
  const rate=ctx.sampleRate
  const buffer=ctx.createBuffer(1,Math.floor(rate*.95),rate)
  const pcm=buffer.getChannelData(0)
  const direction=Math.random()<.5?1:-1
  let low=0,high=0,phase=0,crackle=0
  for(let i=0;i<pcm.length;i++){
    const t=i/rate
    const noise=Math.random()*2-1
    // Band-limited hiss, moving across the dial in two passes.
    const sweep=Math.sin(t*11*direction)
    low+=.055*(noise-low)
    high+=(.36+.19*sweep)*(noise-high)
    if(Math.random()<42/rate)crackle=(Math.random()-.5)*.8
    crackle*=.93
    const delta=Math.min(Math.abs(t-.22),Math.abs(t-.58))
    const carrier=Math.exp(-delta*22)
    phase+=2*Math.PI*(340+delta*13200)/rate
    const gate=Math.min(1,t/.016,(.95-t)/.24)
    const flutter=.8+.13*Math.sin(74*t)+.07*Math.sin(119*t)
    pcm[i]=gate*flutter*((high-low)*(.75-.5*carrier)+.115*carrier*Math.sin(phase)+crackle)
  }
  const source=ctx.createBufferSource(),gain=ctx.createGain()
  source.buffer=buffer
  gain.gain.value=volume*.48
  source.connect(gain).connect(ctx.destination)
  source.onended=()=>{source.disconnect();gain.disconnect()}
  source.start()
  return {
    level(value:number){gain.gain.setTargetAtTime(value*.48,ctx.currentTime,.01)},
    fade(){
      gain.gain.setTargetAtTime(0,ctx.currentTime,.012)
      source.stop(ctx.currentTime+.065)
    }
  }
}
