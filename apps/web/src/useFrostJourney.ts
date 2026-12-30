import {computed,onUnmounted,ref} from 'vue'
import {frostRoute,frostSeason,frostFrame,type FrostAction} from './frostJourney'
export function useFrostJourney(){
  const enabled=ref(false),route=ref(frostRoute(frostSeason(Date.now())))
  const epoch=ref(Date.now()),real=ref(Date.now()),demo=ref(false),speed=ref(0),tv=ref(false),revision=ref(0)
  const frame=computed(()=>frostFrame(route.value,epoch.value))
  let timer=0,previous=performance.now()
  function tick(){
    const now=performance.now(),dt=Math.max(0,now-previous)
    previous=now
    if(document.hidden)return
    real.value=Date.now()
    if(!demo.value)epoch.value=real.value
    else if(speed.value){
      epoch.value=Math.min(route.value.end,epoch.value+Math.min(dt,1000)*speed.value)
      if(epoch.value>=route.value.end)speed.value=0
    }
  }
  function open(){
    if(enabled.value)return
    route.value=frostRoute(frostSeason(Date.now()))
    enabled.value=true
    live()
    previous=performance.now()
    timer=window.setInterval(tick,250)
  }
  function close(){
    enabled.value=tv.value=false
    speed.value=0
    clearInterval(timer)
  }
  function live(){revision.value++;demo.value=false;speed.value=0;epoch.value=real.value=Date.now()}
  function replay(){revision.value++;demo.value=true;epoch.value=route.value.start;play(600)}
  function seek(t:number){
    if(!Number.isFinite(t))return
    revision.value++;demo.value=true;speed.value=0;epoch.value=Math.max(route.value.start,Math.min(route.value.end,t))
  }
  function play(rate:number){
    if(![0,60,300,600,1800].includes(rate))return
    if(!demo.value){revision.value++;demo.value=true;epoch.value=Math.max(route.value.start,Math.min(route.value.end,epoch.value))}
    if(rate&&epoch.value>=route.value.end){revision.value++;epoch.value=route.value.start}
    speed.value=rate;previous=performance.now()
  }
  function television(on:boolean){
    if(on&&frame.value.phase!=='flying')replay()
    tv.value=on
  }
  function say(){
    const f=frame.value
    const lead=demo.value?'В демонстрации. ':'По праздничному сценарию. '
    if(f.phase==='waiting')return lead+'Дед Мороз ещё готовится к вылету из Великого Устюга. Можно включить демо.'
    if(f.phase==='home')return lead+'Дед Мороз вернулся домой. Условных подарков: '+f.gifts+'.'
    return lead+'Дед Мороз летит к городу '+f.next?.name+'. Пройдено остановок: '+f.visited+'. Условных подарков: '+f.gifts+'.'
  }
  function command(action:FrostAction){
    if(action==='close'){close();return 'Новогоднее путешествие закрыто.'}
    open()
    if(action==='replay'){replay();return 'Запускаю демонстрацию новогоднего путешествия.'}
    if(action==='live'){live();return 'Возвращаю праздничный сценарий к реальному календарю.'}
    if(action==='pause'){play(0);return 'Демонстрация на паузе.'}
    if(action==='tv'){
      television(true)
      return demo.value?'Включаю телекамеру демонстрационного полёта.':'Включаю автоматическую камеру праздничного маршрута.'
    }
    return say()
  }
  onUnmounted(close)
  return {enabled,route,epoch,real,demo,speed,tv,revision,frame,open,close,live,replay,seek,play,television,say,command}
}
