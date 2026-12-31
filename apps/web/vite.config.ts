import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { cpSync, readFileSync, writeFileSync } from 'node:fs'
import { resolve } from 'node:path'

// Knockout in Cesium's classic bundle uses indirect eval to locate the window.
// Use the standard global object and keep the application's strict CSP.
function cesiumScript(){
  return readFileSync(resolve('node_modules/cesium/Build/Cesium/Cesium.js'),'utf8')
    .replaceAll('(0,eval)("this")','globalThis')
}
const fonts = ['@fontsource-variable/manrope', '@fontsource-variable/inter', '@fontsource/ibm-plex-mono']
export default defineConfig({
  plugins: [vue(), {
    name: 'cesium-runtime',
    configureServer(server){
      server.middlewares.use('/node_modules/cesium/Build/Cesium/Cesium.js',(_req,res)=>{
        res.setHeader('Content-Type','text/javascript')
        res.end(cesiumScript())
      })
    },
    writeBundle(options) {
      const source='node_modules/cesium/Build/Cesium'
      const out=resolve(options.dir!, 'assets/cesium')
      for (const file of ['Assets','Widgets','Workers','ThirdParty']) {
        cpSync(resolve(source,file),resolve(out,file),{recursive:true})
      }
      writeFileSync(resolve(out,'Cesium.js'),cesiumScript())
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
