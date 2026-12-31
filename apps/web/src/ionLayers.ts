import type {Target} from './orbit'
import type {Viewer} from 'cesium'
declare const Cesium:typeof import('cesium')

export const imageryAssets=[
  [0,'Esri · стандартная'],[3830182,'Google · спутник'],[3830183,'Google · спутник с подписями'],
  [3830184,'Google · дороги'],[3830185,'Google · слой подписей'],[3830186,'Google · рельеф и изолинии'],
  [2,'Bing · спутник'],[3,'Bing · спутник с подписями'],[4,'Bing · дороги']
] as const
export const models=[[0,'Выключены'],[2275207,'Google · фотореалистичные 3D Tiles'],
  [96188,'Cesium OSM Buildings'],[2521176,'Cesium OSM Buildings · CWB']] as const
export type IonSettings={image:number,model:number,terrain:boolean}
export function usesGoogle(s:IonSettings){return s.image>=3830182||s.model===2275207}

let pending:Promise<string>|undefined
export function ionToken(){
  if(!pending)pending=fetch('/api/orbit/ion-config',{headers:{'X-Etherion':'web'},cache:'no-store'})
    .then(async r=>{
      if(!r.ok)throw Error('ion')
      const {token}=await r.json()
      if(!token)throw Error('token')
      return token as string
    }).finally(()=>{pending=undefined})
  return pending
}
export async function ionImagery(id:number,accessToken:string){
  if(id<2||id>4)return Cesium.IonImageryProvider.fromAssetId(id,{accessToken})
  // Bing otherwise chooses HTTP for tiles when the local app runs on loopback.
  const response=await fetch('https://api.cesium.com/v1/assets/'+id+'/endpoint',{
    headers:{Authorization:'Bearer '+accessToken},redirect:'error'
  })
  if(!response.ok)throw Error('Bing endpoint')
  const {externalType,options}=await response.json()
  if(externalType!=='BING'||new URL(options.url).origin!=='https://dev.virtualearth.net')throw Error('Bing provider')
  return Cesium.BingMapsImageryProvider.fromUrl(options.url,{...options,tileProtocol:'https'})
}
export async function resource(id:number){
  return Cesium.IonResource.fromAssetId(id,{accessToken:await ionToken()})
}
export async function googlePlaces(v:Viewer,text:string):Promise<Target[]>{
  const accessToken=await ionToken()
  if(v.isDestroyed())return []
  const service=new Cesium.IonGeocoderService({scene:v.scene,accessToken,geocodeProviderType:Cesium.IonGeocodeProviderType.GOOGLE})
  const matches=await service.geocode(text)
  if(v.isDestroyed())return []
  return matches.map(({displayName,destination})=>{
    const p=destination instanceof Cesium.Rectangle?Cesium.Rectangle.center(destination):Cesium.Cartographic.fromCartesian(destination)
    return {name:displayName,id:'google-'+displayName,point:[Cesium.Math.toDegrees(p.longitude),Cesium.Math.toDegrees(p.latitude)],
      layer:'city',description:'Google Maps · Cesium ion'}
  })
}
