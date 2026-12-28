import {json2satrec,propagate,eciToEcf,gstime,type SatRec} from 'satellite.js'
type Row=Parameters<typeof json2satrec>[0]
let satellites:SatRec[]=[]
self.onmessage=async({data}:{data:{load:boolean,time:number}})=>{
  try{
    if(data.load){
      const response=await fetch('/api/orbit/starlink',{headers:{'X-Etherion':'web'}})
      if(!response.ok)throw Error()
      const rows:Row[]=(await response.json()).rows
      const valid:Row[]=[]
      satellites=[]
      for(const row of rows){
        if(!/^STARLINK-\d+(?: \[DTC\])?$/.test(row.OBJECT_NAME))continue
        try{
          const sat=json2satrec(row)
          if(sat.error)continue
          satellites.push(sat)
          valid.push(row)
        }catch{continue}
      }
      if(!valid.length)throw Error()
      self.postMessage({rows:valid})
    }
    const date=new Date(data.time),angle=gstime(date)
    const points=new Float64Array(satellites.length*3)
    satellites.forEach((sat,i)=>{
      const state=propagate(sat,date)
      if(!state?.position)return
      const {x,y,z}=eciToEcf(state.position,angle)
      if(!Number.isFinite(x+y+z))return
      points[i*3]=x*1000
      points[i*3+1]=y*1000
      points[i*3+2]=z*1000
    })
    self.postMessage({points,time:data.time},{transfer:[points.buffer]})
  }catch{self.postMessage({error:true})}
}
