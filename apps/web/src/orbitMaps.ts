import type {ImageryTypes, Viewer} from 'cesium'
declare const Cesium:typeof import('cesium')

export const modes={satellite:'Спутник',map:'Карта',hybrid:'Гибрид'}
export const languages={ru:'Русские',local:'Местные',both:'Оба'}
export type Mode=keyof typeof modes
export type Language=keyof typeof languages
export type TileJob={id:number,x:number,y:number,z:number,mode:Mode,language:Language,url:string}

const attribution='<a href="https://openfreemap.org/">OpenFreeMap</a> © <a href="https://openmaptiles.org/">OpenMapTiles</a> Data from <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'

export function mountMap(v:Viewer,mode:Mode,language:Language,imagery:import('cesium').ImageryLayer|undefined,status:(s:string)=>void){
  const abort=new AbortController()
  let worker:Worker|undefined,serial=0
  let layer:import('cesium').ImageryLayer|undefined
  const jobs=new Map<number,{resolve:(image:ImageryTypes)=>void,reject:(e:Error)=>void}>()
  function dispose(){
    abort.abort()
    worker?.terminate()
    if(layer&&!v.isDestroyed())v.imageryLayers.remove(layer)
    layer=undefined
    for(const job of jobs.values())job.reject(new Error('Map closed'))
    jobs.clear()
  }
  function failed(){
    if(abort.signal.aborted)return
    dispose()
    status('Карта недоступна · показан базовый слой')
  }
  async function start(){
    status('Загрузка OpenFreeMap…')
    const response=await fetch('https://tiles.openfreemap.org/planet',{
      signal:AbortSignal.any([abort.signal,AbortSignal.timeout(12000)])
    })
    if(!response.ok)throw Error('TileJSON')
    const url:string=(await response.json()).tiles[0]
    if(abort.signal.aborted)return
    if(!url.startsWith('https://tiles.openfreemap.org/planet/'))throw Error('Tile host')
    worker=new Worker(new URL('./orbitMap.worker.ts',import.meta.url),{type:'module'})
    worker.onerror=failed
    worker.onmessage=({data:{id,image}})=>{
      const job=jobs.get(id)
      if(!job)return
      jobs.delete(id)
      if(!image){
        status('Часть тайлов OSM недоступна')
        job.reject(new Error('OpenFreeMap tile unavailable'))
        return
      }
      // Cesium flips canvas textures on upload, but not raw ImageBitmaps.
      const canvas=document.createElement('canvas')
      canvas.width=canvas.height=512
      canvas.getContext('bitmaprenderer')!.transferFromImageBitmap(image)
      job.resolve(canvas)
      v.scene.requestRender()
    }
    const provider=new Cesium.UrlTemplateImageryProvider({
      url,tileWidth:512,tileHeight:512,maximumLevel:18,enablePickFeatures:false,
      credit:new Cesium.Credit(attribution,true)
    })
    provider.requestImage=(x,y,z)=>{
      if(jobs.size>=4||abort.signal.aborted)return undefined
      const id=++serial
      return new Promise<ImageryTypes>((resolve,reject)=>{
        jobs.set(id,{resolve,reject})
        worker!.postMessage({id,x,y,z,mode,language,url} satisfies TileJob)
      })
    }
    // Keep weather imagery above the labels and satellite photography below.
    const index=imagery?v.imageryLayers.indexOf(imagery):-1
    layer=v.imageryLayers.addImageryProvider(provider,Math.max(1,index+1))
    status('')
    v.scene.requestRender()
  }
  start().catch(failed)
  return dispose
}
