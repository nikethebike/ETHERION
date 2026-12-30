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
    await expect(view.getByText(name==='ISS TEST'?'По курсу':'Вниз')).toHaveAttribute('aria-pressed','true')
    expect(await page.locator('.scene').evaluate(el=>el.clientWidth)).toBeGreaterThan(650)
    await view.getByText(name==='ISS TEST'?'Вниз':'По курсу').click()
    await page.locator('.controls [aria-label="Приблизить"]').click()
    await expect(view).toContainText('1.5×')
    if(name==='ISS TEST')await page.keyboard.press('Escape')
    else await view.getByText('Выйти').click()
    await expect(view).toHaveCount(0)
    await expect(page.locator('.intel')).toContainText(name)
    await expect(page.locator('.cesium-widget canvas')).toBeVisible()
  }
})
