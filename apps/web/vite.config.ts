import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { cpSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'

const fonts = ['@fontsource-variable/manrope', '@fontsource-variable/inter', '@fontsource/ibm-plex-mono']
export default defineConfig({
  plugins: [vue(), {
    name: 'cesium-runtime',
    writeBundle(options) {
      const source='node_modules/cesium/Build/Cesium'
      const out=resolve(options.dir!, 'assets/cesium')
      for (const file of ['Cesium.js','Assets','Widgets','Workers','ThirdParty']) {
        cpSync(resolve(source,file),resolve(out,file),{recursive:true})
      }
      cpSync('node_modules/cesium/LICENSE.md',resolve(out,'LICENSE.md'))
      cpSync('node_modules/flag-icons/flags/4x3',resolve(options.dir!,'assets/flags'),{recursive:true})
    }
  }, {
    name: 'asset-licenses',
    generateBundle() {
      for (const pkg of ['flag-icons','three','d3-geo','d3-contour','d3-array','internmap','topojson-client','world-atlas','satellite.js','hls.js']) {
        this.emitFile({type:'asset', fileName:'assets/'+pkg+'-LICENSE.txt',
          source:readFileSync('node_modules/'+pkg+'/LICENSE'+(pkg==='satellite.js'?'.md':''),'utf8')})
      }
      for (const font of fonts) {
        this.emitFile({ type:'asset', fileName:'assets/'+font.split('/')[1]+'-LICENSE.txt',
          source:readFileSync('node_modules/'+font+'/LICENSE', 'utf8') })
      }
      for (const pkg of ['@mapbox/point-geometry','@mapbox/vector-tile','pbf']) {
        this.emitFile({type:'asset',fileName:'assets/'+pkg.split('/').pop()+'-LICENSE.txt',
          source:readFileSync('node_modules/'+pkg+'/LICENSE'+(pkg==='@mapbox/vector-tile'?'.txt':''),'utf8')})
      }
    }
  }],
  server: { host: '127.0.0.1', port: 5173, strictPort: true,
    proxy: { '/api': { target: 'http://127.0.0.1:5180', changeOrigin: true },
      '/radio/live/': { target:'http://127.0.0.1:5180', changeOrigin:true } } }
})
