import {onUnmounted,ref,shallowRef,watch,type Ref} from 'vue'
import {json2satrec,geodeticToEcf,degreesToRadians} from 'satellite.js'
import {locate,type Target} from './orbit'

export interface StarFrame {points:Float64Array,items:Target[],time:number}
type Row=Parameters<typeof json2satrec>[0]
export function useStarlink(now:Ref<number>,online:Ref<boolean>){
  let worker:Worker|undefined,loading:Promise<boolean>|undefined,finish:((ok:boolean)=>void)|undefined
  let rows:Row[]=[],items:Target[]=[],busy=false,loaded=0
  const frame=shallowRef<StarFrame>()
  const enabled=ref(false),status=ref('')
  const byId=new Map<string,number>()
  function reset(){
    worker?.terminate()
    worker=undefined
    loading=undefined
    finish?.(false)
    finish=undefined
    busy=false
    loaded=0
    frame.value=undefined
    items=[]
    rows=[]
    byId.clear()
    status.value=''
  }
  function load(){
    if(!online.value)return Promise.resolve(false)
    if(loading)return loading
    if(frame.value&&Date.now()-loaded<7200000)return Promise.resolve(true)
    reset()
    worker=new Worker(new URL('./starlink.worker.ts',import.meta.url),{type:'module'})
    status.value='Загрузка…'
    loading=new Promise(resolve=>finish=resolve)
    const fail=()=>{reset();status.value='Каталог недоступен'}
    worker.onerror=fail
    worker.onmessage=({data})=>{
      if(data.error)return fail()
      if(data.rows){
        rows=data.rows
        items=rows.map((r,i)=>{
          const id='l'+r.NORAD_CAT_ID
          byId.set(id,i)
          return {id,name:r.OBJECT_NAME,layer:'space',family:'SpaceX · Starlink',point:[0,0]}
        })
        loaded=Date.now()
        return
      }
      frame.value={points:data.points,time:data.time,items}
      status.value=''
      busy=false
      finish?.(true)
      finish=loading=undefined
    }
    busy=true
    worker.postMessage({load:true,time:now.value})
    return loading
  }
  function target(id:string,time=now.value){
    const i=byId.get(id)
    if(i===undefined)return
    const t=items[i],r=rows[i]
    if(!t.sat){
      t.sat=json2satrec(r)
      t.identity={NORAD:String(r.NORAD_CAT_ID),COSPAR:r.OBJECT_ID}
      t.metadata={'Категория':'Спутниковый интернет','Оператор':'SpaceX','Орбита':'Низкая околоземная'}
      t.sources=[{name:'CelesTrak · Starlink',url:'https://celestrak.org/satcat/table-satcat.php?CATNR='+r.NORAD_CAT_ID}]
    }
    const pos=locate(t.sat,time)
    return pos?{...t,...pos}:undefined
  }
  function nearby(city:Target){
    const f=frame.value
    if(!f)return []
    const longitude=degreesToRadians(city.point[0]),latitude=degreesToRadians(city.point[1])
    const site=geodeticToEcf({longitude,latitude,height:0})
    const x=Math.cos(latitude)*Math.cos(longitude),y=Math.cos(latitude)*Math.sin(longitude),z=Math.sin(latitude)
    const cutoff=(site.x*x+site.y*y+site.z*z)*1000-140000
    // Include a margin for motion between worker samples. Exact angles are evaluated separately.
    const result:Target[]=[]
    for(let i=0;i<f.points.length;i+=3){
      if(f.points[i]*x+f.points[i+1]*y+f.points[i+2]*z<cutoff)continue
      const t=target(f.items[i/3].id,f.time)
      if(t)result.push(t)
    }
    return result
  }
  watch(enabled,on=>{if(on)void load()})
  watch(online,on=>{if(!on){enabled.value=false;reset()}})
  function tick(active:boolean){
    if(!active||document.hidden||busy||!frame.value)return
    if(Date.now()-loaded>=7200000){void load();return}
    if(Math.abs(now.value-frame.value.time)<10000)return
    busy=true
    worker?.postMessage({time:now.value})
  }
  onUnmounted(reset)
  return {frame,enabled,status,load,target,nearby,tick}
}
