// node tools/readme-tree.mjs : brings the picture of the docs (src/way.ts) into the README of the repository, with the list that says the same.
// A picture on GitHub loads no font and no stylesheet, so here each letter is drawn as its outline and the rules of the design system stand inside.
// It writes docs/tree-*.svg and what is between the two `tree` comments of README.md.
// node tools/readme-tree.mjs --check : writes nothing, and says which of them is no longer the same as in the docs.
import { existsSync, readFileSync, writeFileSync } from 'node:fs'
import { stripTypeScriptTypes } from 'node:module'
import * as hb from 'harfbuzzjs'
import woff2 from 'wawoff2'

const [flag, ...more] = process.argv.slice(2)
if (more.length || (flag && flag !== '--check')) { console.error('readme-tree: only --check, or nothing'); process.exit(2) }

const at = path => new URL(`../${path}`, import.meta.url)
const read = path => readFileSync(at(path), 'utf8').replaceAll('\r\n', '\n')
const design = 'node_modules/plasma-webpage/src/design-system/'
const [css, page, readme] = [`${design}system.css`, 'src/content/docs/apex/what-apex-is.md', '../../README.md'].map(read)

// way.ts and the icons it takes from Plasma, as one module
const code = stripTypeScriptTypes(read('src/way.ts').replace(/^import .*icons'.*$/m, () => read('node_modules/plasma-webpage/src/icons.ts')))
const { way } = await import(`data:text/javascript;base64,${Buffer.from(code).toString('base64')}`)

// the rules of the picture in the design system: the colours and the lines go into the picture, the font of a text is used to draw it
const rules = [...css.matchAll(/(\.way [^{}]+)\{([^}]*)\}/g)].map(([, name, body]) => [name.replaceAll('.way ', '').replace(/\btext\b/g, '.t'), body.split(';')])
const look = rules.map(([name, body]) => [name, body.filter(one => /^(fill|stroke)/.test(one)).join(';')]).filter(([, body]) => body).map(([name, body]) => `${name}{${body}}`).join('')
const colours = part => [...css.match(part)[1].matchAll(/--(?:ground|raise-\d|line|line-2|ink|ink-\d|solid|on-solid):[^;]+/g)].map(([one]) => one.trim()).join(';')
// The picture itself has both grounds: GitHub changes the media of a <source> that names a theme, and drops a width that stands beside it. The logo is white, so it is turned round on the light one.
if (!look.includes('.card.you{')) throw new Error('the rules of the picture were not found in the design system')
const grounds = `:root{${colours(/:root\{([^}]*)\}/)}}@media (prefers-color-scheme:light){:root{${colours(/\n\.light\{([^}]*)\}/)}}image{filter:invert(1)}}`

const files = { sans: 'geist-latin-wght-normal.woff2', mono: 'geist-mono-latin-wght-normal.woff2' }
const faces = {}
for (const [name, file] of Object.entries(files)) faces[name] = new hb.Face(new hb.Blob(await woff2.decompress(readFileSync(at(`${design}fonts/${file}`)))))

/** The outlines of a text, in the units of its font; `letters` keeps each outline once. */
function outline(words, names, x, y, anchor, letters) {
  const font = { spacing: 0 }
  for (const [name, body] of rules) {
    if (!/^\.t(\.\w+)*$/.test(name) || !name.split('.').slice(2).every(one => names.includes(one))) continue
    for (const one of body) {
      const [, weight, size, family] = one.match(/^font:(\d+) ([\d.]+)px var\(--(\w+)\)/) ?? []
      if (size) Object.assign(font, { weight, size, family })
      else if (one.startsWith('font-size:')) font.size = parseFloat(one.slice(10))
      else if (one.startsWith('font-weight:')) font.weight = one.slice(12)
      else if (one.startsWith('letter-spacing:')) font.spacing = parseFloat(one.slice(15))
    }
  }
  if (!font.size || !font.weight || !faces[font.family]) throw new Error(`the design system gives no font for "${words}"`)
  if (words.includes('&')) throw new Error(`"${words}" has a character written as a code, which would be drawn as it stands`)
  const face = faces[font.family]
  const cut = new hb.Font(face)
  cut.setVariations([new hb.Variation('wght', +font.weight)])
  const line = new hb.Buffer()
  line.addText(words)
  line.guessSegmentProperties()
  hb.shape(cut, line)
  const places = line.getGlyphPositions()
  const k = font.size / face.upem
  let pen = 0
  const drawn = line.getGlyphInfos().map(({ codepoint }, n) => {
    const path = cut.glyphToPath(codepoint)
    const from = pen + places[n].xOffset
    pen += places[n].xAdvance + font.spacing * face.upem
    if (!path) return ''
    if (!letters.has(path)) letters.set(path, `g${letters.size}`)
    return `<use href="#${letters.get(path)}" x="${Math.round(from)}"/>`
  }).join('')
  const start = x - { start: 0, middle: pen / 2, end: pen }[anchor] * k
  return `<g class="t ${names.join(' ')}" transform="translate(${+start.toFixed(2)} ${y}) scale(${+k.toFixed(5)} ${-k.toFixed(5)})">${drawn}</g>`
}

const made = {}
const logo = `data:image/webp;base64,${readFileSync(at('public/apex/logo-small.webp')).toString('base64')}`
for (const [name, room, svg] of [['wide', 24], ['narrow', 8]].map((one, k) => [...one, way('').match(/<svg.*?<\/svg>/gs)[k]])) {
  const letters = new Map()
  const inside = svg.replace(/^<svg[^>]*>|<\/svg>$/g, '').replace('/apex/logo-small.webp', logo)
    .replace(/<text class="([^"]*)" x="([^"]*)" y="([^"]*)" text-anchor="(\w+)">(.*?)<\/text>/g, (_, names, x, y, anchor, words) => outline(words, names.split(' ').filter(Boolean), +x, y, anchor, letters))
  if (inside.includes('<text')) throw new Error('a text of way.ts was not drawn')
  if (/href="[^#d]/.test(inside)) throw new Error('the picture loads a file, which GitHub does not show')
  const [width, height] = svg.match(/viewBox="0 0 (\d+) (\d+)"/).slice(1).map(size => +size + 2 * room)
  made[`docs/tree-${name}.svg`] = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${-room} ${-room} ${width} ${height}" width="${width}" height="${height}"><!-- made from apps/webpage/src/way.ts by tools/readme-tree.mjs --><style>${grounds}${look}</style><defs>${[...letters].map(([path, id]) => `<path id="${id}" d="${path}"/>`).join('')}</defs><rect x="${-room}" y="${-room}" width="${width}" height="${height}" fill="var(--ground)"/>${inside}</svg>\n`
}

const block = `<!-- tree: made by \`pnpm readme-tree\` in apps/webpage -->
<p align="center"><a href="https://apex.danitrrga.com/docs/what-apex-is/"><picture>
  <source media="(max-width: 900px)" srcset="docs/tree-narrow.svg">
  <img src="docs/tree-wide.svg" alt="A piece of work on its way through Apex, drawn as a tree: talk, check and plan, build, review and merge. The list below says the same steps in words.">
</picture></a></p>

<details>
<summary>The same steps in words</summary>

${page.match(/<!-- picture: way -->\n([\s\S]*?)<!-- \/picture -->/)[1].trim()}

</details>
<!-- /tree -->`
const place = /<!-- tree: [\s\S]*?<!-- \/tree -->/
if (!place.test(readme)) throw new Error('README.md has no place for the tree: `<!-- tree: -->` and `<!-- /tree -->`')
made['README.md'] = readme.replace(place, () => block)

const old = Object.keys(made).filter(file => !existsSync(at(`../../${file}`)) || read(`../../${file}`) !== made[file])
if (flag) {
  for (const file of old) console.log('OLD', file)
  console.log(old.length ? 'the README does not show the tree of the docs: run `pnpm readme-tree` in apps/webpage and commit what it writes' : 'the README shows the tree of the docs')
  process.exit(old.length ? 1 : 0)
}
for (const file of old) writeFileSync(at(`../../${file}`), made[file])
console.log(old.length ? `written: ${old.join(', ')}` : 'nothing to write')
