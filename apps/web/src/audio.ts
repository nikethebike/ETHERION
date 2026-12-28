// Capture only on user request. The local recognizer takes mono signed PCM at 16 kHz.
export async function capture(measure=false) {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
  try {
    const recorder = new MediaRecorder(stream)
    const chunks: Blob[] = []
    const stopped = new Promise<Blob>((resolve, reject) => {
      recorder.ondataavailable = e => chunks.push(e.data)
      recorder.onstop = () => resolve(new Blob(chunks))
      recorder.onerror = reject
    })
    recorder.start()
    let context:AudioContext|undefined
    let level=()=>0
    if(measure) {
      try {
        context=new AudioContext()
        const analyser=context.createAnalyser()
        analyser.fftSize=1024
        context.createMediaStreamSource(stream).connect(analyser)
        const samples=new Float32Array(analyser.fftSize)
        level=()=>{
          analyser.getFloatTimeDomainData(samples)
          let energy=0
          for(const sample of samples) energy+=sample*sample
          return Math.min(1,Math.log1p(Math.sqrt(energy/samples.length)*32)/2)
        }
      } catch { /* Recording can continue without a level meter. */ }
    }
    const finish=async () => {
      void context?.close().catch(()=>{})
      if(recorder.state!=='inactive') recorder.stop()
      stream.getTracks().forEach(t => t.stop())
      const audio = new OfflineAudioContext(1, 1, 16000)
      const buffer = await audio.decodeAudioData(await (await stopped).arrayBuffer())
      const pcm = buffer.getChannelData(0).subarray(0, 480000)
      return Int16Array.from(pcm, n => Math.max(-1, Math.min(1, n)) * 32767)
    }
    return Object.assign(finish,{level})
  } catch (e) {
    stream.getTracks().forEach(t => t.stop())
    throw e
  }
}

// /api/tts returns a canonical mono PCM16 WAV at 16 kHz. Read a 40 ms
// window at the playback cursor, without rerouting audio through Web Audio.
export async function voiceMeter(wav: Blob) {
  const bytes = await wav.arrayBuffer()
  if (bytes.byteLength < 46 || new DataView(bytes).getUint32(36) !== 0x64617461) {
    return () => 0
  }
  const samples = new Int16Array(bytes, 44)
  return (time: number) => {
    const start = Math.max(0, Math.floor(time * 16000) - 320)
    const end = Math.min(samples.length, start + 640)
    let energy = 0
    for (let i = start; i < end; i++) energy += (samples[i] / 32768) ** 2
    const rms = Math.sqrt(energy / Math.max(1, end - start))
    return Math.min(1, Math.log1p(rms * 32) / 2)
  }
}
