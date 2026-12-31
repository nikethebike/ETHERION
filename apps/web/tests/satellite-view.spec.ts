import {test,expect} from '@playwright/test'

test.use({launchOptions:{args:['--enable-unsafe-swiftshader','--mute-audio']}})
test('Earth view follows orbital objects with and without a station model',async({page})=>{
  test.setTimeout(60000)
  const time=Date.now()
  for(const [feed,id,name,motion] of [
    ['space',25544,'ISS TEST',15.5],['geo',99982,'GEO TEST',1.0027]
  ] as const){
    await page.route('**/api/orbit/'+feed,r=>r.fulfill({json:{time,rows:[{
      NORAD_CAT_ID:id,OBJECT_NAME:name,OBJECT_ID:'2025-001A',EPOCH:new Date(time).toISOString().slice(0,-1),
      MEAN_MOTION:motion,MEAN_MOTION_DOT:0,MEAN_MOTION_DDOT:0,BSTAR:0,
      INCLINATION:motion>2?51.6:0.1,RA_OF_ASC_NODE:20,ECCENTRICITY:0.0005,
      ARG_OF_PERICENTER:10,MEAN_ANOMALY:40
    }]}}))
  }
  await page.goto('/#orbit')
  await page.getByRole('button',{name:'Данные',exact:true}).click()
  const view=page.getByRole('group',{name:'Вид со спутника'})
  for(const name of ['ISS TEST','GEO TEST']){
    await page.getByLabel('Найти объект',{exact:true}).fill(name)
    await page.locator('.results button').filter({hasText:name}).first().click()
    await page.getByRole('button',{name:'Вид',exact:true}).click()
    await expect(view).toContainText(name)
    const hud=page.getByLabel('Телеметрия спутника')
    await expect(hud).toBeVisible()
    await expect(hud).toContainText(name==='ISS TEST'?'25544':'99982')
    await expect(hud.locator('.ground')).toContainText('км')
    await expect(hud.locator('.left')).toContainText('км/с')
    await view.getByText('HUD',{exact:true}).click()
    await expect(hud).toHaveCount(0)
    await page.keyboard.press('h')
    await expect(hud).toBeVisible()
    await expect(view.getByText(name==='ISS TEST'?'По курсу':'Вниз')).toHaveAttribute('aria-pressed','true')
    expect(await page.locator('.scene').evaluate(el=>el.clientWidth)).toBeGreaterThan(650)
    await view.getByText(name==='ISS TEST'?'Вниз':'По курсу').click()
    await page.locator('.controls [aria-label="Приблизить"]').click()
    await expect(view).toContainText('1.5×')
    await expect(hud.locator('.right')).toContainText('1.5×')
    const tilt=hud.locator('.right strong').first()
    if(name==='ISS TEST')await expect(tilt).toHaveText('0.0°')
    else await expect(tilt).not.toHaveText('0.0°')
    await view.getByText('HUD',{exact:true}).click()
    await expect(hud).toHaveCount(0)
    if(name==='ISS TEST')await page.keyboard.press('Escape')
    else await view.getByText('Выйти').click()
    await expect(view).toHaveCount(0)
    await expect(hud).toHaveCount(0)
    await expect(page.locator('.intel')).toContainText(name)
    await expect(page.locator('.cesium-widget canvas')).toBeVisible()
    await page.getByRole('button',{name:'Вид',exact:true}).click()
    await expect(hud.locator('.reticle')).toBeVisible()
    await expect(view.getByText('HUD',{exact:true})).toHaveAttribute('aria-pressed','true')
    await view.getByText('Вниз').click()
    await expect(tilt).toHaveText('0.0°')
    const stage=page.locator('.flight-input')
    const bounds=(await stage.boundingBox())!
    const x=bounds.x+bounds.width/2,y=bounds.y+bounds.height/2
    await page.mouse.move(x,y)
    await page.mouse.wheel(0,200)
    await expect(view).toContainText('0.8×')
    await page.mouse.down()
    await page.mouse.move(x+64,y+30,{steps:5})
    await page.mouse.up()
    await expect(tilt).not.toHaveText('0.0°')
    await page.getByRole('button',{name:'Сброс',exact:true}).click()
    await expect(tilt).toHaveText('0.0°')
    await expect(view).toContainText('1.0×')
    const hold=async(key:string)=>{
      await page.keyboard.down(key)
      await page.waitForTimeout(380)
      await page.keyboard.up(key)
    }
    const altitude=async()=>Number((await hud.locator('.left strong').first().innerText()).replace(/[^0-9,]/g,'').replace(',','.'))
    const before=await altitude()
    await hold('w')
    await expect.poll(altitude).toBeLessThan(before-1)
    await expect(hud.locator('.offset')).toBeVisible()
    await page.keyboard.press('0')
    await expect.poll(altitude).toBeGreaterThan(before-1)
    await expect(hud.locator('.offset')).toHaveCount(0)
    for(const key of ['d','r']){
      await hold(key)
      await expect(tilt).not.toHaveText('0.0°')
      await page.keyboard.press('0')
      await expect(tilt).toHaveText('0.0°')
    }
    const compass=hud.locator('.compass b')
    const bearing=await compass.innerText()
    await hold('q')
    await expect(compass).not.toHaveText(bearing)
    await page.getByLabel('Найти объект',{exact:true}).focus()
    await hold('w')
    expect(await altitude()).toBeGreaterThan(before-1)
    await view.getByText('Выйти').click()
  }
})
