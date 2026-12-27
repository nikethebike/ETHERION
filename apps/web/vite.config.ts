import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { readFileSync } from 'node:fs'

const fonts = ['@fontsource-variable/manrope', '@fontsource-variable/inter', '@fontsource/ibm-plex-mono']
export default defineConfig({
  plugins: [vue(), {
    name: 'font-licenses',
    generateBundle() {
      for (const font of fonts) {
        this.emitFile({ type:'asset', fileName:'assets/'+font.split('/')[1]+'-LICENSE.txt',
          source:readFileSync('node_modules/'+font+'/LICENSE', 'utf8') })
      }
    }
  }],
  server: { host: '127.0.0.1', port: 5173, strictPort: true,
    proxy: { '/api': { target: 'http://127.0.0.1:5180', changeOrigin: true } } }
})
