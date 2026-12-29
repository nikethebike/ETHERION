/** Artistic screen presets. These are colour treatments, not sensor readings. */
export const visualPresets={
  normal:{name:'Normal',label:'Естественный',filter:'none'},
  thermal:{name:'FLIR',label:'Псевдотепловой',filter:'grayscale(1) contrast(1.45) url(#orbit-ironbow)'},
  nvg:{name:'NVG',label:'Зелёный ПНВ',filter:'grayscale(1) sepia(1) hue-rotate(70deg) saturate(3) brightness(1.35)'},
  crt:{name:'CRT',label:'Ретро-экран',filter:'grayscale(1) sepia(.7) hue-rotate(105deg) saturate(2) contrast(1.18)'},
  noir:{name:'Noir',label:'Чёрно-белый фильм',filter:'grayscale(1) contrast(1.5)'},
  anime:{name:'Anime',label:'Иллюстрация · цвет',filter:'saturate(1.65) contrast(1.12) brightness(1.08)'},
} as const
export type VisualPreset=keyof typeof visualPresets
export const visualKeys=Object.keys(visualPresets) as VisualPreset[]
const aliases:Record<string,VisualPreset>={
  normal:'normal','обычный':'normal','обычный вид':'normal','естественный':'normal',
  flir:'thermal','флир':'thermal','тепловизор':'thermal','псевдотепловой':'thermal',
  nvg:'nvg','пнв':'nvg','ночное видение':'nvg',
  crt:'crt','ретро':'crt','ретро экран':'crt',
  noir:'noir','нуар':'noir',
  anime:'anime','аниме':'anime'
}
export function visualIntent(phrase:string):VisualPreset|undefined{
  const match=phrase.match(/^(?:включи|выбери|переключи на|установи) (?:визуальный |визуальный режим |режим |стиль )?(.+)$/)
  if(match&&Object.hasOwn(aliases,match[1]))return aliases[match[1]]
  if(/^(?:выключи|отключи|сбрось) (?:визуальные эффекты|визуальный режим|пнв)$/.test(phrase))return 'normal'
}
