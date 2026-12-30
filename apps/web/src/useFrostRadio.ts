import {onUnmounted,ref,watch,type Ref} from 'vue'
import {frostStage,frostTransmission,squelchSamples,type FrostRadioLine,type FrostTransmission} from './frostRadio'
import type {FrostFrame,FrostRoute} from './frostJourney'
type Current=()=>{route:FrostRoute,frame:FrostFrame,demo:boolean}
const pause=(ms:number,signal:AbortSignal)=>new Promise<void>((resolve,reject)=>{
  signal.throwIfAborted()
  const id=window.setTimeout(()=>{signal.removeEventListener('abort',cancel);resolve()},ms)
  function cancel(){clearTimeout(id);reject(signal.reason)}
  signal.addEventListener('abort',cancel,{once:true})
})
/** Opt-in local TTS with a bounded, single-flight fictional channel. */
export function useFrostRadio(open:Ref<boolean>,blocked:Ref<boolean>,revision:Ref<number>,current:Current){
  const enabled=ref(false),playing=ref(false),status=ref('Рация выключена'),speaker=ref(''),volume=ref(.5)
  const transcript=ref<FrostTransmission>()
  let stage='',turn=0,replay:FrostTransmission|undefined
  function select(advance=false){
    const {route,frame,demo}=current()
    const key=frostStage(route,frame,demo)
    if(stage!==key){stage=key;turn=0}
    else if(advance)turn++
    return frostTransmission(route,frame,demo,turn)
  }
  let context:AudioContext|undefined,bus:GainNode|undefined
  let job:AbortController|undefined,timer=0,lastKey='',nextAt=0
  let disposed=false,rotateAt=0
  const cache=new Map<string,AudioBuffer>()
  function unlock(){
    try{
      if(!window.AudioContext)return false
      if(!context||context.state==='closed'){
        context=new AudioContext()
        bus=context.createGain()
        bus.gain.value=volume.value
        bus.connect(context.destination)
      }
      if(context.state!=='running')void context.resume().catch(()=>{})
      return true
    }catch{return false}
  }
  watch(volume,v=>{if(bus)bus.gain.setTargetAtTime(Math.max(0,Math.min(1,v)),bus.context.currentTime,.02)})
  async function audio(line:FrostRadioLine,signal:AbortSignal){
    signal.throwIfAborted()
    const hit=cache.get(line.text)
    if(hit)return hit
    const r=await fetch('/api/tts',{
      method:'POST',headers:{'X-Etherion':'web','Content-Type':'application/json'},
      body:JSON.stringify({text:line.text}),signal:AbortSignal.any([signal,AbortSignal.timeout(90000)])
    })
    if(!r.ok)throw Error('Локальный TTS недоступен.')
    const bytes=await r.arrayBuffer()
    signal.throwIfAborted()
    if(bytes.byteLength<44||bytes.byteLength>3000000)throw Error('Некорректная запись TTS.')
    const clip=await context!.decodeAudioData(bytes)
    signal.throwIfAborted()
    if(!clip.duration||clip.duration>60)throw Error('Некорректная продолжительность записи.')
    if(cache.size>=26)cache.delete(cache.keys().next().value!)
    cache.set(line.text,clip)
    return clip
  }
  function play(clip:AudioBuffer,rate:number,signal:AbortSignal){
    return new Promise<void>((resolve,reject)=>{
      signal.throwIfAborted()
      const ctx=context!
      if(ctx.state!=='running')return reject(Error('Нажмите «Повтор», чтобы разрешить звук.'))
      const source=ctx.createBufferSource(),high=ctx.createBiquadFilter(),low=ctx.createBiquadFilter(),comp=ctx.createDynamicsCompressor()
      source.buffer=clip;source.playbackRate.value=rate
      high.type='highpass';high.frequency.value=350;high.Q.value=.7
      low.type='lowpass';low.frequency.value=2850;low.Q.value=.8
      comp.threshold.value=-24;comp.ratio.value=5
      source.connect(high).connect(low).connect(comp).connect(bus!)
      let done=false
      const finish=(error?:unknown)=>{
        if(done)return
        done=true
        signal.removeEventListener('abort',cancel)
        source.disconnect();high.disconnect();low.disconnect();comp.disconnect()
        if(error)reject(error);else resolve()
      }
      function cancel(){try{source.stop()}catch{}finish(signal.reason||Error('Остановлено'))}
      source.onended=()=>finish()
      signal.addEventListener('abort',cancel,{once:true})
      try{source.start()}catch(e){finish(e)}
    })
  }
  function squelch(signal:AbortSignal){
    const ctx=context!,samples=squelchSamples(ctx.sampleRate)
    const b=ctx.createBuffer(1,samples.length,ctx.sampleRate)
    b.getChannelData(0).set(samples)
    return play(b,1,signal)
  }
  async function transmit(message:FrostTransmission){
    const controller=new AbortController(),signal=controller.signal
    job=controller
    transcript.value=message
    playing.value=true
    try{
      for(const line of message.lines){
        status.value='Синтез · '+line.callsign
        speaker.value=line.callsign
        const clip=await audio(line,signal)
        signal.throwIfAborted()
        status.value='В эфире · '+line.callsign
        await squelch(signal)
        await play(clip,line.speaker==='frost'?.92:1.06,signal)
        await squelch(signal)
        await pause(450,signal)
      }
      signal.throwIfAborted()
      lastKey=message.key
      replay=undefined
      status.value='Канал открыт · ожидание сообщения'
      nextAt=performance.now()+8000
      rotateAt=performance.now()+25000
    }catch(e){
      if(!signal.aborted){
        status.value=e instanceof Error?e.message:'Не удалось озвучить рацию.'
        // Do not hammer the synthesizer after errors.
        nextAt=performance.now()+30000
      }
    }finally{
      if(job===controller){job=undefined;playing.value=false;speaker.value=''}
    }
  }
  function cancel(){job?.abort();job=undefined;playing.value=false;speaker.value=''}
  function blockReason(){
    if(!open.value)return 'Путешествие закрыто'
    if(document.hidden)return 'Рация приостановлена · вкладка скрыта'
    if(blocked.value)return 'Рация приостановлена · Марк или другое радио'
    if(!window.AudioContext)return 'Браузер не поддерживает звук. Реплики доступны текстом.'
    if(!context||context.state!=='running')return 'Нажмите «Повтор», чтобы разрешить звук.'
    return ''
  }
  function tick(){
    if(!enabled.value||disposed)return
    const reason=blockReason()
    if(reason){cancel();status.value=reason;return}
    if(job||performance.now()<nextAt)return
    let message=replay??select()
    if(!message.final&&message.key===lastKey&&performance.now()>=rotateAt){
      message=select(true)
    }
    if(message.key===lastKey){status.value='Канал открыт · ожидание сообщения';return}
    void transmit(message)
  }
  function enable(){
    if(disposed||!open.value)return
    const ready=unlock()
    enabled.value=true
    transcript.value=select()
    status.value=ready?'Канал открыт':'Браузер не поддерживает звук'
    if(!timer)timer=window.setInterval(tick,1000)
    tick()
  }
  function disable(){
    enabled.value=false
    clearInterval(timer);timer=0
    cancel();lastKey='';nextAt=0;stage='';replay=undefined
    status.value='Рация выключена'
  }
  function request(advance:boolean){
    if(!enabled.value){enable();return}
    unlock()
    cancel();lastKey='';nextAt=0
    replay=advance?select(true):transcript.value??select()
    transcript.value=replay
    tick()
  }
  watch(open,v=>{if(!v)disable()})
  watch(blocked,()=>tick(),{flush:'sync'})
  // Explicit seek, live switch or replay cancels stale audio. Automatic
  // route advancement simply selects the newest message when the channel is free.
  watch(revision,()=>{
    if(!enabled.value)return
    cancel();lastKey='';stage='';replay=undefined;nextAt=performance.now()+1000
    transcript.value=select()
  },{flush:'post'})
  document.addEventListener('visibilitychange',tick)
  onUnmounted(()=>{
    disposed=true;disable()
    document.removeEventListener('visibilitychange',tick)
    bus?.disconnect()
    void context?.close().catch(()=>{})
    cache.clear()
  })
  return {enabled,playing,status,speaker,volume,transcript,enable,disable,repeat:()=>request(false),next:()=>request(true)}
}
