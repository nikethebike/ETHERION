import type {Point} from './orbit'

export interface ArchiveEntry {
  city:string
  center:Point
  date:string
  event:string
  equipment:string
  source:string
  link:string
}

// City centres only. Entries describe dated reports independently of the simulation clock.
export const archive:ArchiveEntry[]=[
  {
    city:'Белгород',center:[36.59,50.60],date:'30.12.2023',
    event:'Повреждены гражданские здания в центре города. ООН приводит сообщения российских властей о погибших и раненых.',
    equipment:'Сообщалось о ракетном обстреле. Модель вооружения не установлена в источнике.',
    source:'ООН · брифинг Совета Безопасности',link:'https://dppa.un.org/en/node/95709'
  },
  {
    city:'Кременчуг',center:[33.42,49.07],date:'27.06.2022',
    event:'Российский ракетный удар разрушил торговый центр и повредил соседний завод.',
    equipment:'По данным командования ВВС Украины, с самолётов применены Х-22. HRW не подтвердила тип ракет независимо.',
    source:'Human Rights Watch',link:'https://www.hrw.org/news/2022/06/30/ukraine-russian-missile-kills-civilians-shopping-center'
  },
  {
    city:'Краматорск',center:[37.56,48.74],date:'08.04.2022',
    event:'Удар по вокзалу во время эвакуации. HRW и SITU Research связывают удар с российскими силами.',
    equipment:'Исследователи идентифицировали ракету «Точка-У» с кассетной боевой частью по фрагментам.',
    source:'Human Rights Watch · SITU Research',link:'https://www.hrw.org/news/2023/02/21/ukraine-new-light-russias-rail-station-attack'
  }
]
