/** Feed live MP3/ADTS explicitly so the browser need not probe an unbounded file. */
export function attachStream(audio:HTMLAudioElement,path:string,codec:string,failed:()=>void){
  const type=/mp3/i.test(codec)?'audio/mpeg':/aac/i.test(codec)?'audio/aac':''
  if(!type||typeof MediaSource==='undefined'||!MediaSource.isTypeSupported(type)){
    audio.src=path
    return ()=>{}
  }
  const source=new MediaSource()
  const controller=new AbortController(),signal=controller.signal
  const url=URL.createObjectURL(source)
  async function pump(){
    const response=await fetch(path,{signal})
    if(!response.ok||!response.body)throw Error()
    const mime=response.headers.get('content-type')?.split(';')[0]||type
    const buffer=source.addSourceBuffer(mime)
    const reader=response.body.getReader()
    const update=(action:()=>void)=>new Promise<void>((resolve,reject)=>{
      buffer.onupdateend=()=>resolve()
      buffer.onerror=buffer.onabort=()=>reject()
      action()
    })
    while(!signal.aborted){
      const {value,done}=await reader.read()
      if(done)throw Error()
      if(buffer.buffered.length&&audio.currentTime-buffer.buffered.start(0)>45)
        await update(()=>buffer.remove(0,audio.currentTime-15))
      while(buffer.buffered.length&&buffer.buffered.end(buffer.buffered.length-1)-audio.currentTime>25){
        signal.throwIfAborted()
        await new Promise(resolve=>setTimeout(resolve,500))
      }
      signal.throwIfAborted()
      await update(()=>buffer.appendBuffer(value.slice()))
    }
  }
  source.addEventListener('sourceopen',()=>void pump().catch(()=>{if(!signal.aborted)failed()}),{once:true,signal})
  audio.src=url
  return ()=>{controller.abort();URL.revokeObjectURL(url)}
}
