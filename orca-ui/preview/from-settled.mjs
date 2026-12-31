// Reads the data of the settled page and writes it in the shape of the reader, one case for each of its states.
//   node preview/from-settled.mjs <settled page> --out dist/settled.js    as it is, to compare beside the page; never committed
//   node preview/from-settled.mjs <settled page> --neutral                preview/cases.json, with invented names
// The settled page holds names of real work, so without --neutral the file may only go into dist/, which git ignores.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { dirname, join, resolve, sep } from 'node:path'

const [page, mode, out] = process.argv.slice(2)
const neutral = mode === '--neutral'
const dist = join(import.meta.dirname, '..', 'dist') + sep
if (!page || (!neutral && !(mode === '--out' && out && resolve(out).startsWith(dist)))) {
  console.error('usage: from-settled.mjs <settled page> (--out dist/<file> | --neutral)')
  process.exit(2)
}

const html = readFileSync(page, 'utf8')
const manifest = JSON.parse(html.match(/id="settled-manifest">(.*?)<\/script>/s)[1])
/** The value written as JSON after `name=` in the page's code. */
function constant(name) {
  const from = html.indexOf(`${name}=`, html.lastIndexOf('<script>')) + name.length + 1
  if (from <= name.length) throw new Error(`no ${name} in ${page}`)
  let depth = 0
  let text = false
  for (let i = from; i < html.length; i++) {
    const c = html[i]
    if (text) {
      if (c === '\\') i++
      else if (c === '"') text = false
    } else if (c === '"') text = true
    else if (c === '{' || c === '[') depth++
    else if ((c === '}' || c === ']') && !--depth) return JSON.parse(html.slice(from, i + 1))
  }
  throw new Error(`${name} does not end`)
}
const D = constant('const D')
const ST = constant('const ST')

// Invented text of about the same length, the same for the same original, so that what is long stays long.
const WORDS = 'the list of names a small step for each part and what it keeps when nothing answers so that every row holds its place'.split(' ')
const invented = new Map()
function free(text) {
  if (!neutral || !text) return text
  if (!invented.has(text)) {
    let n = invented.size * 7 + 3
    let made = `Sample ${invented.size + 1}`
    while (made.length < text.length) made += ` ${WORDS[n++ % WORDS.length]}`
    invented.set(text, made.slice(0, Math.max(made.indexOf(' ', 7) + 3, text.length)).trimEnd())
  }
  return invented.get(text)
}

const seconds = (text) => [...(text ?? '').matchAll(/(\d+)([dhms])/g)].reduce((sum, [, n, unit]) => sum + n * { d: 86400, h: 3600, m: 60, s: 1 }[unit], 0)
/** The last time before `now` that the owner's clock showed `HH:MM`. */
function timeOf(clock, now) {
  const [hours, minutes] = clock.split(':').map(Number)
  const at = new Date(now * 1000).setHours(hours, minutes, 0, 0) / 1000
  return at > now ? at - 86400 : at
}

const ROLE = { build: 'build', review: 'review', shield: 'security', check: 'check', fix: 'fix' }
const STATE = { failed: 'failed', asking: 'asking', working: 'working', todo: 'todo', done: 'done', stopped: 'stopped' }
/** The dots of an agent. For the file that is committed, within its size: of one that is done its first, middle and last, of another one in
 * four and the last. */
const beatsOf = (a) => sampled(a.beats).filter((t, i, all) => !neutral || i === all.length - 1 ||
  (a.state === 'done' ? i === 0 || i === all.length >> 1 : i % 4 === 0))
/** At most 48 over the whole life of the agent, as `money.ts` of the reader samples them. */
function sampled(times) {
  if (times.length <= 48) return times
  const step = (times.at(-1) - times[0]) / 48 || 1
  const first = new Map()
  for (const t of times) {
    const n = Math.min(47, Math.floor((t - times[0]) / step))
    if (!first.has(n)) first.set(n, t)
  }
  return [...first.values()]
}
const colsOf = (v) => (v.subs ? v.subs.flatMap((s) => s.cols) : v.cols).flatMap((c) => c.agents).filter((a) => !a.stage)

function agentOf(a) {
  const [, n, word] = a.result?.match(/^(\d+) (commit|finding)/) ?? []
  return {
    id: a.id, title: a.kind === 'build' ? free(a.title) : `r1-${a.id}`, role: ROLE[a.kind], harness: null, model: a.model ?? null,
    state: STATE[a.state], needs: a.deps ?? [], started: a.start ?? null, ended: a.end ?? null, asked: a.asked ?? null, usd: a.usd ?? null,
    result: word ? { [`${word}s`]: Number(n) } : null, beats: a.beats?.length ? beatsOf(a) : null,
  }
}

function partOf(num, name, cols) {
  const count = { review: 0, fix: 0 }
  const steps = cols.filter((c) => c.agents.some((a) => !a.stage)).map((c) => {
    const kind = c.stage.toLowerCase()
    return { kind, n: kind === 'build' ? Number(c.label.match(/\d+/)?.[0] ?? 1) : ++count[kind], agents: c.agents.filter((a) => !a.stage).map(agentOf) }
  })
  const states = steps.flatMap((s) => s.agents.map((a) => a.state))
  const state = states.every((s) => s === 'done') ? 'done' : states.every((s) => s === 'todo') ? 'todo' : 'active'
  return { num, name, state, steps }
}

function doing(line) {
  const wave = line?.match(/^(?:([\d.]+) )?wave (\d+) of (\d+)$/i)
  if (wave) return { step: 'wave', n: Number(wave[2]), of: Number(wave[3]), part: wave[1] ?? null }
  if (/^Starts/.test(line)) return { step: 'start', n: null, of: null, part: null }
  if (/^Review/.test(line)) return { step: 'review', n: null, of: null, part: null }
  return null
}

function eventOf([clock, text], v, agents) {
  const at = timeOf(clock, v.now)
  const failed = text.match(/^(.*) failed$/)
  if (failed) return { at, code: 'failed', agent: (agents.find((a) => a.title === failed[1]) ?? agents[0])?.id }
  const step = text.match(/^(?:([\d.]+) )?(Wave|Review|Fix) ?(\d*) (started|ended)$/)
  if (step) {
    const [, part, kind, n, how] = step
    return { at, code: `${kind.toLowerCase()}-${how}`, ...(part ? { part } : {}), n: Number(n || 1) }
  }
  return { at, code: 'stage', stage: 'closed' }
}

const STAGE = { 2: 'executing', 3: 'reviewing', 5: 'closed' }
const LEAD = { asking: 'waiting', working: 'working', paused: 'paused', idle: 'idle', failed: 'stopped', done: 'done' }
const url = (number) => `https://example.com/pull/${number}`

function itemOf(key, v) {
  const parts = v.subs
    ? v.subs.map((s) => partOf(s.num, free(s.name), s.cols))
    : [partOf(null, null, v.cols)]
  // the reader gives a phase with one subphase a part without a number
  if (parts.length === 1) Object.assign(parts[0], { num: null, name: null })
  const agents = colsOf(v)
  const gate = v.gate ?? {}
  // with subphases, each pull request is that of its subphase and carries its name; else the phase has the one before its merge
  const [mine, how, title] = gate.pr ?? []
  const several = parts.length > 1
  const open = several ? v.subs[v.at] : null
  const listed = several
    ? v.subs.filter((sub, i) => sub.pr).map((sub) => {
      const i = v.subs.indexOf(sub)
      const done = parts[i].state === 'done'
      return [sub.pr, v.stage === 5 || (done && !sub.wait) ? 'merged' : 'open', sub.name, sub.num]
    })
    : mine ? [[mine, how, title, null]] : []
  const prs = listed.map(([number, state, name, part]) => {
    const theirs = !!v.yours?.includes(number)
    const merged = state.startsWith('merged')
    return {
      number: Number(number.slice(1)), title: free(name), url: url(number.slice(1)), state: merged ? 'merged' : 'open', part,
      merged_at: merged ? (state.length > 7 ? timeOf(state.slice(7), v.now) : v.now - 3600) : null, owner_merges: theirs,
      since: theirs ? v.now - seconds(v.orc.t) : null,
      checks: gate.checks && !merged && part === (open?.num ?? null) ? { passed: gate.checks - (gate.bad ?? 0), failed: gate.bad ?? 0, total: gate.checks } : null,
    }
  })
  const total = Object.values(v.price).reduce((a, b) => a + b, 0)
  return {
    id: `sample/${v.milestone}/${v.num}`, project: 'sample', kind: 'phase', num: v.num, name: free(v.name), stage: STAGE[v.stage], started: v.started,
    ended: v.ended ?? null,
    lead: {
      session: null, model: v.orc.model ?? null, state: LEAD[v.orc.state],
      since: v.orc.t ? v.now - seconds(v.orc.t) : null, doing: doing(v.orc.now),
    },
    cost: {
      usd: v.usd ?? null,
      by: { plan: v.price.plan, lead: v.price.orc, build: v.price.build, review: v.price.review, fix: v.price.fix }, unpriced: [],
    },
    goals: (gate.goals ?? []).map(([text, met], i) => ({ id: `G${i + 1}`, text: free(text), met: met === null ? null : met === 'done' })),
    commits: gate.commits ?? null,
    findings: gate.find ? { found: gate.find.length, fixed: gate.find.filter((f) => f === 'working').length } : null,
    prs, parts,
    events: (v.ev ?? []).map((e) => eventOf(e, v, agents)),
  }
}

/** What the worker hears of each agent at work, beside the picture. */
function liveOf(v) {
  return Object.fromEntries(colsOf(v).filter((a) => a.state === 'working' && (a.now || a.steps?.length)).map((a) => [a.id, {
    steps: a.steps?.length ? a.steps.slice(-3).map(([clock, text]) => [timeOf(clock, v.now), free(text)]) : [[v.now, free(a.now)]],
    ticks: (a.beats ?? []).filter((t) => t > v.now - 300),
  }]))
}

const items = {}
const live = {}
for (const [key, v] of Object.entries(D)) {
  if (!v.orc) continue
  items[key] = itemOf(key, v)
  live[key] = liveOf(v)
}

const rowOf = (milestone, p) => ({
  id: `sample/${milestone}/${p.num}`, project: 'sample', kind: 'phase', num: p.num, name: free(p.name), state: p.state,
  closed: p.date ? Date.parse(`${p.date} 2026 12:00 UTC`) / 1000 : null, usd: p.usd ?? null, pieces: 0, prs: null,
})
const milestones = D.milestones.map((m) => ({ id: `sample/${m.id}`, project: 'sample', num: m.id, name: free(m.name) || null, current: false, rows: m.phases.map((p) => rowOf(m.id, p)) }))
// a milestone that only an item names still has its place above it
for (const v of Object.values(D)) if (v.orc && !milestones.some((m) => m.num === v.milestone)) milestones.push({ id: `sample/${v.milestone}`, project: 'sample', num: v.milestone, name: null, current: false, rows: [] })
const heals = D.heals.map((h) => ({
  id: `sample/heal/${h.num}`, project: 'sample', kind: 'heal', num: h.num, name: free(h.name), state: h.closed ? 'done' : 'active',
  closed: h.closed ? Date.parse(`${h.closed}T12:00:00Z`) / 1000 : null, usd: h.usd ?? null, pieces: h.num === '07' ? D.heal.subs.length : 0,
  prs: h.prs ? h.prs.map((p) => ({ number: p.n, title: free(p.t), url: url(p.n), merged_at: p.at })) : null,
}))

/** One state of the page: which item it shows and what is open. The others at work are the ones the page lists beside it. */
const states = manifest.states.map(({ id, label }) => {
  const { k, o } = ST[id]
  const v = D[k]
  const active = [...new Map([[k, v.num], ...v.active.map(([num, other]) => [other, num])])].filter(([key]) => items[key])
  return {
    id, label, key: k, at: v.now, light: !!o.light, since: v.stale ? v.now - seconds(v.stale) : null,
    active: active.map(([key]) => key),
    list: !!o.pick,
    open: { price: !!o.price, goals: !!o.goals, ...(o.g1 === undefined ? {} : { goal: `G${o.g1 + 1}` }), ...(o.side ? { side: o.side } : {}), ...(o.heal ? { heal: `sample/heal/${o.heal}` } : {}) },
  }
})

// An agent is written as a row under `agentKeys`: the names of its fields, said once, are a third of the file otherwise.
const agentKeys = Object.keys(Object.values(items)[0].parts[0].steps[0].agents[0])
for (const step of Object.values(items).flatMap((i) => i.parts).flatMap((p) => p.steps)) step.agents = step.agents.map((a) => agentKeys.map((k) => a[k]))
const cases = JSON.stringify({ agentKeys, milestones, heals, items, live, states })
const file = neutral ? join(import.meta.dirname, 'cases.json') : resolve(out)
const text = neutral ? `${cases}\n` : `window.SETTLED = ${cases}\n`
if (neutral && text.length > 200_000) {
  console.error(`cases.json would be ${text.length} bytes, over 200000`)
  process.exit(1)
}
mkdirSync(dirname(file), { recursive: true })
writeFileSync(file, text)
console.log(`${file}: ${states.length} states, ${Object.keys(items).length} items, ${text.length} bytes`)
