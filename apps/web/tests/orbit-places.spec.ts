import {test,expect} from '@playwright/test'
import countries from '../src/orbitCountries.json' with {type:'json'}
import {countryMatches,countryTarget} from '../src/orbitPlaces'

test('every country or territory has a selectable record',()=>{
  const codes=Object.keys(countries)
  expect(codes.length).toBe(250)
  for(const code of codes){
    const c=countryTarget(code)!
    expect(c.name).toBeTruthy()
    expect(c.point.every(Number.isFinite)).toBe(true)
    expect(countryMatches(code).some(t=>t.id===c.id)).toBe(true)
  }
  expect(countryMatches('Япония')[0].iso).toBe('JP')
  expect(countryMatches('США')[0].iso).toBe('US')
})

test('offline city, country and namesake cards use the correct records',async({page})=>{
  await page.addInitScript(()=>localStorage.setItem('etherion.search','off'))
  await page.route('**/Cesium.js',route=>route.abort())
  const weather:string[]=[]
  await page.route('**/api/radio/weather?*',route=>{weather.push(route.request().url());return route.abort()})
  await page.goto('/#orbit')
  await page.getByRole('button',{name:'Данные',exact:true}).click()
  const q=page.getByLabel('Найти объект',{exact:true})
  const card=page.getByRole('region',{name:'Карточка выбранного объекта'})
  await q.fill('Москва')
  const results=page.locator('.results')
  await results.getByRole('button',{name:'Москва · Россия',exact:true}).click()
  const selectedIcon=page.locator('svg g > image[transform="scale(1.4)"]')
  await expect(selectedIcon).toHaveAttribute('href',/^data:image\/png/)
  const cityIcon=await selectedIcon.getAttribute('href')
  await expect(card).toContainText('Europe/Moscow')
  await expect(card.getByText('Население',{exact:true})).toBeVisible()
  await expect(card.getByRole('img',{name:'Положение на глобусе'})).toBeVisible()
  await card.getByRole('button',{name:'Открыть карточку страны'}).click()
  await expect(card.locator('h2')).toHaveText('Россия')
  await expect(card).toContainText('RUB')
  await expect(selectedIcon).toHaveAttribute('href',/^data:image\/png/)
  expect(await selectedIcon.getAttribute('href')).not.toBe(cityIcon)
  await results.getByRole('button',{name:/Москва · Туркменистан/}).first().click()
  await expect(card).toContainText('Туркменистан')
  await expect(card).not.toContainText('Europe/Moscow')
  await q.fill('Nairobi')
  await results.getByRole('button',{name:/Nairobi .*Кения/}).first().click()
  await expect(card).toContainText('Africa/Nairobi')
  await card.getByRole('button',{name:'Источники'}).click()
  await expect(card.locator('.source').first()).toHaveAttribute('href','https://www.geonames.org/184745/')
  expect(weather).toEqual([])
})
