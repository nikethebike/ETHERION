// Never show a newer reading or silently substitute a live image in archive mode.
export function previousTime(times:number[],at:number,maxAge=1800000){
  let nearest=0
  for(const time of times)if(time<=at&&at-time<=maxAge&&time>nearest)nearest=time
  return nearest
}
export function temperatureAt(values:[number,number][],stamp:number){
  const time=previousTime(values.map(v=>v[0]),stamp,900000)
  return values.find(v=>v[0]===time)
}
