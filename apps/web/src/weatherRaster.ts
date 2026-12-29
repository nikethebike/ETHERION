export const fields={
  temperature:{title:'Температура · 2 м',unit:'°C',min:-40,max:40,colors:['#9263db','#2874db','#50d0eb','#62e6a4','#ffdc56','#fa7738','#d52c52']},
  humidity:{title:'Влажность · 2 м',unit:'%',min:0,max:100,colors:['#c26e26','#f0c779','#96da9b','#2dacc9','#2553b6']},
  pressure:{title:'Давление · уровень моря',unit:'гПа',min:960,max:1050,colors:['#71288d','#4868d7','#72cceb','#d6e1bb','#efa748','#bc3041']},
  rain:{title:'Интенсивность осадков',unit:'мм/ч',min:0,max:12,colors:['#62e3ff','#468cee','#20c684','#f7d342','#fa553a','#cb56ed']}
}
export type Field=keyof typeof fields
export type LightningFrame={satellite:number,time:number,points:[number,number][]}

export function interpolate(a:Float32Array,lon:number,lat:number){
  const x=(lon%360+360)%360,y=Math.max(0,Math.min(180,90-lat))
  const i=Math.floor(x),j=Math.min(179,Math.floor(y)),dx=x-i,dy=y-j
  const p=j*360+i,q=j*360+(i+1)%360
  return (a[p]*(1-dx)+a[q]*dx)*(1-dy)+(a[p+360]*(1-dx)+a[q+360]*dx)*dy
}

export function raster(field:Field,grid:Float32Array){
  const {min,max,colors}=fields[field]
  const canvas=document.createElement('canvas')
  const w=canvas.width=1080,h=canvas.height=540
  const ctx=canvas.getContext('2d')!
  const gradient=ctx.createLinearGradient(0,0,256,0)
  colors.forEach((c,i)=>gradient.addColorStop(i/(colors.length-1),c))
  ctx.fillStyle=gradient
  ctx.fillRect(0,0,256,1)
  const lut=ctx.getImageData(0,0,256,1).data
  const image=ctx.createImageData(w,h),pixels=image.data
  for(let y=0;y<h;y++)for(let x=0;x<w;x++){
    const value=interpolate(grid,(x+.5)/3-180,90-(y+.5)/3)
    const p=(y*w+x)*4
    if(!Number.isFinite(value)||field==='rain'&&value<=0)continue
    const index=Math.max(0,Math.min(255,Math.round((value-min)*255/(max-min))))*4
    pixels[p]=lut[index];pixels[p+1]=lut[index+1];pixels[p+2]=lut[index+2]
    pixels[p+3]=field==='rain'?255*(1-Math.exp(-value*2.6)):255
  }
  ctx.putImageData(image,0,0)
  return new Promise<Blob>((resolve,reject)=>canvas.toBlob(b=>b?resolve(b):reject()))
}
