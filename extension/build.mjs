import { build } from 'esbuild'
import { cpSync, mkdirSync, rmSync } from 'node:fs'

const outDir = new URL('./dist/', import.meta.url)
rmSync(outDir, { recursive: true, force: true })
mkdirSync(outDir, { recursive: true })

const common = {
  bundle: true,
  format: 'iife',
  target: 'chrome110',
  legalComments: 'none',
}

await build({ ...common, entryPoints: ['src/popup.ts'], outfile: 'dist/popup.js' })
await build({ ...common, entryPoints: ['src/worker.ts'], outfile: 'dist/worker.js' })
await build({ ...common, entryPoints: ['src/extract-injected.ts'], outfile: 'dist/extract-injected.js' })
cpSync('manifest.json', 'dist/manifest.json')
cpSync('popup.html', 'dist/popup.html')

console.log('extension built to dist/')
