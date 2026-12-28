export type Brief = {
  orbit?:import('./orbitRegistry').OrbitObject
  narration?:string[]
  subject:string
  timestamp:string
  photo?:{src:string, author:string, license:string, licenseUrl:string, source:string}|null
  wiki?:{title:string, facts:string[], url:string}|null
  news?:{publisher:string, date:string, title:string, url:string}[]|null
  complete:boolean
  failed:string[]
}

export function link(url:string) {
  return /^https:\/\/(ru\.wikipedia\.org\/wiki\/|news\.google\.com\/rss\/articles\/)/.test(url) ? url : undefined
}

export function summary(data:Brief) {
  if(data.orbit&&data.narration)return data.narration
  if(data.wiki) return data.wiki.facts
  if(data.news?.length) {
    const item=data.news[0]
    return ['Справку найти не удалось.', 'Заголовок издания '+item.publisher+'. '+item.title]
  }
  return ['Не удалось найти справку. Проверьте подключение или уточните запрос.']
}

export async function readBrief(response:Response, update:(brief:Brief)=>void) {
  const reader=response.body!.pipeThrough(new TextDecoderStream()).getReader()
  let buffer=''
  let data:Brief|undefined
  while(true) {
    const {value,done}=await reader.read()
    if(done) break
    buffer+=value
    const lines=buffer.split('\n')
    buffer=lines.pop()!
    for(const line of lines) {
      if(!line) continue
      const e=JSON.parse(line)
      if(e.stage==='search') data={subject:e.subject,timestamp:e.timestamp,complete:false,failed:[]}
      if(!data) throw Error('Ошибка формата проекции.')
      if(e.stage==='wiki') data.wiki=e.data
      if(e.stage==='photo') data.photo=e.data
      if(e.stage==='news') data.news=e.data
      if(e.failed) data.failed.push(e.stage)
      if(e.stage==='complete') data.complete=true
      update({...data})
    }
  }
  if(!data?.complete) throw Error('Поиск прерван. Повторите запрос.')
  return data
}
