import type {FrostFrame,FrostRoute} from './frostJourney'
export type FrostSpeaker='frost'|'north'
export type FrostRadioLine={speaker:FrostSpeaker,callsign:string,text:string}
export type FrostTransmission={key:string,lines:FrostRadioLine[]}
const frost=(text:string):FrostRadioLine=>({speaker:'frost',callsign:'МОРОЗ-01',text})
const north=(text:string):FrostRadioLine=>({speaker:'north',callsign:'СЕВЕР',text})
/** Entirely fictional scripted holiday voices; no actual radio source or aviation telemetry. */
export function frostTransmission(route:FrostRoute,frame:FrostFrame,demo:boolean):FrostTransmission{
  const key=[route.year,demo?'demo':'calendar',frame.phase,frame.index].join(':')
  let lines:FrostRadioLine[]
  if(frame.phase==='waiting')lines=[
    north('Мороз ноль один, это Север. Проверка праздничной связи. Как слышно?'),
    frost('Север, Мороз ноль один. Слышу отлично. Подарки загружены, тройка готова, ждём Новый год.')
  ]
  else if(frame.phase==='home')lines=[
    frost('Север, Мороз ноль один. Сказочное путешествие завершено. Вернулись в Великий Устюг.'),
    north('Мороз ноль один, Север. Принято. С Новым годом! Конец праздничной связи.')
  ]
  else if(frame.index===0)lines=[
    frost('Север, Мороз ноль один. Начинаем новогоднее путешествие. Первая остановка: '+frame.next?.name+'.'),
    north('Мороз ноль один, Север. Праздничная связь установлена. Счастливого пути!')
  ]
  else lines=[
    frost('Север, Мороз ноль один. Остановка '+frame.last.name+' завершена. Продолжаем к городу '+frame.next?.name+'.'),
    north('Мороз ноль один, Север. Принято. В сказочном журнале уже '+frame.gifts+' подарков. Счастливого Нового года!')
  ]
  return {key,lines}
}
/** Short squelch burst, gently faded, with a deterministic low-amplitude noise seed. */
export function squelchSamples(sampleRate:number,seconds=.11):Float32Array{
  const n=Math.max(1,Math.floor(sampleRate*seconds)),samples=new Float32Array(n)
  let seed=127
  for(let i=0;i<n;i++){
    seed=(Math.imul(seed,1664525)+1013904223)>>>0
    const envelope=Math.min(1,i/Math.max(1,sampleRate*.008),(n-1-i)/Math.max(1,sampleRate*.018))
    samples[i]=(seed/2147483648-1)*envelope*.14
  }
  return samples
}
