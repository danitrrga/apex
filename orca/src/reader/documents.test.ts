// What a person sees in the list, read from a toy project written by hand.
// Seen red with a given-up heal read as cancelled: `heal 02 = cancelled, want done`.
// Seen red with the phase's own plan read for the waves: `agents planned in 07.2 = 1, want 8`.
import assert from 'node:assert/strict'
import { mkdirSync, mkdtempSync, realpathSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join } from 'node:path'
import { after, test } from 'node:test'
import { documents } from './documents.ts'
import type { Doc, Home, Memory } from './inside.ts'

const top = realpathSync.native(mkdtempSync(join(tmpdir(), 'apex-documents-')))
after(() => rmSync(top, { recursive: true, force: true, maxRetries: 5 }))

function write(path: string, ...lines: string[]) {
  mkdirSync(dirname(path), { recursive: true })
  writeFileSync(path, lines.join('\n') + '\n')
}
const json = (path: string, value: unknown) => write(path, JSON.stringify(value))
const plan = (path: string, data: unknown, ...body: string[]) => write(path, '---', JSON.stringify(data, null, 1), '---', ...body)
const audit = (folder: string, ...rows: [string, string, string, string?][]) =>
  write(join(folder, 'audit.tsv'), 'date\tkind\tsha\tdetail\trc', ...rows.map(([date, kind, detail, rc]) => `${date}\t${kind}\tabc\t${detail}\t${rc ?? ''}`))
const cost = (folder: string, usd: number, unread: string[] = []) => json(join(folder, 'research', 'cost.json'), { total: { usd, unread } })
// built, not written: a literal date is a lint hit
const day = (month: number, date: number) => new Date(Date.UTC(2030, month - 1, date)).toISOString().slice(0, 10)
const when = (month: number, date: number, time = '10:00:00') => `${day(month, date)}T${time}Z`
const at = (month: number, date: number, time?: string) => Date.parse(when(month, date, time)) / 1000
const task = (id: string, wave: number, more: object = {}) => ({ id, wave, size: 'normal', depends_on: [], ...more })

const shop: Home = { id: 'shop', name: 'shop', main: join(top, 'shop').replaceAll('\\', '/') }
const docs = (...path: string[]) => join(shop.main, '.apex', ...path)
const v2 = (...path: string[]) => docs('milestones', 'v2', ...path)
const apexDir = (...path: string[]) => join(shop.main, '.git', 'apex', ...path)

write(join(shop.main, '.git', 'HEAD'), 'ref: refs/heads/main')
json(join(shop.main, '.claude', 'apex.json'), { agents: { executor: 'antigravity' }, models: { executor: { small: 'sonnet', normal: 'opus' } } })
write(docs('milestones', 'v1', 'milestone.md'), '# Milestone v1: <name>')
write(v2('milestone.md'), '# Milestone v2: The shop opens')

const checkout = v2('phases', '07-checkout-flow')
write(join(checkout, 'context.md'), '# Context: Checkout')
plan(join(checkout, 'plan.md'), {
  criteria: [{ id: 'C1', text: 'Five orders end paid. All of them.', measure: 'x' }, { id: 'C2', text: 'It never charges twice', measure: 'x' }],
  tasks: [task('T1', 1, { subphase: '07.1-basket' }), task('T2', 1, { subphase: '07.2-payment' })],
})
audit(checkout,
  [when(3, 1), 'stage', 'premortem'],
  [when(3, 2), 'stage', 'executing part 1'],
  [when(3, 2, '11:00:00'), 'round', 'one spent'])
const basket = join(checkout, '07.1-basket')
audit(basket, [when(3, 3), 'evidence', '{}', '1'], [when(3, 4), 'stage', 'phase-review'])
cost(basket, 1.5)
const payment = join(checkout, '07.2-payment')
plan(join(payment, 'plan.md'), {
  tasks: [
    task('T1', 1, { title: 'What the shop sees' }), task('T2', 1), task('T3', 1, { size: 'small' }), task('T4', 1, { size: 'big' }),
    task('T5', 2, { depends_on: ['T1', 'T2'] }), task('T6', 2), task('T7', 2), task('T8', 3),
  ],
}, '## Tasks', '### T2: Coming back after a crash', 'text')
cost(payment, 2.25)
plan(join(checkout, '07.3-dropped', 'plan.md'), { tasks: [task('T1', 1)] })
audit(join(checkout, '07.3-dropped'), [when(3, 2, '12:00:00'), 'stage', 'cancelled not needed'])

const orders = v2('phases', '04-first-orders')
write(join(orders, 'context.md'), '# Context: 04-first-orders')
plan(join(orders, 'plan.md'), { tasks: [task('T1', 1)] })
audit(orders, [when(2, 1), 'stage', 'executing'], [when(2, 5, '17:30:00'), 'stage', 'closed'])
cost(orders, 12.5)
const accounts = v2('phases', '05-accounts')
audit(accounts, [when(2, 2), 'stage', 'cancelled'])
cost(accounts, 3, ['orchestrator'])
mkdirSync(v2('phases', '09-later-work'), { recursive: true })
const half = v2('phases', '08-weekly-report')
for (const [name, priced] of [['08.1-a', true], ['08.2-b', false]] as const) {
  audit(join(half, name), [when(2, 2), 'stage', 'executing'])
  if (priced) cost(join(half, name), 1)
}

const heal = (name: string, ...lines: string[]) => write(v2('heal', name, 'status.md'), `# Status: ${name}`, ...lines)
heal('01-old-backlog', `Closed: ${day(4, 1)}`, 'Every issue is fixed.', 'Pull requests: 554, 555, example/other#71, example/other#1000000000000000000000', '', '## Done', 'Pull requests: 9')
heal('02-small-repairs', `Closed: ${day(4, 2)}`, 'Given up: not worth it.', '', 'Pull requests: 9')
heal('03-import', 'Pull requests: 9', '## Now')
const piece = v2('heal', '01-old-backlog', '33-search')
plan(join(piece, 'plan.md'), { tasks: [task('T1', 1)] })
cost(piece, 4)
audit(piece, [when(3, 30), 'stage', 'executing'])

write(docs('subprojects', 'web', 'milestones', 'v1', 'phases', '03-cart', 'context.md'), '# Context: The cart')

const bound = (session: string, phase_dir: string) => json(apexDir('sessions', `${session}.json`), { subproject: null, phase_dir })
bound('s-new', '.apex/milestones/v2/phases/07-checkout-flow')
bound('s-old', '.fwx/milestones/v2/phases/07-checkout-flow')
bound('s-new.budget', '.apex/milestones/v2/phases/07-checkout-flow')
bound('s-other', '.apex/milestones/v2/phases/04-first-orders')
json(apexDir('leads', 'milestones--v2--phases--07-checkout-flow.json'), {
  schema: 1, phase: 'milestones/v2/phases/07-checkout-flow', orca: 'chat-1', claude: 's-new', at: 1800000000,
})

const memory: Memory = { files: new Map(), transcripts: new Map(), answers: new Map() }
const read = () => documents([shop], memory)
const doc = (id: string): Doc => {
  const found = read().docs.find((d) => d.id === `shop:${id}`)
  assert.ok(found, `no row ${id}`)
  return found
}

test('each phase and heal with its name, its state and its day', () => {
  const rows: [string, string, Doc['state'], number | null][] = [
    ['v2/phase/04', 'First orders', 'done', at(2, 5, '17:30:00')],
    ['v2/phase/05', 'Accounts', 'cancelled', at(2, 2)],
    ['v2/phase/07', 'Checkout', 'active', null],
    ['v2/phase/08', 'Weekly report', 'todo', null],
    ['v2/phase/09', 'Later work', 'todo', null],
    ['v2/heal/01', 'Old backlog', 'done', at(4, 1, '12:00:00')],
    ['v2/heal/02', 'Small repairs', 'done', at(4, 2, '12:00:00')],
    ['v2/heal/03', 'Import', 'active', null],
    ['web/v1/phase/03', 'The cart', 'todo', null],
  ]
  assert.deepEqual(read().docs.map((d) => d.id).sort(), rows.map(([id]) => `shop:${id}`).sort())
  for (const [id, name, state, closed] of rows) {
    const got = doc(id)
    const [kind, num] = id.split('/').slice(-2)
    assert.equal(got.state, state, `${kind} ${num} = ${got.state}, want ${state}`)
    assert.deepEqual([got.kind, got.num, got.name, got.closed], [kind, num, name, closed], id)
  }
})

test('the milestones, the newest of each project and subproject current', () => {
  assert.deepEqual(read().milestones, [
    { id: 'shop:v1', project: 'shop', num: 'v1', name: null, current: false },
    { id: 'shop:v2', project: 'shop', num: 'v2', name: 'The shop opens', current: true },
    { id: 'shop:web/v1', project: 'shop', num: 'web/v1', name: null, current: true },
  ])
  assert.equal(doc('web/v1/phase/03').milestone, 'shop:web/v1')
  assert.equal(doc('v2/phase/07').folder, '.apex/milestones/v2/phases/07-checkout-flow')
})

test('the pull requests of a heal, from the line under the text of Closed, also in another repository', () => {
  assert.deepEqual(doc('v2/heal/01').prs, [{ repo: null, number: 554 }, { repo: null, number: 555 }, { repo: 'example/other', number: 71 }])
  assert.deepEqual(doc('v2/heal/02').prs, [], 'a line below a blank one does not count')
  assert.deepEqual(doc('v2/heal/03').prs, [], 'an open heal has no line yet')
})

test('the goals of a phase, not judged here', () => {
  assert.deepEqual(doc('v2/phase/07').goals, [
    { id: 'C1', text: 'Five orders end paid. All of them.', met: null },
    { id: 'C2', text: 'It never charges twice', met: null },
  ])
})

test('the planned waves of each part, from the plan of the part', () => {
  const parts = doc('v2/phase/07').parts
  assert.deepEqual(parts.map((p) => [p.num, p.name, p.stage]), [['07.1', 'Basket', 'phase-review'], ['07.2', 'Payment', null]])
  const agents = parts[1].waves.flatMap((w) => w.agents)
  assert.equal(agents.length, 8, `agents planned in 07.2 = ${agents.length}, want 8`)
  assert.deepEqual(parts[1].waves.map((w) => [w.n, w.agents.length]), [[1, 4], [2, 3], [3, 1]])
  assert.deepEqual(agents.map((a) => a.title).slice(0, 3), ['What the shop sees', 'Coming back after a crash', 'T3'])
  assert.deepEqual(agents.map((a) => a.model).slice(1, 4), ['opus', 'sonnet', null])
  assert.deepEqual(agents[4], {
    id: '07.2/T5', title: 'T5', role: 'build', harness: 'antigravity', model: 'opus', state: 'todo', needs: ['07.2/T1', '07.2/T2'],
    started: null, ended: null, asked: null, usd: null, result: null, beats: null,
  })
})

test('a phase without subphases is one part, a heal has its numbered pieces', () => {
  const [only, ...rest] = doc('v2/phase/04').parts
  assert.equal(rest.length, 0)
  assert.deepEqual([only.num, only.name, only.stage, only.waves[0].agents[0].id], [null, null, 'closed', '04/T1'])
  assert.deepEqual(doc('v2/heal/01').parts.map((p) => [p.num, p.name, p.waves[0].agents[0].id]), [['33', 'Search', '33/T1']])
  assert.deepEqual(doc('web/v1/phase/03').parts, [], 'nothing is planned yet')
})

test('the price: the phase’s own, else the sum when each part with a run has one', () => {
  const rows: [string, number | null, string][] = [
    ['v2/phase/04', 12.5, 'its own file'],
    ['v2/phase/07', 3.75, 'the sum of its parts'],
    ['v2/phase/05', null, 'a file that says something was not read'],
    ['v2/phase/08', null, 'a part with a run and no price'],
    ['v2/heal/01', 4, 'the sum of the pieces'],
    ['v2/heal/03', null, 'nothing to sum'],
  ]
  for (const [id, usd, why] of rows) assert.equal(doc(id).usd, usd, `${id}: ${why}`)
})

test('what happened in a phase and its parts, its stage and its first day', () => {
  const got = doc('v2/phase/07')
  assert.deepEqual([got.stage, got.stageAt, got.first], ['executing', at(3, 2), at(3, 1)])
  assert.deepEqual(got.events, [
    { at: at(3, 4), code: 'stage', part: '07.1', stage: 'phase-review' },
    { at: at(3, 3), code: 'checks', part: '07.1', ok: false },
    { at: at(3, 2), code: 'stage', stage: 'executing' },
    { at: at(3, 1), code: 'stage', stage: 'premortem' },
  ])
})

test('which chat was noted, and the sessions of Claude Code, each once', () => {
  const got = doc('v2/phase/07')
  assert.deepEqual(got.note, { orca: 'chat-1', claude: 's-new', at: 1800000000 })
  assert.deepEqual(got.sessions, ['s-new', 's-old'])
  assert.deepEqual([doc('v2/phase/04').note, doc('v2/phase/04').sessions], [null, ['s-other']])
})
