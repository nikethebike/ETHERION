import {test,expect} from '@playwright/test'

test.use({launchOptions:{args:['--enable-unsafe-swiftshader','--mute-audio']}})
test('ion is opt-in and the standard map remains accessible without a token', async({page})=>{
  let requests=0
  await page.route('**/api/orbit/ion-config',route=>{
    requests++
    return route.fulfill({json:{token:''}})
  })
  await page.goto('/#orbit')
  await page.getByRole('button',{name:'Visual',exact:true}).click()
  const panel=page.locator('.visual-panel')
  const image=panel.getByLabel('Подложка Cesium ion')
  const model=panel.getByLabel('Здания Cesium ion')
  await expect(image.locator('option')).toHaveCount(9)
  await expect(model.locator('option')).toHaveCount(4)
  expect(requests).toBe(0)
  await image.selectOption('3830182')
  await expect(panel).toContainText('резервная карта')
  expect(requests).toBe(1)
  await panel.getByRole('button',{name:'Спутник',exact:true}).click()
  await expect(image).toHaveValue('0')
  await model.selectOption('2275207')
  await image.selectOption('2')
  await expect(model).toHaveValue('0')
  await panel.getByRole('button',{name:'Отключить ion'}).click()
  await expect(image).toHaveValue('0')
})
