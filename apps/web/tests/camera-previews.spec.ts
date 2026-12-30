import {test,expect} from '@playwright/test'

test.use({launchOptions:{args:['--enable-unsafe-swiftshader','--mute-audio']}})
test('map thumbnails cycle through co-located cameras and open the correct view',async({page})=>{
  test.setTimeout(45000)
  const frames:string[]=[]
  await page.route('**/api/orbit/cameras**',async route=>{
    const url=new URL(route.request().url())
    const provider=url.searchParams.get('provider')
    if(provider)return route.fulfill({json:{rows:['A','B'].map(id=>({
      name:'Road '+id,id,views:[id+'1',id+'2'],fault:false,point:[26,64],type:'snapshot',provider
    }))}})
    if(url.pathname.endsWith('/frame')){
      frames.push(url.pathname+url.search)
      return route.fulfill({contentType:'image/svg+xml',headers:{'X-Camera-State':'snapshot','X-Camera-Time':String(Date.now())},
        body:'<svg xmlns="http://www.w3.org/2000/svg" width="160" height="90"><rect width="160" height="90" fill="teal"/></svg>'})
    }
    await route.fulfill({json:{values:[],labels:{}}})
  })
  await page.goto('/#orbit')
  await page.getByRole('button',{name:'Данные',exact:true}).click()
  await page.getByRole('button',{name:'Камеры',exact:true}).click()
  const card=page.locator('.camera-preview')
  await expect(card.locator('img')).toBeVisible({timeout:20000})
  await expect(card).toContainText('Road A')
  await card.locator('.cycle').click()
  await expect(card).toContainText('Road B')
  await expect(card.locator('img')).toBeVisible()
  expect(frames.some(f=>f.endsWith('/B1/frame?thumbnail=1'))).toBeTruthy()
  await card.locator('.shot').click()
  await expect(page.locator('.camera-grid')).toContainText('Road B')
  await page.getByLabel('Ракурс камеры').selectOption('B2')
  await expect(card.locator('img')).toHaveAttribute('alt',/B2/,{timeout:10000})
})
