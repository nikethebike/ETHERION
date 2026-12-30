import {test, expect} from '@playwright/test'

function silence(){
  const data=Buffer.alloc(44+3200)
  data.write('RIFF',0);data.writeUInt32LE(data.length-8,4);data.write('WAVEfmt ',8)
  data.writeUInt32LE(16,16);data.writeUInt16LE(1,20);data.writeUInt16LE(1,22)
  data.writeUInt32LE(16000,24);data.writeUInt32LE(32000,28);data.writeUInt16LE(2,32)
  data.writeUInt16LE(16,34);data.write('data',36);data.writeUInt32LE(data.length-44,40)
  return data
}

test('weather station routes command, speaks fixture and stops',async({page})=>{
  let weatherRequests=0, spoken:string[]=[]
  await page.route('**/api/radio/weather?*',async route=>{
    weatherRequests++
    await route.fulfill({json:{text:'Расчётная сводка Open-Meteo. Температура воздуха: минус 4 градуса.',
      observedAt:Date.now(),source:'https://open-meteo.com/en/docs',
      warnings:'https://meteoinfo.ru/hazardsbull/',refreshSeconds:900}})
  })
  await page.route('**/api/tts',async route=>{
    spoken.push(route.request().postDataJSON().text)
    await route.fulfill({contentType:'audio/wav',body:silence()})
  })
  await page.goto('/#orbit')
  await page.getByRole('button',{name:'Команды и ответ Марка'}).click()
  const entry=page.getByLabel('Команда Марку')
  await entry.fill('Марк, включи погодное радио в Москве')
  await entry.press('Enter')
  await expect(page.getByText('ETHERION Weather Radio',{exact:true})).toBeVisible()
  await expect(page.getByText(/Температура воздуха: минус 4 градуса/)).toBeVisible({timeout:20000})
  await expect.poll(()=>spoken.some(text=>text.includes('В эфире погодное радио Эфирион'))).toBeTruthy()
  const waiting=page.getByText('До следующей сводки',{exact:true})
  await expect(waiting).toBeVisible({timeout:10000})
  const first=spoken.findIndex(text=>text.startsWith('В эфире погодное радио'))
  expect(spoken.slice(first+1)).toEqual(['Расчётная сводка Open-Meteo.','Температура воздуха: минус 4 градуса.'])
  const calls=spoken.length
  await page.getByRole('button',{name:'▶ Повторить',exact:true}).click()
  await expect(waiting).toBeHidden()
  await expect(waiting).toBeVisible()
  expect(spoken).toHaveLength(calls)
  expect(weatherRequests).toBe(1)
  await page.getByRole('button',{name:'■ Остановить',exact:true}).click()
  await expect(page.getByText('Остановлено',{exact:true})).toBeVisible()
  await expect(page.getByText(/Температура воздуха: минус 4 градуса/)).toHaveCount(0)
})

test('weather outage does not invent a current forecast',async({page})=>{
  await page.route('**/api/radio/weather?*',route=>route.fulfill({status:502}))
  await page.route('**/api/tts',route=>route.fulfill({contentType:'audio/wav',body:silence()}))
  await page.goto('/#orbit')
  await page.getByRole('button',{name:'Команды и ответ Марка'}).click()
  const entry=page.getByLabel('Команда Марку')
  await entry.fill('Включи погодное радио в Москве')
  await entry.press('Enter')
  await expect(page.getByText('Погодные данные недоступны',{exact:true})).toBeVisible({timeout:20000})
  await expect(page.getByText(/Температура воздуха:/)).toHaveCount(0)
  await page.getByRole('button',{name:'■ Остановить',exact:true}).click()
  await expect(page.getByText('Остановлено',{exact:true})).toBeVisible()
})
