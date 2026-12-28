import {computed,ref,shallowRef,watch,onUnmounted,nextTick,type Ref} from 'vue'
import {geoDistance} from 'd3-geo'
import {cameraQuery,camerasAPI,type CameraAction,type RoadCamera,type CameraState} from './orbitCameras'
import type {Point} from './orbit'

export function useOrbitCameras(online:Ref<boolean>,center:Ref<Point>,zoom:Ref<number>,
  seek:(t:number)=>void,live:()=>void,fly:(p:Point,h:number)=>void,isLive:Ref<boolean>,now:Ref<number>){
  const enabled=ref(false),panel=ref(false),filter=ref(''),status=ref('')
  const all=shallowRef<RoadCamera[]>([]),opened=shallowRef<RoadCamera[]>([])
  const expanded=ref(''),limit=ref(50)
  const states=ref<Record<string,{state:CameraState,time:number,temperature?:number}>>({})
  let job:AbortController|undefined,pending:Promise<void>|undefined
  const matching=computed(()=>{
    const q=cameraQuery(filter.value)
    return q?all.value.filter(c=>cameraQuery(c.name+' '+c.id+' '+c.views.join(' ')).includes(q)):all.value
  })
  const orderCenter=ref<Point>(center.value)
  let timer=0
  watch(center,p=>{clearTimeout(timer);timer=window.setTimeout(()=>orderCenter.value=p,350)})
  const ordered=computed(()=>matching.value.map(c=>({c,d:geoDistance(orderCenter.value,c.point)}))
    .sort((a,b)=>a.d-b.d).map(row=>row.c))
  const budget=computed(()=>zoom.value>=2100?20:zoom.value>=170?12:0)
  const views=computed(()=>matching.value.reduce((n,c)=>n+c.views.length,0))
  function load(){
    if(pending)return pending
    if(!online.value||!enabled.value)return Promise.resolve()
    const current=job=new AbortController()
    status.value='Загрузка каталога…'
    pending=camerasAPI('',current.signal).then(r=>r.json()).then(data=>{
      if(!current.signal.aborted){
        all.value=data.rows
        status.value=all.value.length?'':'Нет активных станций'
      }
    }).catch(()=>{if(!current.signal.aborted)status.value='Каталог Fintraffic недоступен.'})
      .finally(()=>{if(job===current)pending=undefined})
    return pending
  }
  function reset(){
    job?.abort()
    pending=undefined
    panel.value=enabled.value=false
    opened.value=all.value=[]
    expanded.value=filter.value=status.value=''
    states.value={}
  }
  function open(items:RoadCamera[]){
    expanded.value=''
    opened.value=items.slice(0,4)
    for(const id of Object.keys(states.value)){
      if(!opened.value.some(c=>c.id===id))delete states.value[id]
    }
  }
  function pick(c:RoadCamera,multi=false){
    if(multi&&opened.value.some(s=>s.id===c.id))return remove(c)
    if(multi&&opened.value.length>=4)return
    open(multi?[...opened.value,c]:[c])
    if(!multi)fly(c.point,6500)
  }
  function remove(c:RoadCamera){
    open(opened.value.filter(v=>v.id!==c.id))
  }
  function grid(){
    open(ordered.value.filter(c=>!c.fault).slice(0,4))
  }
  function enter(){
    if(!online.value)return
    panel.value=enabled.value=true
    if(!all.value.length)void load()
  }
  watch(filter,()=>limit.value=50)
  watch(online,on=>{if(!on)reset()})
  watch(enabled,on=>{if(!on)reset()})
  function escape(e:KeyboardEvent){
    if(e.key==='Escape'&&expanded.value){
      e.stopImmediatePropagation()
      expanded.value=''
    }
  }
  window.addEventListener('keydown',escape,true)
  onUnmounted(()=>{clearTimeout(timer);reset();window.removeEventListener('keydown',escape,true)})
  async function command(action:CameraAction,signal:AbortSignal){
    if(action.mode==='close'){reset();return 'Закрыл камеры, сэр.'}
    if(!online.value)return 'Включите сеть в Орбите для доступа к публичным камерам.'
    if(action.mode==='expand'){
      const c=opened.value[action.index??0]
      if(!c)return 'Такой камеры в панели нет. Сначала откройте нужный ракурс.'
      expanded.value=c.id
      return 'Развернул камеру, сэр.'
    }
    enter()
    await pending
    signal.throwIfAborted()
    if(!enabled.value||!all.value.length)return 'Каталог камер сейчас недоступен.'
    if(action.mode==='list'||action.term)filter.value=action.term||''
    if(!ordered.value.length)return 'В каталоге Fintraffic для этого места камер не найдено.'
    if(action.mode==='list'||action.mode==='grid'){
      live()
      const c=ordered.value.find(v=>!v.fault)
      if(!c)return 'Поставщик сообщает о неисправности камер.'
      if(action.mode==='grid')grid()
      else open([c])
      fly(filter.value?c.point:[26,64],filter.value?52000:2100000)
    }else{
      if(!opened.value.length)return 'Сначала выберите камеру на карте.'
      if(action.mode==='past'){
        if(!action.hours||action.hours>24)return 'Архив содержит только последние сутки.'
        seek(Date.now()-action.hours*3600000)
      }else live()
    }
    const lineup=opened.value,instant=isLive.value?null:now.value
    const changed=()=>opened.value!==lineup||(isLive.value?null:now.value)!==instant
    await nextTick()
    const deadline=performance.now()+15000
    while(!changed()&&opened.value.length&&opened.value.some(c=>!states.value[c.id]||states.value[c.id].state==='loading')&&performance.now()<deadline){
      await new Promise(resolve=>setTimeout(resolve,150))
      signal.throwIfAborted()
    }
    if(changed())return ''
    if(lineup.some(c=>states.value[c.id]?.state==='loading'))return 'Снимки ещё загружаются, сэр.'
    if(lineup.some(c=>states.value[c.id]?.state==='stale'))return 'Свежий снимок доступен не для всех камер. Обратите внимание на время кадра.'
    const good=opened.value.filter(c=>['snapshot','archive'].includes(states.value[c.id]?.state))
    if(!good.length)return action.mode==='past'?'В архиве нет доступного кадра за это время.':'Свежий снимок недоступен. Проверьте состояние камеры.'
    const first=states.value[good[0].id]
    const warning=good.length<opened.value.length?' Часть камер недоступна.':''
    if(action.mode==='past')return 'Открыл архивный снимок за '+new Date(first.time).toISOString().slice(11,16)+' по всемирному времени.'+
      (first.temperature!=null?' Температура воздуха по данным ближайшей станции: '+first.temperature+' градусов.':'')+warning
    if(action.mode==='grid')return 'Панель мультипросмотра открыта. Доступно снимков: '+good.length+'.'+warning
    return (cameraQuery(filter.value)==='helsinki'?'Открыл Хельсинки, сэр. ':'')+'Показываю последний снимок дорожной камеры Финтрафик.'
  }
  return {enabled,panel,filter,status,matching,ordered,views,opened,expanded,states,limit,budget,load,reset,enter,grid,pick,remove,open,command}
}
