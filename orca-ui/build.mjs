// Bundles the sidebar's React app (src/) into ../orca/panel/panel.js and panel.css, the files the plugin's panel/index.html loads. Orca does
// not bundle and a panel frame has no network, so the built files are committed: `npm ci && npm run build` here after a change under src/
// or ../orca/src/model.ts. This folder is apart from the plugin's because Orca counts every file of a plugin folder, node_modules included.
// `--check` builds into a temp folder and fails when the committed files differ (run it before a push: no CI job does yet).
import { build } from 'esbuild'
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

const check = process.argv.includes('--check')

if (process.argv.includes('--preview')) {
  // The sidebar on sample data (preview/), into dist/, for working on the look outside Orca.
  await build({ entryPoints: { preview: 'preview/preview.tsx' }, outdir: 'dist', bundle: true, format: 'iife', platform: 'browser',
    target: ['chrome120'], jsx: 'automatic', define: { 'process.env.NODE_ENV': '"production"' }, logLevel: 'info' })
  writeFileSync('dist/preview.html', '<!doctype html><html lang="en"><head><meta charset="utf-8"><title>apex sidebar preview</title>' +
    '<link rel="stylesheet" href="preview.css"></head><body><div id="root"></div><script src="preview.js"></script></body></html>\n')
  console.log('dist/preview.html?tab=wave|plan|prs|activity&theme=dark|light&width=380')
  process.exit(0)
}
const PANEL = join('..', 'orca', 'panel')
const out = check ? mkdtempSync(join(tmpdir(), 'apex-panel-')) : PANEL

await build({
  entryPoints: { panel: 'src/main.tsx' },
  outdir: out,
  bundle: true,
  format: 'iife',
  platform: 'browser',
  target: ['chrome120'],
  jsx: 'automatic',
  minify: true,
  legalComments: 'linked',
  define: { 'process.env.NODE_ENV': '"production"' },
  logLevel: check ? 'error' : 'info'
})

if (check) {
  const stale = ['panel.js', 'panel.css', 'panel.js.LEGAL.txt'].filter((f) => {
    try {
      return readFileSync(join(out, f), 'utf8') !== readFileSync(join(PANEL, f), 'utf8')
    } catch {
      return true
    }
  })
  rmSync(out, { recursive: true, force: true })
  if (stale.length) {
    console.error(`../orca/panel is stale: ${stale.join(', ')} differ from a fresh build; run npm run build and commit them`)
    process.exit(1)
  }
  console.log('../orca/panel matches a fresh build')
}
