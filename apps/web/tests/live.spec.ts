import { test, expect } from '@playwright/test'
import { readFileSync } from 'node:fs'

test('local model answers in chat',async({page})=>{
  test.skip(!process.env.ETHERION_LIVE)
  test.setTimeout(140000)
  await page.goto('/#chat')
  await page.getByLabel('Сообщение').fill('Сколько будет два плюс два? Ответь цифрой.')
  await page.getByLabel('Отправить').click()
  await expect(page.locator('.assistant')).toContainText(/4|четыре/i,{timeout:120000})
})

test('recorded speech through local ASR, monitoring and cloned voice',async({page})=>{
  const projection=!!process.env.ETHERION_PROJECTION_PCM
  const path=process.env.ETHERION_PROJECTION_PCM || process.env.ETHERION_TEST_PCM
  test.skip(!path)
  test.setTimeout(300000)
  const pcm=Array.from(new Int16Array(Uint8Array.from(readFileSync(path!)).buffer))
  await page.addInitScript(samples=>{
    navigator.mediaDevices.getUserMedia=async()=>{
      const ctx=new AudioContext()
      await ctx.resume()
      const buffer=ctx.createBuffer(1,samples.length,16000)
      buffer.copyToChannel(Float32Array.from(samples,v=>v/32768),0)
      const input=ctx.createBufferSource()
      input.buffer=buffer
      const dest=ctx.createMediaStreamDestination()
      input.connect(dest)
      input.onended=()=>document.body.dataset.clip='done'
      input.start(ctx.currentTime+.4)
      return dest.stream
    }
    const play=HTMLMediaElement.prototype.play
    HTMLMediaElement.prototype.play=function(){this.muted=true;return play.call(this)}
  },pcm)
  const fromChat=projection && !!process.env.ETHERION_CHAT_MIC
  await page.goto(fromChat?'/#chat':'/')
  await page.getByLabel('Говорить').click()
  await expect(page.getByLabel('Завершить запись')).toBeVisible()
  await page.waitForSelector('body[data-clip=done]')
  await page.getByLabel('Завершить запись').click()
  if(projection) {
    const modal=page.getByRole('dialog')
    await expect(modal.locator('h1')).toHaveText('Дарио Амодеи',{timeout:15000})
    await expect(modal.locator('.facts .lit')).toBeVisible({timeout:180000})
    await modal.getByText('Остановить').click()
    await expect(modal.getByText('Озвучить справку')).toBeVisible()
    await page.keyboard.press('Escape')
    await expect(modal).toHaveCount(0)
    return
  }
  await expect(page.locator('.transcript')).toContainText('состояние компьютера',{timeout:15000})
  await expect(page.locator('.speaking.core, .hint.error')).toBeVisible({timeout:250000})
  await expect(page.locator('.status')).toHaveText('Говорю')
  await page.getByLabel('Остановить').click()
  await expect(page.locator('.status')).toHaveText('Готов')
})
