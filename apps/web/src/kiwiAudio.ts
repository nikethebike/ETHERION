/** Mono L16 is network byte order. HTTP chunks may split individual samples. */
export function kiwiAudio(ctx:AudioContext,output:AnalyserNode,path:string,volume:number,
  started:()=>void,failed:()=>void){
  const controller=new AbortController(),signal=controller.signal
  const gain=ctx.createGain()
  gain.gain.value=volume
  gain.connect(output)
  const sources=new Set<AudioBufferSourceNode>()
  async function pump(){
    const res=await fetch(path,{method:'POST',signal,headers:{'X-Etherion':'web'}})
    const rate=Number(res.headers.get('Content-Type')?.match(/rate=(\d+)/)?.[1])
    if(!res.ok||!res.body||!(rate>=8000&&rate<=24000))throw Error()
    const reader=res.body.getReader()
    let next=0,carry=-1
    while(!signal.aborted){
      const {value,done}=await reader.read()
      if(done||signal.aborted)throw Error()
      let bytes=value
      if(carry>=0){
        bytes=new Uint8Array(value.length+1)
        bytes[0]=carry
        bytes.set(value,1)
      }
      carry=bytes.length%2?bytes[bytes.length-1]:-1
      if(bytes.length<2)continue
      const buffer=ctx.createBuffer(1,bytes.length>>1,rate)
      const pcm=buffer.getChannelData(0),view=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength)
      for(let i=0;i<pcm.length;i++)pcm[i]=view.getInt16(i*2)/32768
      if(next>ctx.currentTime+1.5)continue
      const source=ctx.createBufferSource()
      sources.add(source)
      source.onended=()=>sources.delete(source)
      source.buffer=buffer
      source.connect(gain)
      if(!next)started()
      if(next<=ctx.currentTime)next=ctx.currentTime+.24
      source.start(next)
      next+=buffer.duration
    }
  }
  void pump().catch(()=>{if(!signal.aborted)failed()})
  return {
    level(v:number){gain.gain.setTargetAtTime(v,ctx.currentTime,.025)},
    close(){
      controller.abort()
      for(const source of sources)source.stop()
      sources.clear()
      gain.disconnect()
    }
  }
}
