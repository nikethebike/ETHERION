import type {Target} from './orbit'
import type {Viewer,Billboard} from 'cesium'
declare const Cesium:typeof import('cesium')

export function trafficHistory(){
  const frames:{time:number,items:Target[]}[]=[]
  let total=0
  return {
    add(items:Target[]){
      if(!items.length&&!frames.length)return
      const time=Date.now()
      if(time-(frames.at(-1)?.time||0)<10000)return
      frames.push({time,items});total+=items.length
      while(frames.length>1&&(total>85000||time-frames[0].time>1800000)){
        total-=frames.shift()!.items.length
      }
    },
    at(time:number,maxAge:number){
      const f=[...frames].reverse().find(f=>f.time<=time)
      return f&&time-f.time<maxAge?f.items:[]
    },
    reset(){frames.length=0;total=0}
  }
}
function glyph(plane:boolean){
  const c=document.createElement('canvas')
  c.width=c.height=64
  const ctx=c.getContext('2d')!
  const shape=new Path2D(plane?
    'M32 2 Q36 3 36 13 L36 23 L61 38 L61 44 L36 36 L35 51 L44 58 L44 62 L32 59 L20 62 L20 58 L29 51 L28 36 L3 44 L3 38 L28 23 L28 13 Q28 3 32 2':
    'M32 2 L48 24 L48 57 L32 53 L16 57 L16 24 Z')
  ctx.strokeStyle='#08111e';ctx.lineWidth=5;ctx.stroke(shape)
  ctx.fillStyle=plane?'#89ebff':'#58adff';ctx.fill(shape)
  return c.toDataURL()
}

export function trafficMarkers(v:Viewer){
  const collection=v.scene.primitives.add(new Cesium.BillboardCollection({scene:v.scene}))
  const icons={air:glyph(true),ships:glyph(false)}
  const markers=new Map<string,Billboard>()
  const previous=new Map<string,Target>()
  function sync(items:Target[],selected:string){
    const keep=new Set<string>()
    for(const t of items){
      if((t.layer!=='air'&&t.layer!=='ships')||t.id===selected)continue
      keep.add(t.id)
      if(previous.get(t.id)===t)continue
      previous.set(t.id,t)
      const position=Cesium.Cartesian3.fromDegrees(...t.point,t.elevation||8)
      const b=markers.get(t.id)??collection.add({id:t.id,position,image:icons[t.layer],width:23,height:23,
          alignedAxis:Cesium.Cartesian3.UNIT_Z,
          scaleByDistance:new Cesium.NearFarScalar(100000,.98,8500000,.52)})
      markers.set(t.id,b)
      b.position=position
      b.rotation=-Cesium.Math.toRadians(t.heading||0)
    }
    for(const [id,b] of markers)if(!keep.has(id)){
      collection.remove(b);markers.delete(id);previous.delete(id)
    }
  }
  return {sync,collection}
}
