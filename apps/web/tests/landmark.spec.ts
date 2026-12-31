import {test,expect} from '@playwright/test'
import {routeIntent} from '../src/orbitIntent'

test('building navigation precedes projection and preserves specialised commands',()=>{
  for(const [command,name] of [
    ['Марк, покажи мне телецентр Останкино в 3D','телецентр останкино'],
    ['Эфирион, покажи в три дэ Эйфелеву башню!','эйфелеву башню'],
    ['Найди Тауэрский мост на карте','тауэрский мост'],
    ['Подлети к зданию музея','зданию музея'],
    ['Покажи Биг-Бен в 3 Д','биг-бен'],
    ['Покажи город Париж в 3D','париж']
  ])expect(routeIntent(command)).toEqual({kind:'landmark',name})
  expect(routeIntent('Покажи Сатурн в 3D').kind).toBe('camera')
  expect(routeIntent('Покажи город Москва').kind).toBe('city')
  expect(routeIntent('Что такое телецентр Останкино?').kind).toBe('reference')
  expect(routeIntent('Покажи Останкинскую башню в проекции').kind).toBe('reference')
  expect(routeIntent('Покажи мне Дарио Амодея').kind).toBe('reference')
})

test.use({launchOptions:{args:['--enable-unsafe-swiftshader','--mute-audio']}})
test('chat opens Orbit and flies to the Ostankino studio even without ion credentials',async({page})=>{
  await page.route('**/api/orbit/ion-config',r=>r.fulfill({json:{token:''}}))
  await page.goto('/#chat')
  const input=page.getByLabel('Сообщение',{exact:true})
  await input.fill('Марк, покажи мне телецентр Останкино в 3D')
  await input.press('Enter')
  await expect(page).toHaveURL(/#orbit$/)
  await expect(page.locator('.command')).toContainText('АСК-1',{timeout:15000})
  await expect(page.locator('.location .wing-value')).toContainText(/55\.82.*37\.61/,{timeout:12000})
})

test('ASR projection hint cannot override an Orbit command',async({page})=>{
  await page.addInitScript(()=>{
    navigator.mediaDevices.getUserMedia=async()=>{
      const ctx=new AudioContext()
      const source=ctx.createOscillator(),dest=ctx.createMediaStreamDestination()
      source.connect(dest)
      source.start()
      return dest.stream
    }
  })
  await page.route('**/api/orbit/ion-config',r=>r.fulfill({json:{token:''}}))
  await page.route('**/api/asr',r=>r.fulfill({json:{projection:true,text:'Марк покажи мне телецентр Останкино в три дэ'}}))
  await page.route('**/api/tts',r=>r.abort())
  await page.goto('/#chat')
  await page.getByRole('button',{name:'Говорить',exact:true}).click()
  await page.getByRole('button',{name:'Завершить запись'}).click({delay:500})
  await expect(page).toHaveURL(/#orbit$/,{timeout:10000})
  await expect(page.locator('.command')).toContainText('АСК-1',{timeout:15000})
})
