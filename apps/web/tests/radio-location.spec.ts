import {test,expect} from '@playwright/test'

import {matchRadio} from '../src/radioLocation'
import type {Station} from '../src/useRadioPlayer'

test('alternate radio listings reject ambiguous or cross-border matches',()=>{
  const s:Station={id:'a',name:'FM',code:'FR',region:'',country:'France',point:null,codec:'',bitrate:0,checked:'',language:'',tags:''}
  const other:Station={...s,id:'b',point:[2,48]}
  expect(matchRadio(s,[other])?.approximate).toBe(true)
  expect(matchRadio(s,[other,{...other,id:'c',point:[3,42]}])).toBeUndefined()
  expect(matchRadio(s,[{...other,code:'CA'}])).toBeUndefined()
  expect(matchRadio(s,[{...other,id:s.id}])?.point).toEqual([2,48])
})

test('radio follows selection and never pins a country centre as a transmitter',async({page})=>{
  const base={code:'US',country:'USA',region:'',point:null,codec:'',tags:'',bitrate:96}
  const items=[
    {...base,id:'aed219ac-09a6-42ff-a2e8-10ca9dd6807d',name:'Weather Warlock',region:'New York'},
    {...base,id:'delayed',name:'Delayed',region:'Boston'},
    {...base,id:'regional',name:'Regional',region:'Boston'},
    {...base,id:'exact',name:'Exact',point:[2.35,48.86],code:'FR'},
    {...base,id:'country',name:'Country only'},
    {...base,id:'unknown',name:'Unknown',code:'',country:''}
  ]
  await page.addInitScript(()=>{HTMLMediaElement.prototype.play=async()=>{}})
  await page.route('**/Cesium.js',r=>r.abort())
  await page.route('**/api/radio/**',r=>r.fulfill({json:r.request().url().includes('search?')
    ?{items,center:null}:r.request().url().includes('prepare/')?{token:'test'}:[]}))
  await page.route('**/radio/live/*',r=>r.abort())
  let release!:()=>void
  const pending=new Promise<void>(resolve=>{release=resolve})
  let slow=false
  await page.route('**/api/orbit/places?q=Boston',async r=>{
    if(slow)await pending
    await r.fulfill({json:{rows:[{name:'Boston',country_code:'US',exact:true,longitude:-71.06,latitude:42.36}]}})
  })
  await page.goto('/#orbit')
  await page.getByRole('button',{name:'Данные',exact:true}).click()
  const panel=page.locator('.radio').filter({has:page.locator('button.heading')})
  await panel.locator('.heading').click()
  await panel.getByRole('button',{name:'Найти',exact:true}).click()
  const choose=(name:string)=>panel.locator('.results button').filter({hasText:name}).click()
  const map=page.locator('.readout')
  await choose('Weather Warlock')
  await expect(map).toContainText('42.31° / -74.06°')
  await expect(page.locator('svg text').filter({hasText:'≈ Weather Warlock'})).toBeVisible()
  await choose('Regional')
  await expect(map).toContainText('42.36° / -71.06°')
  await choose('Country only')
  await expect(panel.locator('.radio-location')).toContainText('Обзор страны')
  await expect(page.locator('svg text').filter({hasText:'Country only'})).toHaveCount(0)
  slow=true
  const started=page.waitForRequest('**/api/orbit/places?q=Boston')
  await choose('Delayed')
  await started
  await choose('Exact')
  release()
  await expect(map).toContainText('48.86° / 2.35°')
  await choose('Unknown')
  await expect(panel.locator('.radio-location')).toContainText('не указаны')
  await panel.getByText('Моя точка на карте',{exact:true}).click()
  await panel.getByRole('button',{name:/Сохранить ·/}).click()
  await expect(panel.locator('.radio-location')).toContainText('Моя точка')
  await choose('Weather Warlock')
  await choose('Unknown')
  await expect(panel.locator('.radio-location')).toContainText('Моя точка')
  await expect(map).toContainText('48.86° / 2.35°')
  await panel.getByLabel('Только с координатами').check()
  await panel.getByRole('button',{name:'Найти',exact:true}).click()
  await expect(panel.locator('.results button')).toHaveCount(1)
  await expect(panel.locator('.results button')).toContainText('Exact')
})
