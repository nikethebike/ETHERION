import {test,expect} from '@playwright/test'
import {frostRoute,frostFrame,frostSeason,frostInterpolate,frostLocal,frostIntent,FROST_GIFTS_PER_STOP} from '../src/frostJourney'
import {routeIntent} from '../src/orbitIntent'

test('route math: seasonal dates, time zone order, gifts and replay',()=>{
  const r=frostRoute(2026)
  expect(new Date(r.start).toISOString()).toBe('2026-12-31T08:00:00.000Z')
  expect(new Date(r.end).toISOString()).toBe('2027-01-01T12:00:00.000Z')
  expect(r.stops[0].name).toBe('Великий Устюг')
  expect(r.stops.at(-1)?.name).toBe('Великий Устюг')
  expect(frostSeason(Date.UTC(2027,0,1))).toBe(2026)
  expect(frostSeason(Date.UTC(2027,0,3))).toBe(2027)
  const waiting=frostFrame(r,r.start-1000)
  expect(waiting.phase).toBe('waiting')
  expect(waiting.gifts).toBe(0)
  for(let i=1;i<r.stops.length;i++){
    const a=r.stops[i-1],b=r.stops[i]
    expect(a.time).toBeLessThan(b.time)
    const mid=frostFrame(r,(a.time+b.time)/2)
    expect(mid.point.every(Number.isFinite)).toBe(true)
    expect(Math.abs(mid.point[0])).toBeLessThanOrEqual(180)
    expect(Math.abs(mid.point[1])).toBeLessThanOrEqual(90)
    expect(mid.gifts).toBe((i-1)*FROST_GIFTS_PER_STOP)
    const reached=frostFrame(r,b.time)
    expect(reached.point).toEqual(b.point)
  }
  expect(frostLocal(r.stops[1])).toBe('00:00')
  const home=frostFrame(r,r.end+1000)
  expect(home.phase).toBe('home')
  expect(home.visited).toBe(r.stops.length-2)
  expect(home.gifts).toBe(home.visited*FROST_GIFTS_PER_STOP)
  expect(home.progress).toBe(1)
})
test('route math: antimeridian and deterministic seek',()=>{
  const p=frostInterpolate([179,0],[-179,0],.5)
  expect(Math.abs(p[0])).toBeCloseTo(180,8)
  const r=frostRoute(2026)
  const time=r.start+14*3600000
  expect(frostFrame(r,time)).toEqual(frostFrame(r,time))
  expect(frostFrame(r,NaN).point.every(Number.isFinite)).toBe(true)
})
test('route math: voice commands do not collide with weather or radio',()=>{
  for(const [text,action] of [
    ['покажи деда мороза','open'],['где сейчас дед мороз','status'],['запусти демо деда мороза','replay'],
    ['включи тв режим деда мороза','tv'],['закрой деда мороза','close'],['реальное время деда мороза','live'],
    ['останови повтор деда мороза','pause']
  ]){expect(frostIntent(text)).toBe(action);expect(routeIntent('Марк, '+text)).toEqual({kind:'frost',action})}
  expect(routeIntent('Включи радио').kind).toBe('radio')
  expect(routeIntent('Покажи тепловую карту пожаров').kind).toBe('surface')
})
test('holiday panel works offline with fallback globe',async({page})=>{
  await page.clock.setFixedTime(new Date('2026-12-29T12:00:00Z'))
  await page.addInitScript(()=>localStorage.setItem('etherion.search','off'))
  await page.route('**/Cesium.js',route=>route.abort())
  await page.goto('/#orbit')
  await page.getByRole('button',{name:'Данные',exact:true}).click()
  const panel=page.getByRole('region',{name:'Путешествие Деда Мороза'})
  const start=panel.getByRole('button',{name:/ДЕД МОРОЗ/})
  await expect(start).toBeVisible()
  await start.click()
  await expect(panel.getByText('СИМУЛЯЦИЯ',{exact:false}).first()).toBeVisible()
  const tv=panel.getByRole('button',{name:'TV',exact:true})
  await tv.click()
  await expect(tv).toHaveAttribute('aria-pressed','true')
  await expect(panel.getByText('TV · автоматическая камера · демонстрация')).toBeVisible()
  await tv.click()
  await expect(tv).toHaveAttribute('aria-pressed','false')
  await panel.getByRole('button',{name:'Демо',exact:true}).click()
  await expect(panel.getByText('ДЕМО · ВИРТУАЛЬНОЕ ВРЕМЯ')).toBeVisible()
  await panel.getByRole('slider',{name:'Шкала праздничного путешествия'}).fill(String(frostRoute(2026).end))
  await expect(panel.getByTestId('frost-gifts')).toContainText(/360\s000/)
  await expect(panel.getByText('Вернулся в Великий Устюг')).toBeVisible()
  await panel.getByRole('button',{name:'Закрыть путешествие Деда Мороза'}).click()
  await expect(start).toBeVisible()
})
