export type Metric='water'|'green'|'built'
export type ArchiveQuery={aral:boolean,years:number,metric:Metric}
export const metrics={water:'Вода и берег',green:'Растительность',built:'Застройка'}
export const sources={'landsat-c2-l2':'Landsat','sentinel-2-l2a':'Sentinel-2'}
export type Scene={date:string,id:string,clouds:number}
export type Frame={png:string,items:Scene[]}
export type Comparison={coverage:number,images:Frame[],changes:Record<Metric,{png:string,before:number,after:number}>}

export function archiveIntent(phrase:string):ArchiveQuery|undefined{
  const aral=/аральск|арал(?: |$)/.test(phrase)
  if(!/архив (?:спутниковых )?снимков|сравни|изменил|изменял|до и после/.test(phrase)||
    !aral&&!/архив (?:спутниковых )?снимков|центр[ае]? карты|этот участок|эту область|здесь/.test(phrase))return
  const duration=phrase.match(/за (\d+|двадцать|десять|пять) (?:лет|год)/)?.[1]
  const words:Record<string,number>={двадцать:20,десять:10,пять:5}
  return {aral,years:duration?words[duration]??Number(duration):20,
    metric:/лес|растительн/.test(phrase)?'green':/город|застрой/.test(phrase)?'built':'water'}
}

export function dates(frame:Frame,long=false){
  const list=frame.items.map(i=>i.date).sort()
  const format=(s:string)=>new Date(s+'T00:00:00Z').toLocaleDateString('ru-RU',
    {timeZone:'UTC',day:'numeric',month:long?'long':'short',year:'numeric'}).replace(/ г\.$/,'')
  return list[0]===list.at(-1)?format(list[0]):(long?'с ':'')+format(list[0])+(long?' по ':' — ')+format(list.at(-1)!)
}

export function explain(data:Comparison,key:Metric,source:string,area:string){
  const [a,b]=data.images
  const intro=area+'. '+source+', архив Microsoft Planetary Computer. Даты съёмки первого периода — '+dates(a,true)+', второго — '+dates(b,true)+'. '
  const coverage='Общее покрытие без облаков по маске качества — '+data.coverage.toLocaleString('ru')+' %. '
  if(data.coverage<50)return intro+coverage+'Для вывода по всей области недостаточно данных.'
  const metric=data.changes[key]
  const name={water:'открытой воды',green:'густой растительности',built:'поверхностей с признаками застройки'}[key]
  const trend=metric.before===metric.after?'осталась на уровне '+metric.before.toLocaleString('ru')+' %':
    (metric.after>metric.before?'выросла':'снизилась')+' с '+metric.before.toLocaleString('ru')+' до '+metric.after.toLocaleString('ru')+' %'
  return intro+coverage+'На общей части снимков доля '+name+' '+trend+'. '+
    ({green:'Сезон и состояние посевов могут влиять на оценку лесов.',built:'Сухая почва может выглядеть как застройка. Рост города требует проверки.',water:'Это оценка по спектру, на неё влияет сезонный уровень воды.'}[key])
}
