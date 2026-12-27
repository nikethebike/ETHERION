import { ref } from 'vue'

// One audio clock for the instrument. Keep interface sounds separate from TTS.
const key = 'etherion.projectionSound'
export const effects = ref(localStorage.getItem(key) !== 'off')
let context: AudioContext | undefined
let output: GainNode | undefined
let assembly: GainNode | undefined
const clips = new Map<string, AudioBuffer>()

// Called directly by a user gesture, before transcription or network I/O.
export function unlockSound() {
  if (!effects.value || !window.AudioContext) return
  try {
    context ??= new AudioContext()
    if (context.state !== 'running') void context.resume().catch(() => {})
  } catch {
    // Audio may be disabled by browser policy. The projection still works.
  }
}

function fadeOut() {
  if (!output) return
  const old = output
  old.gain.setTargetAtTime(0, old.context.currentTime, .009)
  window.setTimeout(() => old.disconnect(), 90)
  output = assembly = undefined
}

function begin(speaking: boolean) {
  fadeOut()
  if (!effects.value || !context || context.state === 'closed') return
  output = context.createGain()
  output.gain.value = speaking ? .065 : .31
  output.connect(context.destination)
  return output
}

export function duckSound(speaking: boolean) {
  if (assembly) assembly.gain.setTargetAtTime(speaking ? .065 : .31, assembly.context.currentTime, .04)
}

// A small motorized optical assembly: rail travel, damped stops and spring latches.
// Render on demand at the device sample rate, then reuse the short stereo buffers.
const tau = 2 * Math.PI
type Part = 'drive' | 'latch' | 'stop'
type Mode = [frequency: number, decay: number, weight: number]
const resonances: Record<Part, Mode[]> = {
  drive: [[116,.042,.46], [246,.026,.29], [491,.015,.16], [1130,.008,.09]],
  latch: [[438,.018,.35], [1176,.013,.32], [2320,.009,.21], [3580,.005,.12]],
  stop: [[94,.046,.53], [187,.034,.26], [393,.022,.15], [890,.011,.06]]
}

function mechanism(clip: AudioBuffer, seed: number) {
  const rate = clip.sampleRate
  const left = clip.getChannelData(0)
  const right = clip.getChannelData(1)
  function noise() {
    seed = (Math.imul(seed,1664525) + 1013904223) >>> 0
    return seed / 2147483648 - 1
  }

  // A contact excites several resonances of the housing with different decay times.
  function contact(at:number, part:Part, strength:number, pan=0, tuning=1) {
    const start = Math.round(at*rate)
    const modes = resonances[part]
    const count = Math.min(clip.length-start, Math.ceil(6*modes[0][1]*rate))
    const excite = part==='latch' ? .00036 : .0016
    let friction = 0
    for (let i=0; i<count; i++) {
      const t = i/rate
      const attack = 1-Math.exp(-t/excite)
      friction += .32*(noise()-friction)
      let sample = friction*.65*Math.exp(-t/(excite*5))
      for (const [frequency, decay, weight] of modes) {
        sample += weight*Math.sin(tau*frequency*tuning*t)*Math.exp(-t/decay)
      }
      sample *= attack*strength
      left[start+i] += sample*(1-pan)*.5
      right[start+i] += sample*(1+pan)*.5
    }
  }

  // Smooth acceleration and braking, with a little unevenness in the bearings.
  function travel(at:number, duration:number, closing:boolean) {
    const start = Math.round(at*rate)
    const count = Math.min(clip.length-start,Math.round(duration*rate))
    let rotation=0, roughness=0, low=0, high=0, air=0
    const pole = (hz:number) => 1-Math.exp(-tau*hz/rate)
    const slow=pole(280), fast=pole(2100), drift=pole(22), wind=pole(630)
    for (let i=0; i<count; i++) {
      const u = i/count
      const speed = Math.min(1,u/.28,(1-u)/.38)
      const curve = speed*speed*(3-2*speed)
      const speedFactor = closing ? 1-.22*u : .85+.15*u
      const n = noise()
      roughness += drift*(n-roughness)
      low += slow*(n-low)
      high += fast*(n-high)
      air += wind*(noise()-air)
      rotation += tau*(9+25*curve*speedFactor+roughness*8)/rate
      const motor = .033*Math.sin(6*rotation)+.014*Math.sin(12*rotation+.16*Math.sin(rotation))
      const rails = (high-low)*(.21+.04*Math.sin(3*rotation))
      const sample = curve*(motor+rails+air*.32)
      const pan = (closing ? -1 : 1)*.24*(2*u-1)
      left[start+i] += sample*(1-pan)
      right[start+i] += sample*(1+pan)
    }
  }

  // Early reflections soften the contacts without a long electronic reverb tail.
  function finish() {
    const a = Math.round(.011*rate), b = Math.round(.019*rate)
    for (let i=clip.length-1; i>=b; i--) {
      const fade = Math.min(1,(clip.length-1-i)/(.012*rate))
      left[i] = (left[i]+.13*right[i-a]+.065*left[i-b])*fade
      right[i] = (right[i]+.11*left[i-b]+.075*right[i-a])*fade
    }
  }
  return {contact,travel,finish}
}

function play(bus:GainNode, name:string, duration:number, score:(m:ReturnType<typeof mechanism>)=>void) {
  const ctx=bus.context
  let clip=clips.get(name)
  if (!clip) {
    clip=ctx.createBuffer(2,Math.ceil(duration*ctx.sampleRate),ctx.sampleRate)
    const body=mechanism(clip, 127+clips.size*739)
    score(body)
    body.finish()
    clips.set(name,clip)
  }
  const source=ctx.createBufferSource()
  source.buffer=clip
  source.connect(bus)
  source.start()
}

export function assembleSound(speaking: boolean) {
  unlockSound()
  const bus = begin(speaking)
  if (!bus) return
  assembly = bus
  play(bus,'open',1.14,({contact,travel})=>{
    contact(0,'latch',.36,-.18)
    contact(.027,'drive',.69)
    travel(.034,.82,false)
    contact(.73,'latch',.24,.32,.94)
    contact(.831,'stop',.68)
    contact(.859,'latch',.19,-.12,1.04)
  })
}

export function dockSound(index: number, right: boolean) {
  if (!assembly) return
  const slot = index%3
  const pan = right ? .56 : -.56
  const tuning = [1,.93,1.065][slot] * (right ? .97 : 1)
  play(assembly,'panel-'+slot+'-'+right,.18,({contact})=>{
    const at = right ? .018 : 0
    contact(at,'latch',.24,pan,tuning)
    contact(at+.015+slot*.002,'latch',.095,pan,tuning*.86)
  })
}

export function retractSound() {
  const bus = begin(false)
  if (!bus) return
  play(bus,'close',.78,({contact,travel})=>{
    contact(0,'latch',.28,.25,.91)
    contact(.032,'drive',.42,-.22,.92)
    travel(.046,.556,true)
    contact(.59,'stop',.8)
    contact(.618,'latch',.32,.08,.84)
    contact(.642,'latch',.085,.06,.93)
  })
}

export function toggleEffects(speaking: boolean) {
  effects.value = !effects.value
  if (effects.value) {
    unlockSound()
    assembly = begin(speaking)
    dockSound(0,false)
  } else fadeOut()
  localStorage.setItem(key,effects.value ? 'on' : 'off')
}
