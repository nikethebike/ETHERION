import {test,expect} from '@playwright/test'
import {frostRoute,frostFrame} from '../src/frostJourney'
import {frostTransmission,squelchSamples} from '../src/frostRadio'
import {routeIntent} from '../src/orbitIntent'

test('radio logic: fictional callsigns and phase-specific transmissions',()=>{
  const route=frostRoute(2026)
  const waiting=frostTransmission(route,frostFrame(route,route.start-1),false)
  const departing=frostTransmission(route,frostFrame(route,route.start),true)
  const enroute=frostTransmission(route,frostFrame(route,route.stops[2].time),true)
  const arrived=frostTransmission(route,frostFrame(route,route.end),false)
  expect(waiting.lines.map(l=>l.callsign)).toEqual(['СЕВЕР','МОРОЗ-01'])
  expect(departing.lines.map(l=>l.callsign)).toEqual(['МОРОЗ-01','СЕВЕР'])
  expect(departing.lines[0].text).toContain('Киритимати')
  expect(enroute.lines[0].text).toContain(route.stops[2].name)
  expect(enroute.lines[1].text).toContain('20000')
  expect(arrived.lines[0].text).toContain('Великий Устюг')
  expect(new Set([waiting.key,departing.key,enroute.key,arrived.key]).size).toBe(4)
  expect(frostTransmission(route,frostFrame(route,route.stops[2].time+1000),true).key).toBe(enroute.key)
})
test('radio logic: unique exchanges for the full holiday journey',()=>{
  const route=frostRoute(2026)
  const at=(time:number,turn=0)=>frostTransmission(route,frostFrame(route,time),true,turn)
  const waiting=Array.from({length:12},(_,i)=>at(route.start-1,i))
  const flying=Array.from({length:13},(_,i)=>at(route.start,i))
  const home=Array.from({length:5},(_,i)=>at(route.end,i))
  const stops=route.stops.slice(1,-1).map(stop=>{
    const message=at(stop.time)
    expect(message.lines[0].text).toContain(stop.name)
    expect(message.lines[0].text).not.toContain('Север, позади')
    return message
  })
  const all=[...waiting,...flying,...stops,...home]
  expect(new Set(all.map(m=>m.key)).size).toBe(66)
  expect(new Set(all.flatMap(m=>m.lines.map(l=>l.text))).size).toBe(132)
  expect(at(route.start-1,12)).toEqual(waiting[0])
  expect(at(route.start,13)).toEqual(flying[1])
  expect(all.filter(m=>m.final)).toEqual([home[4]])
})
test('radio logic: sound effect is bounded, deterministic and faded',()=>{
  const a=squelchSamples(16000)
  expect(a.length).toBe(1760)
  expect(a).toEqual(squelchSamples(16000))
  expect(Math.abs(a[0])).toBe(0)
  expect(Math.abs(a[a.length-1])).toBe(0)
  expect(a.every(x=>Number.isFinite(x)&&Math.abs(x)<=.141)).toBe(true)
  expect(a.some(x=>Math.abs(x)>.05)).toBe(true)
})
test('radio logic: new command routes do not replace ordinary radio',()=>{
  expect(routeIntent('Марк, включи рацию Деда Мороза')).toEqual({kind:'frost',action:'radioOn'})
  expect(routeIntent('Марк, повтори переговоры Деда Мороза')).toEqual({kind:'frost',action:'radioRepeat'})
  expect(routeIntent('Марк, выключи рацию Деда Мороза')).toEqual({kind:'frost',action:'radioOff'})
  expect(routeIntent('Марк, включи радио').kind).toBe('radio')
})
test('holiday channel is opt-in and requests only local synthetic speech',async({page})=>{
  await page.clock.install({time:new Date('2026-12-29T12:00:00Z')})
  await page.addInitScript(()=>localStorage.setItem('etherion.search','off'))
  await page.route('**/Cesium.js',route=>route.abort())
  let calls=0
  // Silence WAV means the scenario is tested without Qwen or speakers.
  const length=16000*.1*2
  const wav=Buffer.alloc(44+length)
  wav.write('RIFF',0);wav.writeUInt32LE(36+length,4);wav.write('WAVEfmt ',8);wav.writeUInt32LE(16,16);wav.writeUInt16LE(1,20);wav.writeUInt16LE(1,22)
  wav.writeUInt32LE(16000,24);wav.writeUInt32LE(32000,28);wav.writeUInt16LE(2,32);wav.writeUInt16LE(16,34);wav.write('data',36);wav.writeUInt32LE(length,40)
  await page.route('**/api/tts',route=>{calls++;return route.fulfill({contentType:'audio/wav',body:wav})})
  await page.goto('/#orbit')
  await page.getByRole('button',{name:'Данные',exact:true}).click()
  const panel=page.getByRole('region',{name:'Путешествие Деда Мороза'})
  await panel.getByRole('button',{name:/ДЕД МОРОЗ/}).click()
  const radio=page.getByRole('region',{name:'Праздничная рация'})
  await expect(radio.getByText('Рация выключена')).toBeVisible()
  expect(calls).toBe(0)
  await radio.getByRole('button',{name:'Включить рацию'}).click()
  await expect(radio.getByText(/Проверка праздничной связи/)).toBeVisible()
  await expect.poll(()=>calls,{timeout:10000}).toBeGreaterThan(0)
  await radio.getByRole('button',{name:'Следующий разговор'}).click()
  await expect(radio.getByText(/один валенок/)).toBeVisible()
  await radio.getByRole('button',{name:'Повторить переговоры'}).click()
  await expect(radio.getByText(/один валенок/)).toBeVisible()
  await expect(radio.getByText(/ожидание сообщения/)).toBeVisible({timeout:8000})
  await page.clock.fastForward(27000)
  await expect(radio.getByText(/морковку на свежесть/)).toBeVisible()
  await radio.getByRole('button',{name:'Выключить рацию'}).click()
  await expect(radio.getByText('Рация выключена')).toBeVisible()
})

test('radio logic: cancel local TTS immediately when Mark starts speaking',async()=>{
  const {createRenderer,ref,nextTick}=await import('vue')
  const {useFrostRadio}=await import('../src/useFrostRadio')
  const originals={window:globalThis.window,document:globalThis.document,AudioContext:globalThis.AudioContext,fetch:globalThis.fetch}
  const doc=Object.assign(new EventTarget(),{hidden:false})
  class Context {
    state='running'
    destination={}
    createGain(){return {gain:{value:0,setTargetAtTime(){}},connect(){},disconnect(){}}}
    async close(){this.state='closed'}
    async resume(){this.state='running'}
  }
  let signal:AbortSignal|undefined,calls=0
  Object.assign(globalThis,{
    window:{AudioContext:Context,setTimeout,clearTimeout,setInterval,clearInterval},
    document:doc,AudioContext:Context,
    fetch:(_url:string,options:RequestInit)=>{
      calls++
      signal=options.signal??undefined
      expect(_url).toBe('/api/tts')
      return new Promise<Response>((_,reject)=>signal?.addEventListener('abort',()=>reject(signal!.reason),{once:true}))
    }
  })
  const {createApp}=createRenderer({
    patchProp(){},insert(){},remove(){},createElement(){return {}},createText(){return {}},createComment(){return {}},
    setText(){},setElementText(){},parentNode(){return null},nextSibling(){return null}
  })
  const open=ref(true),blocked=ref(true),revision=ref(0)
  const route=frostRoute(2026)
  let r!:ReturnType<typeof useFrostRadio>
  const app=createApp({setup(){r=useFrostRadio(open,blocked,revision,()=>({route,frame:frostFrame(route,route.start),demo:true}));return ()=>null}})
  try{
    app.mount({})
    r.enable()
    expect(calls).toBe(0)
    expect(r.status.value).toContain('приостановлена')
    blocked.value=false
    await nextTick()
    expect(calls).toBe(1)
    expect(r.playing.value).toBe(true)
    blocked.value=true
    expect(signal?.aborted).toBe(true)
    expect(r.playing.value).toBe(false)
    open.value=false
    await nextTick()
    expect(r.enabled.value).toBe(false)
  }finally{app.unmount();Object.assign(globalThis,originals)}
})
