import { test, expect } from '@playwright/test'

test('HNDS, chat, history, mobile menu',async({page},info)=>{
  const exceptions:string[]=[]
  page.on('pageerror',e=>exceptions.push(e.message))
  await page.goto('/')
  await expect(page.getByText('Готов',{exact:true})).toBeVisible()
  await page.evaluate(()=>document.fonts.ready)
  expect(await page.evaluate(()=>document.fonts.check('800 22px "Manrope Variable"','Готов'))).toBeTruthy()
  await page.screenshot({path:info.outputPath('voice.png')})
  await page.getByRole('button',{name:'Чат',exact:true}).click()
  const send=async (text:string)=>{
    await page.getByLabel('Сообщение').fill(text)
    await page.getByLabel('Отправить').click()
  }
  await send('Что нового в Эфирионе?')
  await expect(page.locator('.assistant')).toContainText('состояние компьютера')
  await send('Выключи компьютер')
  await expect(page.locator('.assistant').last()).toContainText('отключено')
  await page.screenshot({path:info.outputPath('chat.png')})
  await page.reload()
  await expect(page.locator('.assistant')).toHaveCount(2)
  await page.getByText('+ Новый разговор').click()
  await page.getByLabel('Поиск',{exact:true}).fill('компьютер')
  await page.locator('.history button').click()
  await expect(page.locator('.assistant')).toHaveCount(2)
  await page.setViewportSize({width:375,height:720})
  await page.getByTitle('Открыть меню').click()
  await page.locator('.nav').last().click()
  await expect(page.locator('.orb')).toBeVisible()
  await page.screenshot({path:info.outputPath('mobile.png')})
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(375)
  expect(exceptions).toEqual([])
})

test('microphone denied without accessing a device',async({page})=>{
  await page.addInitScript(()=>{navigator.mediaDevices.getUserMedia=async()=>{throw new Error('denied')}})
  await page.goto('/')
  await page.getByLabel('Говорить').click()
  await expect(page.getByText(/Микрофон недоступен/)).toBeVisible()
})
