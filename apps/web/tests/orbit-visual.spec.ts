import {test,expect} from '@playwright/test'

test('visual presets, right panel and centered command dock',async({page})=>{
  await page.route('**/Cesium.js',route=>route.abort())
  await page.goto('/#orbit')
  const panel=page.getByRole('region',{name:'Визуальные режимы'})
  await expect(panel).toBeVisible()
  const scene=page.locator('.scene')
  await expect(scene.locator('svg[aria-label^="Глобус"]')).toBeVisible()
  for (const name of ['FLIR','NVG','CRT','Noir','Anime','Normal']){
    const button=panel.getByRole('button',{name,exact:true})
    await button.click()
    await expect(button).toHaveAttribute('aria-pressed','true')
    if(name!=='Normal')await expect(scene).not.toHaveCSS('--visual-filter','none')
  }
  await page.keyboard.press('5')
  await expect(panel.getByRole('button',{name:'Noir',exact:true})).toHaveAttribute('aria-pressed','true')
  await panel.getByRole('checkbox',{name:'Виньетка'}).check()
  await expect(scene).toHaveClass(/vignette/)
  await panel.getByRole('button',{name:'Сбросить визуальные эффекты'}).click()
  await expect(scene).toHaveCSS('--visual-filter','none')
  await expect(scene).not.toHaveClass(/vignette/)
  const command=page.getByRole('region',{name:'Команды Марка'})
  const stage=(await page.locator('.stage').boundingBox())!
  const dock=(await command.boundingBox())!
  expect(Math.abs((dock.x+dock.width/2)-(stage.x+stage.width/2))).toBeLessThan(3)
  expect(dock.y+dock.height).toBeGreaterThan(stage.y+stage.height-25)
  await page.getByRole('button',{name:'Данные',exact:true}).click()
  await expect(page.getByRole('button',{name:/Слои/})).toBeVisible()
  await expect(panel).not.toBeVisible()
  await page.getByRole('button',{name:'Visual',exact:true}).click()
  await expect(panel).toBeVisible()
  await page.setViewportSize({width:390,height:844})
  await expect(command).toBeVisible()
  await expect(panel).toBeVisible()
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
})
