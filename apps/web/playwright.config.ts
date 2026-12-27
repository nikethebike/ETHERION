import {defineConfig} from '@playwright/test'
export default defineConfig({
  testDir: './tests',
  use: {channel:'msedge',baseURL:'http://127.0.0.1:5180',viewport:{width:1280,height:800}},
  workers:1
})
