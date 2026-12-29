import {VectorTile,type VectorTileFeature} from '@mapbox/vector-tile'
import {PbfReader} from 'pbf'
import type {TileJob} from './orbitMaps'

// OpenFreeMap ends at z14. Reuse the parent when zooming down to individual houses.
const cache=new Map<string,Promise<VectorTile>>()
async function source(url:string){
  const response=await fetch(url,{signal:AbortSignal.timeout(15000)})
  if(response.status===204)return new VectorTile(new PbfReader(new Uint8Array()))
  if(!response.ok)throw Error('Tile '+response.status)
  return new VectorTile(new PbfReader(new Uint8Array(await response.arrayBuffer())))
}
async function render({x,y,z,mode,language,url}:TileJob){
  const size=512,level=Math.min(14,z),scale=2**(z-level)
  const key=url.replace('{z}',String(level)).replace('{x}',String(Math.floor(x/scale))).replace('{y}',String(Math.floor(y/scale)))
  if(!cache.has(key)){
    if(cache.size>=20)cache.delete(cache.keys().next().value!)
    cache.set(key,source(key).catch(e=>{cache.delete(key);throw e}))
  }
  const tile=await cache.get(key)!
  const ctx=new OffscreenCanvas(size,size).getContext('2d')!
  const base=mode==='map'
  const ox=(x%scale)*size,oy=(y%scale)*size
  function visit(name:string,draw:(f:VectorTileFeature,k:number)=>void){
    const layer=tile.layers[name]
    if(!layer)return
    const k=size*scale/layer.extent
    for(let i=0;i<layer.length;i++){
      const feature=layer.feature(i)
      if(scale>1){
        const [left,top,right,bottom]=feature.bbox()
        if(right*k<ox||bottom*k<oy||left*k>=ox+size||top*k>=oy+size)continue
      }
      draw(feature,k)
    }
  }
  function path(f:VectorTileFeature,k:number,color:string,width=0){
    ctx.beginPath()
    for(const ring of f.loadGeometry()){
      for(let i=0;i<ring.length;i++){
        const a=ring[i].x*k-ox,b=ring[i].y*k-oy
        if(i)ctx.lineTo(a,b)
        else ctx.moveTo(a,b)
      }
    }
    if(width){
      ctx.strokeStyle=color
      ctx.lineWidth=width
      ctx.stroke()
    }else{
      ctx.fillStyle=color
      ctx.fill('evenodd')
    }
  }
  if(base){
    ctx.fillStyle='#283338'
    ctx.fillRect(0,0,size,size)
    visit('landcover',(f,k)=>path(f,k,f.properties.class==='ice'?'#79939d':'#25443d'))
    visit('landuse',(f,k)=>path(f,k,f.properties.class==='residential'?'#393e44':'#33413e'))
    visit('water',(f,k)=>path(f,k,'#0b2132'))
    visit('waterway',(f,k)=>path(f,k,'#146187',z>=13?3:1.5))
    if(z>=14)visit('building',(f,k)=>path(f,k,'#53595e'))
  }
  visit('transportation',(f,k)=>{
    const road=String(f.properties.class)
    const major=/^(motorway|trunk|primary|secondary)$/.test(road)
    if(f.type!==2||(!major&&z<11)||(!base&&z<7))return
    const width=Math.max(1,z-11)*(major?1.5:.72)
    path(f,k,major?'#e7bd72':base?'#78848b':'#ffffff65',base?width:Math.min(width,2))
  })
  visit('boundary',(f,k)=>{
    const p=f.properties,n=Number(p.admin_level),disputed=Number(p.disputed)===1
    if(Number(p.maritime)||(!disputed&&n>(z<5?2:z<9?4:8)))return
    ctx.setLineDash(disputed?[9,5]:n>2?[4,4]:[])
    path(f,k,disputed?'#ff835f':n<=2?'#f4f4ff':'#b8afff',disputed?3:n<=2?1.8:1)
  })
  ctx.setLineDash([])
  ctx.textAlign='center'
  ctx.textBaseline='middle'
  ctx.lineJoin='round'
  ctx.strokeStyle='#09131e'
  ctx.lineWidth=3.5
  const boxes:number[][]=[]
  const seen=new Set<string>()
  function label(name:string,font:number,color:string){
    visit(name,(f,k)=>{
      const p=f.properties,kind=String(p.class)
      if(name==='place'){
        const min:Record<string,number>={continent:0,country:1,state:4,province:4,city:3,town:7,village:9}
        if(z<(min[kind]??11)||kind==='continent'&&z>2||kind==='country'&&z>6)return
        if(kind==='city'&&z<6&&Number(p.rank)>z-1)return
      }
      if(name==='poi'&&z<16&&!/attraction|monument|museum|castle|historic|viewpoint/.test(kind))return
      const local=String(p.name||p.housenumber||p.ref||'')
      const ru=String(p['name:ru']||local)
      const lines=language==='both'&&local&&ru!==local?[ru,local]:[language==='local'?local||ru:ru]
      if(!lines[0]||seen.has(lines[0])&&name!=='housenumber')return
      const points=f.loadGeometry()[0]
      if(!points?.length)return
      const middle=Math.floor(points.length/2)
      const point=points[middle]
      const prev=points.length%2?point:points[middle-1]
      const a=(point.x+prev.x)*k/2-ox,b=(point.y+prev.y)*k/2-oy
      if(a<0||b<0||a>=size||b>=size)return
      const h=font+(kind==='country'?5:kind==='city'?2:kind==='state'?-2:0)
      ctx.font=(name==='place'?'bold ':'')+h+'px Arial, sans-serif'
      const w=Math.min(260,Math.max(...lines.map(s=>ctx.measureText(s).width)))+8
      const height=(h+3)*lines.length
      // Keep every caption intact, including those anchored on a tile edge.
      const cx=Math.max(w/2,Math.min(size-w/2,a)),cy=Math.max(height/2,Math.min(size-height/2,b))
      if(boxes.some(([u,v,r,t])=>2*Math.abs(cx-u)<w+r&&2*Math.abs(cy-v)<height+t))return
      boxes.push([cx,cy,w,height])
      seen.add(lines[0])
      lines.forEach((s,i)=>{
        const dy=cy+(i-(lines.length-1)/2)*(h+3)
        ctx.fillStyle=i?'#d0dbe0':color
        ctx.strokeText(s,cx,dy,252)
        ctx.fillText(s,cx,dy,252)
      })
    })
  }
  label('place',16,'#fff')
  label('water_name',17,'#88dcff')
  if(z>=8)label('waterway',15,'#88dcff')
  if(z>=9)label('mountain_peak',16,'#e1e6d3')
  if(z>=12)label('transportation_name',16,'#fff2d6')
  if(z>=16)label('housenumber',14,'#fff')
  if(z>=13)label('poi',15,'#f9d697')
  return ctx.canvas.transferToImageBitmap()
}
self.onmessage=async({data}:MessageEvent<TileJob>)=>{
  try{
    const image=await render(data)
    self.postMessage({id:data.id,image},{transfer:[image]})
  }catch{self.postMessage({id:data.id})}
}
