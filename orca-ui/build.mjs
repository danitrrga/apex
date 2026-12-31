// Bundles the sidebar's React app (src/) into ../orca/panel/panel.js and panel.css, the files the plugin's panel/index.html loads. Orca does
// not bundle and a panel frame has no network, so the built files are committed: `npm ci && npm run build` here after a change under src/
// or ../orca/src/model.ts. This folder is apart from the plugin's because Orca counts every file of a plugin folder, node_modules included.
// `--check` builds into a temp folder and fails when the committed files differ; the job `Sidebar` of the checks runs it.
import { build } from 'esbuild'
import { mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

const check = process.argv.includes('--check')
// A panel frame has no network and no font of its own, so a font travels inside the style sheet.
const loader = { '.woff2': 'dataurl' }

if (process.argv.includes('--preview')) {
  // The sidebar on sample data (preview/), into dist/, for working on the look outside Orca.
  await build({ entryPoints: { preview: 'preview/preview.tsx' }, outdir: 'dist', loader, bundle: true, format: 'iife', platform: 'browser',
    target: ['chrome120'], jsx: 'automatic', define: { 'process.env.NODE_ENV': '"production"' }, logLevel: 'info' })
  writeFileSync('dist/preview.html', '<!doctype html><html lang="en"><head><meta charset="utf-8"><title>apex sidebar preview</title>' +
    '<link rel="stylesheet" href="preview.css"></head><body><div id="root"></div><script src="settled.js"></script><script src="preview.js"></script></body></html>\n')
  console.log('dist/preview.html?tab=wave|plan|prs|activity&theme=dark|light&width=380')
  process.exit(0)
}
const PANEL = join('..', 'orca', 'panel')
const out = check ? mkdtempSync(join(tmpdir(), 'apex-panel-')) : PANEL

await build({
  entryPoints: { panel: 'src/main.tsx' },
  outdir: out,
  loader,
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
  // Every file of both folders, so that a new one of the build cannot go unseen. index.html alone is written by hand.
  const files = (folder) => readdirSync(folder).filter((f) => f !== 'index.html')
  const built = files(out)
  const committed = files(PANEL)
  const stale = [
    ...built.filter((f) => !committed.includes(f)).map((f) => `${f} is missing`),
    ...committed.filter((f) => !built.includes(f)).map((f) => `${f} is too many`),
    ...built.filter((f) => committed.includes(f) && !readFileSync(join(out, f)).equals(readFileSync(join(PANEL, f)))).map((f) => `${f} differs`)
  ]
  rmSync(out, { recursive: true, force: true })
  if (stale.length) {
    console.error(`../orca/panel is stale against a fresh build: ${stale.join(', ')}; run npm run build and commit`)
    process.exit(1)
  }
  console.log(`../orca/panel matches a fresh build (${built.length} files)`)
  if (!built.length) process.exit(1)
}
