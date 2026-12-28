import type {Cesium3DTileset,Viewer} from 'cesium'
import type {Point,Target} from './orbit'
declare const Cesium:typeof import('cesium')

export interface Weather {
  latitude:number,longitude:number,
  current:{cloud_cover:number,precipitation:number,wind_speed_10m:number,wind_direction_10m:number,temperature_2m:number,time:string}
}
export interface Front {
  properties:{feat:string,popupconte:string}
  geometry:{type:'LineString',coordinates:Point[]}|{type:'MultiLineString',coordinates:Point[][]}
}
export async function rows<T>(path:string,signal:AbortSignal):Promise<T[]> {
  const response=await fetch('/api/orbit/'+path,{headers:{'X-Etherion':'web'},signal})
  if(!response.ok) throw Error()
  return (await response.json()).rows
}
export async function findPlaces(name:string,signal:AbortSignal,mode:'auto'|'local'|'online'='auto'):Promise<Target[]> {
  type Place={id:number,name:string,admin1?:string,country:string,latitude:number,longitude:number,elevation?:number,exact?:boolean}
  const q='?q='+encodeURIComponent(name)
  let cities=mode==='online'?[]:await rows<Place>('places'+q,signal)
  if(mode==='auto')cities=cities.filter(c=>c.exact)
  const local=cities.length>0
  if(!local&&mode!=='local')cities=await rows<Place>('cities'+q,signal)
  return cities.map(c=>({id:'city-'+c.id,layer:'city',point:[c.longitude,c.latitude],elevation:c.elevation,
    name:[...new Set([c.name,c.admin1,c.country].filter(Boolean))].join(' · '),description:local?'GeoNames · локальный справочник':'Open-Meteo · GeoNames'}))
}

export function atlasLayers(v:Viewer,report:(s:string)=>void) {
  const C=Cesium.Cartesian3
  const meteo=new Cesium.CustomDataSource('Open-Meteo')
  const lines=new Cesium.CustomDataSource('NOAA')
  void v.dataSources.add(meteo)
  void v.dataSources.add(lines)
  function weather(grid:Weather[]) {
    meteo.entities.removeAll()
    for(const row of grid) {
      const w=row.current
      const angle=(w.wind_direction_10m+180)*Math.PI/180
      const label=String.fromCodePoint([8593,8599,8594,8600,8595,8601,8592,8598][Math.round(angle*4/Math.PI)%8])
      const wet=w.precipitation>0
      const {longitude:x,latitude:y}=row
      meteo.entities.add({
        position:C.fromDegrees(x,y,2500),
        rectangle:{coordinates:Cesium.Rectangle.fromDegrees(x-1,Math.max(-90,y-.5),x+1,Math.min(90,y+.5)),
          height:1700,material:wet?Cesium.Color.DEEPSKYBLUE.withAlpha(Math.min(.78,.32+w.precipitation*.16)):
          Cesium.Color.WHITE.withAlpha(.003*w.cloud_cover)},
        label:{text:label+' '+w.wind_speed_10m+' м/с\n'+w.cloud_cover+'% · '+w.precipitation+' мм',
          font:'bold 12px sans-serif',showBackground:true,disableDepthTestDistance:3500000,
          fillColor:wet?Cesium.Color.AQUA:Cesium.Color.WHITE,
          distanceDisplayCondition:new Cesium.DistanceDisplayCondition(0,2000000)}
      })
    }
    v.scene.requestRender()
  }
  function fronts(features:Front[]) {
    lines.entities.removeAll()
    for(const f of features) {
      const name=f.properties.feat
      if(!/front/i.test(name))continue
      const paths=f.geometry.type==='LineString'?[f.geometry.coordinates]:f.geometry.coordinates
      for(const path of paths) {
        const color=/cold/i.test(name)?'#429aff':/warm/i.test(name)?'#ff614a':/occluded/i.test(name)?'#da81ff':'#f3c664'
        lines.entities.add({polyline:{positions:path.map(([x,y])=>C.fromDegrees(x,y,11000)),width:4,
          material:Cesium.Color.fromCssColorString(color)}})
      }
    }
    v.scene.requestRender()
  }

  let tiles:Cesium3DTileset|undefined
  let generation=0
  let visibleContent=false
  let started=0
  function reset(){
    generation++
    visibleContent=false
    started=0
    if(tiles)v.scene.primitives.remove(tiles)
    tiles=undefined
    v.scene.requestRender()
  }
  async function google(key:string){
    reset()
    if(!key)return report('')
    const id=generation
    report('Загрузка Google Maps…')
    try {
      const set=await Cesium.createGooglePhotorealistic3DTileset({key,onlyUsingWithGoogleGeocoder:true},{
        showCreditsOnScreen:true,maximumScreenSpaceError:12,cacheBytes:160*1024*1024,
        maximumCacheOverflowBytes:64*1024*1024
      })
      if(id!==generation||v.isDestroyed()) {set.destroy();return}
      set.show=false
      tiles=v.scene.primitives.add(set)
      set.tileVisible.addEventListener(()=>{
        if(id===generation&&!visibleContent){
          visibleContent=true
          report('Google Maps · 3D')
          v.scene.requestRender()
        }
      })
      set.tileFailed.addEventListener(()=>{
        if(id!==generation)return
        report('Google Maps · сбой загрузки плиток')
        v.scene.requestRender()
      })
      v.scene.requestRender()
    } catch {if(id===generation) report('Нет доступа к Google 3D. Проверьте ключ и Map Tiles API.')}
  }
  function visibility(earth:boolean) {
    meteo.show=lines.show=earth
    const active=!!tiles && earth && v.camera.positionCartographic.height<85000
    if(tiles && tiles.show!==active){
      tiles.show=active
      visibleContent=false
      started=performance.now()
    }
    if(active&&!visibleContent&&performance.now()-started>20000){
      reset()
      report('Google 3D не загрузился. Отключите слой и подключите заново.')
    }
    return active&&visibleContent
  }
  return {google,visibility,weather,fronts,reset}
}
