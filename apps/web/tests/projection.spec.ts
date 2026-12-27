import {test, expect} from '@playwright/test'

test('search toggle, live projection, attribution and saved view',async({page},info)=>{
  test.skip(!process.env.ETHERION_LIVE)
  test.setTimeout(240000)
  await page.addInitScript(()=>{
    const play=HTMLMediaElement.prototype.play
    HTMLMediaElement.prototype.play=function(){this.muted=true;return play.call(this)}
  })
  const errors:string[]=[]
  page.on('pageerror',e=>errors.push(e.message))
  await page.goto('/#chat')
  const toggle=page.getByLabel('Поиск в интернете')
  await toggle.uncheck()
  await expect(page.getByText('Кто такой Дарио Амодей?')).toHaveCount(0)
  await toggle.check()
  await page.getByText('Кто такой Дарио Амодей?').click()
  const modal=page.getByRole('dialog')
  await expect(modal).toBeVisible()
  await expect(modal.locator('.facts a').first()).toBeVisible({timeout:15000})
  await expect(modal.locator('.press a').first()).toBeVisible({timeout:15000})
  await expect(modal.locator('.facts')).toContainText('Anthropic')
  await expect(modal.locator('.facts a').first()).toHaveAttribute('href',/^https:\/\/ru.wikipedia.org\//)
  await expect(modal.locator('.press a').first()).toHaveAttribute('href',/^https:\/\/news.google.com\//)
  await expect(modal.locator('.facts .lit')).toBeVisible({timeout:180000})
  await expect(modal.getByText('Говорю',{exact:true})).toBeVisible()
  await modal.getByText('Остановить').click()
  await expect(modal.getByText('Обзор',{exact:true})).toBeVisible()
  const portrait=modal.locator('.portrait img')
  await expect(portrait).toBeVisible()
  expect(await portrait.evaluate((img:HTMLImageElement)=>img.naturalWidth)).toBeGreaterThan(0)
  await expect(modal.locator('.credit')).toContainText('TechCrunch')
  await page.evaluate(()=>Promise.all(document.getAnimations().filter(a=>a.playState==='running'&&a.effect?.getTiming().iterations===1).map(a=>a.finished)))
  await page.screenshot({path:info.outputPath('projection.png')})
  const canvas=await modal.locator('canvas').elementHandle()
  await modal.getByLabel('Повторить сборку').click()
  expect(await canvas?.evaluate(el=>el.isConnected)).toBe(false)
  await expect(modal.locator('.portrait img')).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(modal).toHaveCount(0)
  await page.reload()
  await page.setViewportSize({width:390,height:800})
  await page.getByText('Открыть проекцию',{exact:false}).click()
  await expect(modal).toBeVisible()
  await expect(modal.locator('.portrait img')).toBeVisible()
  await expect(modal.getByText('Озвучить справку')).toBeVisible()
  expect(await modal.evaluate(e=>e.scrollWidth)).toBeLessThanOrEqual(390)
  await modal.getByLabel('Закрыть проекцию').click()
  expect(errors).toEqual([])
})

test('no sources and cancellation',async({page})=>{
  await page.route('**/api/chat',route=>route.fulfill({
    contentType:'application/x-ndjson',
    body:[{stage:'search',subject:'Тема',timestamp:new Date().toISOString()},
          {stage:'wiki',data:null,failed:true},{stage:'news',data:[]},{stage:'complete'}]
          .map(e=>JSON.stringify(e)+'\n').join('')
  }))
  await page.goto('/#chat')
  await page.getByText('Кто такой Дарио Амодей?').click()
  await expect(page.getByText('Википедия недоступна.')).toBeVisible()
  await expect(page.getByText('Публикации не найдены.')).toBeVisible()
  await expect(page.locator('.portrait')).toHaveCount(0)
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog')).toHaveCount(0)
})
