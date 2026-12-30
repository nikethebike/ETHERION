import {computed,reactive,ref,shallowRef,watch,type Ref} from 'vue'
import type {Point} from './orbit'
import type {Place} from './orbitWorld'

type Observation={
  name:string,region:string,point:Point|null,location:string,label:string,
  predicted:boolean,ice:boolean,fact:string,forecast:string
}
type Report={source:string,date?:string,url:string,error?:boolean,rows:Observation[]}
type Bulletin={fetched:string,reports:Report[]}

export function useHydro(active:Ref<boolean>){
  const bulletin=shallowRef<Bulletin>(),status=ref(''),iceOnly=ref(false)
  watch(active,(on,_,cleanup)=>{
    bulletin.value=undefined
    status.value=''
    if(!on)return
    const controller=new AbortController(),signal=controller.signal
    let timer=0
    async function refresh(){
      status.value='Загружаю сводки…'
      try{
        const res=await fetch('/api/orbit/hydro',{signal,headers:{'X-Etherion':'web'}})
        if(!res.ok)throw Error()
        const data:Bulletin=await res.json()
        if(signal.aborted)return
        bulletin.value=data
        status.value='Проверено '+data.fetched.slice(0,16).replace('T',' ')+' UTC'
      }catch{
        if(signal.aborted)return
        bulletin.value=undefined
        status.value='Не удалось загрузить сводки'
      }
      timer=window.setTimeout(refresh,bulletin.value&&!bulletin.value.reports.some(r=>r.error)?1805000:305000)
    }
    void refresh()
    cleanup(()=>{controller.abort();clearTimeout(timer)})
  })
  const results=computed(()=>{
    const pins:Place[]=[],unmapped:{name:string,source:string,url:string,text:string}[]=[]
    for(const report of bulletin.value?.reports||[]){
      for(const row of report.rows){
        if(iceOnly.value&&!row.ice)continue
        const lines=[row.region,report.date?'Сводка · '+report.date:'Дата выпуска не указана',
          row.fact?'Наблюдение · '+row.fact:'',row.forecast?'Прогноз · '+row.forecast:''].filter(Boolean)
        if(!row.point){
          unmapped.push({name:row.name,source:report.source,url:report.url,text:lines.join(' · ')})
          continue
        }
        pins.push({kind:'hydro',id:[report.source,row.name,row.label,row.point].join('/'),
          point:row.point,name:row.name,label:(row.predicted?'Прогноз · ':'')+row.label,
          lines:[...lines,row.location],source:report.source,url:report.url,
          color:row.predicted?'#ffbf6a':row.ice?'#c6ebff':'#54baff'})
      }
    }
    return {pins,unmapped}
  })
  return reactive({bulletin,status,iceOnly,results})
}
