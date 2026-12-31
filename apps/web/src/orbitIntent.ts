import {spaceCommand} from './space'
import {visualIntent,type VisualPreset} from './orbitVisual'
import {frostIntent,type FrostAction} from './frostJourney'
import {radioIntent,type RadioAction} from './radioIntent'
import {archiveIntent,type ArchiveQuery} from './earthArchive'
import {familyFilter} from './satelliteFamilies'
import {cameraIntent,type CameraAction} from './orbitCameras'
import type {Field} from './weatherRaster'
export type EnvironmentLayer=Field|'lightning'|'perimeters'|'contours'
const environmental=new Map<string,EnvironmentLayer>([
  ['температуру','temperature'],['карту температуры','temperature'],['погодные поля','temperature'],
  ['влажность','humidity'],['давление','pressure'],['атмосферное давление','pressure'],
  ['интенсивность осадков','rain'],['поле осадков','rain'],['молнии','lightning'],
  ['контуры пожаров','perimeters'],['контуры природных пожаров','perimeters'],
  ['контуры тепловой карты','contours']
])

type Intent =
  | {kind:'environment',layer:EnvironmentLayer,on:boolean}
  | {kind:'visual',preset:VisualPreset}
  | {kind:'frost',action:FrostAction}
  | {kind:'airQuality',mode:'local'|'world'|'off'}
  | RadioAction
  | {kind:'archive',query:ArchiveQuery}
  | {kind:'surface',layer:'points'|'heat'|'lights'|'traffic'|'borders',on:boolean}
  | {kind:'webcam',action:CameraAction}
  | {kind:'camera',destination:string}
  | {kind:'observe',city:string,filter?:string}
  | {kind:'family',filter:string}
  | {kind:'landmark',name:string}
  | {kind:'city',city:string}
  | {kind:'reference'|'chat'|'restricted'|'cancel'}

export function routeIntent(text:string,awaitingCity=false,radioActive=false):Intent{
  const phrase=text.toLowerCase().replace(/ё/g,'е').replace(/[,.:!?…«»]+/g,' ')
    .replace(/\s+/g,' ').trim().replace(/^(марк|эфирион) /,'')
    .replace(/^пожалуйста | пожалуйста$/g,'')
  const preset=visualIntent(phrase)
  if(preset)return {kind:'visual',preset}
  const frost=frostIntent(phrase)
  if(frost)return {kind:'frost',action:frost}
  const query=archiveIntent(phrase)
  if(query)return {kind:'archive',query}
  const radio=radioIntent(phrase,radioActive)
  if(radio)return radio
  const env=phrase.match(/^(покажи|включи|открой|скрой|выключи|убери) (?:мне )?(?:слой )?(.+?)(?: на карте| на глобусе)?$/)
  const layer=env&&environmental.get(env[2])
  if(env&&layer)return {kind:'environment',layer,on:!['скрой','выключи','убери'].includes(env[1])}
  const air=phrase.match(/^(покажи|включи|открой|скрой|выключи|убери) (?:мне )?(?:слой )?(?:качество воздуха|индекс качества воздуха|загрязнение воздуха|aqi)( в центре карты| здесь| на карте)?$/)
  if(air)return {kind:'airQuality',mode:['скрой','выключи','убери'].includes(air[1])?'off':
    air[2]&&air[2]!==' на карте'?'local':'world'}
  const roads=phrase.match(/^(покажи|включи|открой|скрой|выключи|убери) (?:мне )?(?:слой )?(пробки(?: в мадриде)?|кпп|пограничные переходы|пункты пропуска)(?: на карте)?$/)
  if(roads)return {kind:'surface',layer:roads[2].startsWith('пробки')?'traffic':'borders',
    on:!['скрой','выключи','убери'].includes(roads[1])}
  const surface=phrase.match(/^(покажи|включи|открой|скрой|выключи|убери) (?:мне )?(?:слой )?(тепловую карту(?: пожаров)?|(?:активные )?пожары|термоточки|светофоры)(?: на карте| в центре карты| в орбите)?$/)
  if(surface)return {kind:'surface',layer:surface[2].startsWith('тепл')?'heat':surface[2]==='светофоры'?'lights':'points',
    on:!['скрой','выключи','убери'].includes(surface[1])}
  const action=cameraIntent(phrase)
  if(action)return {kind:'webcam',action}
  const spatial=/(?:^| )(?:в (?:режиме )?(?:3[ -]?[dд]|три[ -]?(?:д|дэ|де|ди))|на (?:карте|глобусе)|в орбите)(?= |$)/g
  const plain=phrase.replace(spatial,'').trim()
  const destination=spaceCommand(plain)
  const place=phrase.match(/^(?:покажи|найди|открой) (?:мне )?(?:на карте )?город (.+)$/)
  if(place&&plain===phrase.replace('на карте город ','город '))return {kind:'city',city:place[1]}
  if(destination)return {kind:'camera',destination}
  if(/^(открой|покажи|включи|запусти) (мне )?(режим )?(орбит[ау]|глобус|карту мира)$/.test(phrase))
    return {kind:'camera',destination:'orbit'}
  const satellite=/(спутник|космическ[а-я]* (аппарат|объект|станци)|орбитальн[а-я]* станци|мкс|старлин[кг]|starlink|satellite)/.test(phrase)
  const local=/(^| )(над |надо мной|в небе|в моем городе|у меня|с земли|из города|рядом|сейчас|где |пролет|видн|видим|увидеть|наблюдать|на карте)/.test(phrase)
  const sensitive=/развед|военн|шпион|секретн|nrol|yaogan|military|reconnaissance/.test(phrase)
  if(sensitive&&(satellite||/nrol|yaogan/.test(phrase))&&(local||/покажи|найди|отследи|координат|позици|располож|орбиту/.test(phrase)))return {kind:'restricted'}
  const subject=phrase.split(/ (?:в небе|над|из города|надо мной|видны|доступны|сейчас|на карте)(?: |$)/)[0]
    .replace(/^(?:покажи|найди|открой|включи|какие|сколько|где) (?:мне )?/,'')
    .replace(/^(?:группировк[ауи]|спутник[иаов]*|слой) /,'')
  const filter=familyFilter(subject)
  if(filter&&!/ (?:над|надо мной|видны|увидеть|в небе|из города|в моем городе)/.test(phrase))
    return {kind:'family',filter}
  if((satellite||filter)&&(local||/^(покажи|найди|какие) (мне )?(список )?(гражданск(ие|их) )?спутник(и|ов)$/.test(phrase))){
    const match=phrase.match(/(?:^| )над (?:городом )?(.+)$/) ??
      phrase.match(/(?:^| )(?:из города|из|в) (?:городе )?(.+)$/)
    let city=(match?.[1]||'').replace(/ (?:сейчас|сегодня|вечером|можно|видны|пролетают|есть|в небе|на карте)(?: .*|$)/,'')
    if(/^(моим|моем|моей|моего|мной|нами|нашим|нашего|небе|карте|головой|окне|городом|городе)( |$)/.test(city))city=''
    return {kind:'observe',city,filter}
  }
  const travel=plain.match(/^(покажи|найди|открой|приблизь|подлети|перенеси|перемести|лети) (?:мне |меня )?(?:к |ко )?(.+)$/)
  if(travel&&!satellite&&!/в проекции|в интернете|^фото |^видео /.test(travel[2])){
    const name=travel[2].replace(/^(?:город|здание|адрес|объект) /,'')
    const building=/(?:^| )(?:телецентр|телебашн|башн|собор|музе[йя]|вокзал|стадион|дворец|дворца|аэропорт|небоскреб|замок|кремль|здани|мост(?: |$)|улиц|площад[ьи]|проспект|храм|памятник|театр|ратуш|адрес)/.test(travel[2])
    if(name&&(plain!==phrase||building||!['покажи','найди','открой'].includes(travel[1])))return {kind:'landmark',name}
  }
  if(/^(?:(?:скажи|расскажи)(?: мне)? )?(?:что такое|кто так(?:ой|ая|ие)|найди в интернете) /.test(phrase)
    ||/^покажи /.test(phrase))return {kind:'reference'}
  if(awaitingCity){
    if(/^(отмена|отмени|стоп|закрой)$/.test(phrase))return {kind:'cancel'}
    if(!/^(что|как|почему|зачем|когда|расскажи|открой|включи|выключи|скажи|напиши|привет) /.test(phrase)
      &&/^[а-яa-z -]{2,80}$/.test(phrase))
      return {kind:'observe',city:phrase.replace(/^(?:я живу в |мой город |город |над |в )/,'')}
  }
  return {kind:'chat'}
}
