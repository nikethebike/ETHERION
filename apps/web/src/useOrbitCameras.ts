import {computed,ref,shallowRef,watch,onUnmounted,nextTick,type Ref} from 'vue'
import {geoDistance} from 'd3-geo'
import {providers,type Provider,cameraQuery,camerasAPI,type CameraAction,type RoadCamera,type CameraState} from './orbitCameras'
import type {Point} from './orbit'

export function useOrbitCameras(online:Ref<boolean>,center:Ref<Point>,zoom:Ref<number>,
  seek:(t:number)=>void,live:()=>void,fly:(p:Point,h:number)=>void,isLive:Ref<boolean>,now:Ref<number>){
  const provider=ref<Provider>('fintraffic'),hls=ref(false)
  const source=computed(()=>providers[provider.value])
  const projected=ref(false)
  type Media=HTMLImageElement|HTMLVideoElement
  const frames=shallowRef<Record<string,Media|undefined>>({})
  const media=computed(()=>frames.value[opened.value[0]?.id])
  function setMedia(id:string,frame?:Media){
    frames.value={...frames.value,[id]:frame}
  }
  const defaults=(heading=0)=>({heading,tilt:41,height:38,fov:62,opacity:85})
  const calibration=ref(defaults())
  const saved=new Map<string,ReturnType<typeof defaults>>()
  const previewPreset=ref('')
  const presets=new Map<string,string>()
  function calibrate(c:RoadCamera,preset:string){
    presets.set(c.id,preset)
    if(opened.value[0]?.id!==c.id)return
    previewPreset.value=preset
    const config=saved.get(preset)??defaults(c.heading??0)
    saved.set(preset,config)
    calibration.value=config
  }
  function project(){
    if(opened.value.length!==1)return
    projected.value=!projected.value
    if(projected.value){
      const c=opened.value[0]
      expanded.value=''
      fly(c.point,500)
    }
  }
  function change(name:Provider,move=true){
    if(provider.value!==name){
      job?.abort()
      pending=undefined
      all.value=[]
      provider.value=name
      status.value=''
    }
    open([])
    filter.value=''
    hls.value=false
    enter()
    if(move)fly(source.value.point,source.value.height)
  }
  const enabled=ref(false),panel=ref(false),filter=ref(''),status=ref('')
  const all=shallowRef<RoadCamera[]>([]),opened=shallowRef<RoadCamera[]>([])
  const expanded=ref(''),limit=ref(50)
  const states=ref<Record<string,{state:CameraState,time:number,temperature?:number}>>({})
  let job:AbortController|undefined,pending:Promise<void>|undefined
  const matching=computed(()=>{
    const q=cameraQuery(filter.value)
    const list=hls.value?all.value.filter(c=>c.type==='hls'):all.value
    return q?list.filter(c=>cameraQuery(c.name+' '+c.id+' '+c.views.join(' ')).includes(q)):list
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
    pending=camerasAPI('?provider='+provider.value,current.signal).then(r=>r.json()).then(data=>{
      if(!current.signal.aborted){
        all.value=data.rows
        status.value=all.value.length?'':'Нет активных станций'
      }
    }).catch(()=>{if(!current.signal.aborted)status.value='Каталог '+source.value.name+' недоступен.'})
      .finally(()=>{if(job===current)pending=undefined})
    return pending
  }
  function reset(){
    job?.abort()
    pending=undefined
    panel.value=enabled.value=false
    open([])
    all.value=[]
    hls.value=false
    expanded.value=filter.value=status.value=''
    states.value={}
  }
  function open(items:RoadCamera[]){
    expanded.value=''
    projected.value=false
    opened.value=items.slice(0,4)
    frames.value=Object.fromEntries(opened.value.map(c=>[c.id,frames.value[c.id]]))
    for(const id of presets.keys())if(!opened.value.some(c=>c.id===id))presets.delete(id)
    if(items[0])calibrate(items[0],presets.get(items[0].id)??items[0].views[0])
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
  watch([filter,hls],()=>limit.value=50)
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
    if(action.mode==='project'){
      if(opened.value.length!==1)return 'Для проекции выберите одну камеру.'
      if(!projected.value)project()
      return 'Включил приблизительную проекцию. Направление можно уточнить в панели.'
    }
    if(action.mode==='expand'){
      const c=opened.value[action.index??0]
      if(!c)return 'Такой камеры в панели нет. Сначала откройте нужный ракурс.'
      expanded.value=c.id
      return 'Развернул камеру, сэр.'
    }
    if(action.provider&&action.provider!==provider.value)change(action.provider,false)
    else enter()
    if(action.hls&&provider.value!=='vegvesen')return 'Для этого каталога доступны только фотографии. Прямые эфиры есть в Норвегии.'
    if(action.mode==='list'||action.hls)hls.value=!!action.hls
    await pending
    signal.throwIfAborted()
    if(!enabled.value||!all.value.length)return 'Каталог камер сейчас недоступен.'
    if(action.mode==='list'||action.term)filter.value=action.term||''
    if(!ordered.value.length)return 'В выбранном каталоге для этого места камер не найдено.'
    if(action.mode==='list'||action.mode==='grid'){
      live()
      const c=ordered.value.find(v=>!v.fault)
      if(!c)return 'Поставщик сообщает о неисправности камер.'
      if(action.mode==='grid')grid()
      else open([c])
      fly(filter.value||hls.value?c.point:source.value.point,filter.value||hls.value?52000:source.value.height)
    }else{
      if(!opened.value.length)return 'Сначала выберите камеру на карте.'
      if(action.mode==='past'){
        if(provider.value!=='fintraffic')return 'Для этого источника нет архива. Архив доступен у камер Финляндии.'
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
    const good=opened.value.filter(c=>['snapshot','archive','live'].includes(states.value[c.id]?.state))
    if(lineup.some(c=>states.value[c.id]?.state==='fallback'))return 'Прямая трансляция прервалась. Показываю резервный снимок.'
    if(!good.length&&lineup.some(c=>states.value[c.id]?.state==='unknown'))return 'Показываю снимок. Время съёмки неизвестно.'
    if(!good.length)return action.mode==='past'?'В архиве нет доступного кадра за это время.':'Свежий снимок недоступен. Проверьте состояние камеры.'
    const first=states.value[good[0].id]
    const warning=good.length<opened.value.length?' Часть камер недоступна.':''
    if(action.mode==='past')return 'Открыл архивный снимок за '+new Date(first.time).toISOString().slice(11,16)+' по всемирному времени.'+
      (first.temperature!=null?' Температура воздуха по данным ближайшей станции: '+first.temperature+' градусов.':'')+warning
    if(action.mode==='grid')return 'Панель мультипросмотра открыта. Доступно камер: '+good.length+'.'+warning
    if(first.state==='live')return 'Открыл прямую трансляцию из Норвегии, сэр.'
    if(provider.value!=='fintraffic')return 'Показываю последний доступный снимок дорожной камеры.'
    return (cameraQuery(filter.value)==='helsinki'?'Открыл Хельсинки, сэр. ':'')+'Показываю последний снимок дорожной камеры Финтрафик.'
  }
  return {provider,source,change,hls,previewPreset,projected,project,media,setMedia,calibration,calibrate,enabled,panel,filter,status,matching,ordered,views,opened,expanded,states,limit,budget,load,reset,enter,grid,pick,remove,open,command}
}
