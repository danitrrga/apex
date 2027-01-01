// Seen red with only the newest run read: `agents of 07.1 = 2, want 7`.
// Seen red with a second try counted again: `agents of 07.1 = 8, want 7`.
// Seen red with a worker of a dead run taken as asking: `T2 = asking, want failed`.
// Seen red with only the newest findings file read: `goal C1 = not known, want met`.
// Seen red with a cut run taken as fine: `a cut run is bad; one that lives or is not known of is not`, [false, false, false].
// Seen red with `locked: []` taken as locked: actual { found: 4, fixed: 1 }, expected { found: 4, fixed: 2 }.
// Seen red with a part without a folder named by its bare slug: actual 'fix-that', expected 'Fix that'.
// Seen red with an agent of a done part left open: `planned, never had a worker`, actual 'todo', expected 'done'.
// Seen red with a merged pull request given the newest run of its branch: actual [[1, '07.2'], …], expected [[1, '07.1'], …].
import assert from 'node:assert/strict'
import { mkdirSync, mkdtempSync, realpathSync, rmSync, utimesSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join } from 'node:path'
import { after, test } from 'node:test'
import type { Doc, DocPart, Memory } from './inside.ts'
import { pulls } from './pulls.ts'
import { findRuns, readItem } from './runs.ts'
import type { Agent, Part } from './shape.ts'

const top = realpathSync.native(mkdtempSync(join(tmpdir(), 'apex-runs-'))).replaceAll('\\', '/')
after(() => rmSync(top, { recursive: true, force: true, maxRetries: 5 }))

function write(path: string, content: string, mtime?: number) {
  mkdirSync(dirname(path), { recursive: true })
  writeFileSync(path, content)
  if (mtime) utimesSync(path, mtime, mtime)
}

// two repositories as git's files describe them: the project `shop`, and another one that runs also lie in
const shop = `${top}/shop`
const lib = `${top}/lib`
for (const repo of [shop, lib]) write(`${repo}/.git/HEAD`, 'ref: refs/heads/master\n')
const homes = [{ id: 'shop', name: 'shop', main: shop }]

const PHASE = '.apex/milestones/v1/phases/07-checkout'
const HEAL = '.apex/milestones/v1/heal/02-cleanup'
const OLD = '.apex/milestones/v1/phases/03-old'

const planned = (part: string, unit: string): Agent => ({
  id: `${part}/${unit}`, title: `title of ${unit}`, role: 'build', harness: 'claude', model: 'sonnet', state: 'todo', needs: [],
  started: null, ended: null, asked: null, usd: null, result: null, beats: null,
})
const part = (folder: string, num: string | null, stage: string | null, waves: string[][] = []): DocPart => ({
  num, name: num && `name of ${num}`, folder, stage, stageAt: null,
  waves: waves.map((units, i) => ({ n: i + 1, agents: units.map((u) => planned(num ?? '07', u)) })),
})
const doc = (kind: 'phase' | 'heal', num: string, folder: string, state: Doc['state'], parts: DocPart[]): Doc => ({
  id: `shop:v1/${kind}/${num}`, project: 'shop', kind, num, name: num, state, closed: null, usd: null, milestone: 'shop:v1', home: homes[0],
  folder, stage: null, stageAt: null, first: null, parts, dropped: [], events: [], prs: [], note: null, sessions: [],
  goals: ['C1', 'C2', 'C3'].map((id) => ({ id, text: id, met: null })),
})

const sixteen = Array.from({ length: 16 }, (_, i) => `T${i + 1}`)
const checkout = doc('phase', '07', PHASE, 'active', [
  part(`${PHASE}/07.1-cart`, '07.1', 'executing'),
  part(`${PHASE}/07.2-pay`, '07.2', 'executing'),
  part(`${PHASE}/07.3-mail`, '07.3', 'planning', [sixteen, ['T17']]),
  part(`${PHASE}/07.4-tax`, '07.4', 'executing'),
])
const cleanup = doc('heal', '02', HEAL, 'done', [part(`${HEAL}/05-search`, '05', null), part(`${HEAL}/24-never`, '24', null)])
const old = doc('phase', '03', OLD, 'done', [part(`${OLD}/03.1-a`, '03.1', 'closed', [['T1']]), part(`${OLD}/03.2-b`, '03.2', 'planning', [['T1']])])
const docs = [checkout, cleanup, old]

type Try = Record<string, unknown>
/** A worker as `apex wave run` records it: released with `done` unless a field says otherwise. */
const worker = (unit: string, more: Try = {}): Try => ({
  unit, role: 'executor', agent: 'claude', model: 'sonnet', state: 'succeeded', released: true, line: 'done r.json commits=3', started: 0,
  attempt: 1, asking: null, ask_since: null, worktree: `${top}/wt/${unit}`, report: null, ...more,
})
const reviewer = (unit: string, more: Try = {}) => worker(unit, { role: 'reviewer', line: 'reviewed r.json findings=2', ...more })
const waves = (...lists: string[][]) => lists.map((units, i) => ({ n: i + 1, tasks: units.map((id) => ({ id })) }))

type Given = {
  repo?: string; dir?: string; branch?: string; state?: string; step?: string; started: number; last?: number
  args?: Try; flags?: Try; workers?: Try[]; files?: Record<string, unknown>
}
/** A run folder in the Apex folder of `repo`, as the program leaves it. */
function run(id: string, g: Given) {
  const repo = g.repo ?? shop
  const folder = `${repo}/.git/apex/runs/${id}`
  const workers = Object.fromEntries((g.workers ?? []).map((w) => [`${w.unit}/${w.attempt}`, { ...w, started: w.started || g.started + 1 }]))
  const state = {
    run: id, branch: g.branch ?? `apex/v1-07-${id}`, part_dir: g.dir ?? `${shop}/${PHASE}`, state: g.state ?? 'done', step: g.step ?? 'start',
    started: g.started + 0.7, args: g.args ?? {}, flags: g.flags ?? {}, workers,
  }
  for (const [name, content] of Object.entries(g.files ?? {})) write(`${folder}/${name}`, JSON.stringify(content))
  write(`${folder}/state.json`, JSON.stringify(state), g.last ?? g.started + 500)
  return folder
}

// 07.1: a run that failed, and a later one that only fixed and reviewed
const report = `${top}/before-the-rename/runs/a/reports/T1/report.json`
const a = run('a', {
  dir: `${shop}/${PHASE}/07.1-cart`.replaceAll('/', '\\'), state: 'failed', started: 1000, args: { waves: waves(['T1', 'T2'], ['T3']), done: [] },
  workers: [
    worker('T1', { report }),
    worker('T2', { line: 'failed: broke', state: 'failed' }),
    worker('T2', { attempt: 2 }),
    worker('T3', { started: 1100 }),
    reviewer('r1', { started: 1200 }),
    reviewer('r1-sec', { role: 'security-reviewer', started: 1201 }),
  ],
})
write(`${a}/reports/T1/report.json`, '{}', 1050)
run('b', {
  repo: lib, dir: `${shop}/${PHASE}/07.1-cart`, state: 'active', step: 'review', started: 2000,
  flags: { orchestrator: 'orca_session_id:chat-1' }, args: { fix: { findings: [] }, waves: waves(['T1', 'T2'], ['T3']), done: [] },
  workers: [worker('fix', { started: 2001 }), reviewer('r1', { released: false, line: null, state: null, started: 2100 })],
})

// 07.2: its run was cut while a worker had a question
run('c', {
  dir: `${shop}/${PHASE}/07.2-pay`, state: 'active', step: 'wave 1', started: 3000, args: { waves: waves(['T1', 'T2'], ['T3', 'T4']), done: ['T3'] },
  workers: [worker('T1'), worker('T2', { released: false, line: null, state: null, asking: 3100, ask_since: 3100 })],
})

// 07.4: five rounds of review, a Gemini seat at its usage limit that Claude stood in for, and one that is still stopped
run('d', {
  dir: `${shop}/${PHASE}/07.4-tax`, state: 'active', step: 'wave 2', started: 4000, args: { waves: waves(['T1'], ['T2']), done: [] },
  workers: [
    worker('T1'),
    reviewer('r1-review', { agent: 'antigravity', model: 'gemini', state: 'stopped', line: 'failed: usage limit', started: 4010 }),
    reviewer('r1-review', { attempt: 2, started: 4011 }),
    ...[1, 2, 3, 4].flatMap((k) => [
      reviewer(`r${k}`, { started: 4000 + k * 20 }),
      worker(`fix-${k}`, { started: 4000 + k * 20 + 10 }),
    ]),
    reviewer('r5', { released: false, line: null, state: null, asking: 4300, ask_since: 4300.9, started: 4200 }),
    reviewer('r5-review', { agent: 'antigravity', model: 'gemini', released: false, state: 'stopped', line: null, started: 4201 }),
  ],
})

// the close of the whole phase: two passes, the second names only what was still open
const findings = (criteria: Record<string, string>, items: string[] = [], routes: Record<string, string> = {}) => ({
  step: 'findings', result: { criteria: Object.entries(criteria).map(([id, met]) => ({ id, met })), items: items.map((id) => ({ id, severity: 'high' })), routes },
})
run('07-checkout-close-abc-1', {
  state: 'done', started: 5000, args: { from: 'close', waves: [], done: [] },
  workers: [reviewer('r1')],
  files: {
    '1-review.json': { step: 'review', result: {} },
    '2-findings.json': findings({ C1: 'yes', C2: 'no', C3: 'unproven' }, ['F1', 'F2', 'F3', 'F4'], { F1: 'fix', F2: 'consider', F3: 'fix', F4: 'fix' }),
    '3-integrate.json': { step: 'integrate', args: { findings: ['F1'] }, result: { ok: true } },
    // two merges that failed, one held by a live agent and one by nobody, and a later one that brought no finding of its own
    '4-integrate.json': { step: 'integrate', args: { findings: ['F4'] }, result: { ok: false, locked: [{ branch: 'x' }] } },
    '5-integrate.json': { step: 'integrate', args: { findings: ['F3'] }, result: { ok: false, locked: [] } },
    '6-integrate.json': { step: 'integrate', args: { findings: [] }, result: { ok: true } },
    '10-findings.json': findings({ C2: 'yes' }),
  },
})

// a heal: a run from before the rename, and one whose folder was temporary, on a branch named after another piece
run('old-name', { dir: `${shop}/.fwx/milestones/v1/heal/02-cleanup/05-search`, branch: 'fwx/v1-heal-02-05', started: 100 })
run('temporary', { dir: `${top}/tmp/x/15-fix-that`, branch: 'apex/v1-heal-02-10-other', started: 200 })
// nobody's: a phase that is gone, another project's phase under the same number, a heal nobody has, a temporary folder in another repository
run('gone', { dir: `${shop}/.apex/milestones/v1/phases/07-renamed`, branch: 'apex/v1-07-renamed', started: 10 })
run('foreign', { dir: `${lib}/${PHASE}`, branch: 'apex/v1-07-theirs', started: 11 })
run('unknown-heal', { dir: `${top}/tmp/y/01-x`, branch: 'apex/v1-heal-09-01', started: 12 })
run('elsewhere', { repo: lib, dir: `${top}/tmp/z/01-x`, branch: 'apex/v1-heal-02-01', started: 13 })
write(`${shop}/.git/apex/runs/half/state.json`, '{"run":')

const memory: Memory = { files: new Map(), transcripts: new Map(), answers: new Map() }
const alive = new Map([['b', true], ['c', false]])
const found = findRuns(homes, [shop, lib], docs, alive, memory)
const read = (d: Doc) => readItem(d, found.runs.filter((r) => r.item === d.id), 9000, memory)
const built = read(checkout)

const partOf = (parts: Part[], num: string | null) => parts.find((p) => p.num === num) as Part
const agents = (parts: Part[], num: string | null) => partOf(parts, num).steps.flatMap((s) => s.agents)
/** A part as a person reads it: each step with its agents and their states. */
const seen = (parts: Part[], num: string | null) =>
  partOf(parts, num).steps.map((s) => `${s.kind} ${s.n}: ${s.agents.map((x) => `${x.id.split('/').at(-1)} ${x.state}`).join(', ')}`)

test('the agents of all runs of a subphase, each once, by wave and round', () => {
  const n = agents(built.parts, '07.1').length
  assert.equal(n, 7, `agents of 07.1 = ${n}, want 7`)
  assert.deepEqual(seen(built.parts, '07.1'), [
    'build 1: T1 done, T2 done',
    'build 2: T3 done',
    'review 1: r1 done, r1-sec done',
    'fix 1: fix done',
    'review 2: r1 working',
  ])
  assert.deepEqual(agents(built.parts, '07.1').map((x) => x.id), [
    '07.1/T1', '07.1/T2', '07.1/T3', '07.1/a/r1', '07.1/a/r1-sec', '07.1/b/fix', '07.1/b/r1',
  ])
})

test('a worker of a dead run is not asking, and what it did not start stays to do or is done', () => {
  for (const [unit, want] of [['T1', 'done'], ['T2', 'failed'], ['T3', 'done'], ['T4', 'todo']]) {
    const got = agents(built.parts, '07.2').find((x) => x.id === `07.2/${unit}`)?.state
    assert.equal(got, want, `${unit} = ${got}, want ${want}`)
  }
})

test('five rounds of review, a seat that was stood in for, and one that stopped', () => {
  assert.deepEqual(seen(built.parts, '07.4'), [
    'build 1: T1 done',
    'build 2: T2 todo',
    'review 1: r1-review done, r1 done',
    'fix 1: fix-1 done',
    'review 2: r2 done',
    'fix 2: fix-2 done',
    'review 3: r3 done',
    'fix 3: fix-3 done',
    'review 4: r4 done',
    'fix 4: fix-4 done',
    'review 5: r5 asking, r5-review stopped',
  ])
  const r5 = agents(built.parts, '07.4').find((x) => x.id === '07.4/d/r5')
  assert.equal(r5?.asked, 4300)
})

test('a subphase that has not begun has its planned waves, sixteen agents in one', () => {
  const mail = partOf(built.parts, '07.3')
  assert.equal(mail.state, 'todo')
  assert.deepEqual(mail.steps.map((s) => [s.kind, s.n, s.agents.length]), [['build', 1, 16], ['build', 2, 1]])
  assert.ok(mail.steps.every((s) => s.agents.every((x) => x.state === 'todo')))
})

test('the parts in order, the run that judged the whole phase last', () => {
  assert.deepEqual(built.parts.map((p) => [p.num, p.name, p.state]), [
    ['07.1', 'name of 07.1', 'active'], ['07.2', 'name of 07.2', 'active'], ['07.3', 'name of 07.3', 'todo'],
    ['07.4', 'name of 07.4', 'active'], [null, null, 'active'],
  ])
})

test('the goals are what the closing passes said last of each, and the findings are counted', () => {
  for (const [id, want] of [['C1', true], ['C2', true], ['C3', false]] as const) {
    const words = (met: boolean | undefined) => (met === undefined ? 'not known' : met ? 'met' : 'not met')
    assert.equal(built.met[id], want, `goal ${id} = ${words(built.met[id])}, want ${words(want)}`)
  }
  assert.deepEqual(built.findings, { found: 4, fixed: 2, due: 3 })
  assert.equal(read(old).findings, null)
  assert.deepEqual(read(old).met, {})
})

test('when an agent ended, what it brought, where it works and for how long', () => {
  const [t1, t2] = agents(built.parts, '07.1')
  assert.equal(t1.ended, 1050, 'the time of the report in the run folder, not of the path the file names')
  assert.equal(t2.ended, 1500, 'released without a report: when its run was written last')
  assert.deepEqual(t1.result, { commits: 3 })
  assert.equal(t1.started, 1000)
  assert.deepEqual(built.places['07.1/T1'], { worktree: `${top}/wt/T1`, repo: shop, run: 'a', report: `${a}/reports/T1/report.json` })
  assert.equal(built.places['07.1/b/r1'].repo, lib)
  const of = (id: string) => built.work.filter((w) => w.agent === id).map((w) => [w.by, w.harness, w.from, w.to])
  assert.deepEqual(of('07.1/T2'), [['build', 'claude', 1000, 1500], ['build', 'claude', 1000, 1500]])
  assert.deepEqual(of('07.1/b/r1'), [['review', 'claude', 2000, 9000]])
  assert.deepEqual(of('07.1/b/fix'), [['fix', 'claude', 2000, 9000]])
  assert.deepEqual(of('07.2/T2'), [['build', 'claude', 3000, 3500]], 'a dead run stopped when its file was written last')
})

test('what happened: the steps that began and ended, a failure and an open question', () => {
  const of = (num: string) => built.events.filter((e) => e.part === num).map((e) => `${e.at} ${e.code} ${e.n ?? e.agent}`)
  assert.deepEqual(of('07.2'), ['3500 failed 07.2/T2', '3001 wave-started 1'])
  assert.ok(of('07.4').includes('4300 asked 07.4/d/r5'))
  assert.ok(of('07.1').includes('1001 wave-started 1'))
  assert.ok(!of('07.4').some((e) => e.endsWith('review-ended 5')), 'one still asks: no time of its end')
  assert.deepEqual(built.events.map((e) => e.at), built.events.map((e) => e.at).sort((x, y) => y - x))
})

test('whose a run is, by its folder, its old folder or its branch, and whether it lives', () => {
  const got = Object.fromEntries(found.runs.map((r) => [r.id, `${r.item} ${r.part}`]))
  assert.deepEqual(got, {
    a: 'shop:v1/phase/07 07.1', b: 'shop:v1/phase/07 07.1', c: 'shop:v1/phase/07 07.2', d: 'shop:v1/phase/07 07.4',
    '07-checkout-close-abc-1': 'shop:v1/phase/07 null', 'old-name': 'shop:v1/heal/02 05', temporary: 'shop:v1/heal/02 15',
  })
  const by = Object.fromEntries(found.runs.map((r) => [r.id, r]))
  assert.deepEqual([by.a.live, by.a.bad, by.b.live, by.c.live, by.d.live], [false, true, true, false, null])
  assert.deepEqual([by.b.bad, by.c.bad, by.d.bad], [false, true, false], 'a cut run is bad; one that lives or is not known of is not')
  assert.deepEqual([by.b.orca, by.b.started, by.b.last, by.b.repo], ['chat-1', 2000, 2500, lib])
  assert.deepEqual(by.b.doing, { step: 'review', n: null, of: null, part: '07.1' })
  assert.deepEqual(by.d.doing, { step: 'wave', n: 2, of: 2, part: '07.4' })
  assert.equal(by.c.doing, null, 'a dead run does nothing')
})

test('whose a branch is', () => {
  const of = (repo: string, branch: string) => {
    const where = found.whose(repo, branch)
    return where ? `${where.item} ${where.part}` : 'nobody'
  }
  assert.equal(of(shop, 'apex/v1-07-a'), 'shop:v1/phase/07 07.1')
  assert.equal(of(shop, 'apex-wt/a-T2-a2'), 'shop:v1/phase/07 07.1')
  assert.equal(of(lib, 'apex-wt/b-r1'), 'shop:v1/phase/07 07.1')
  assert.equal(of(shop, 'apex/v1-07.3-mail'), 'shop:v1/phase/07 07.3')
  assert.equal(of(lib, 'apex/v1-07.3-mail'), 'nobody', 'a name counts only in the project\'s own repository')
  assert.equal(of(shop, 'apex/v1-07-theirs'), 'nobody', 'the branch of a run that is nobody\'s')
  assert.equal(of(shop, 'apex/v1-09-none'), 'nobody')
  assert.equal(of(shop, 'master'), 'nobody')
})

test('a closed item shows what was built, and a part without a folder has its slug', () => {
  assert.deepEqual(read(old).parts.map((p) => [p.num, p.state]), [['03.1', 'done']])
  assert.deepEqual(agents(read(old).parts, '03.1').map((x) => [x.state, x.started, x.ended, x.result]), [['done', null, null, null]], 'planned, never had a worker')
  assert.deepEqual(read(cleanup).parts.map((p) => [p.num, p.name, p.state]), [['05', 'name of 05', 'done'], ['15', 'Fix that', 'done']])
})

// Seen red before the repair: `a failure done again = failed, want stopped`.
test('a failure ends when its part has a newer run or is closed', () => {
  const redone = doc('phase', '11', '.apex/milestones/v1/phases/11-redo', 'active', [])
  const dir = `${shop}/${redone.folder}`
  const broke = (unit: string) => worker(unit, { line: 'failed: over the time limit', state: 'failed' })
  run('slow', { dir, started: 6100, last: 6200, args: { waves: waves(['T1']) }, workers: [broke('T1')] })
  run('again', { dir, started: 6300, args: { fix: {} }, workers: [broke('fix')] })
  const its = findRuns(homes, [shop], [redone], new Map(), memory).runs
  const of = (d: Doc) => readItem(d, its, 9000, memory).parts[0].steps.flatMap((s) => s.agents)
  const [old, newest] = of(redone)
  assert.equal(old.state, 'stopped', `a failure done again = ${old.state}, want stopped`)
  assert.equal(old.ended, 6200, 'released without a report: when its run was written last')
  assert.equal(newest.state, 'failed', 'in the newest run of an open part')
  assert.deepEqual(of({ ...redone, state: 'done' }).map((a) => a.state), ['stopped', 'stopped'])
  // a newer run that plans the task again and has not started it: still to do, never done
  run('replan', { dir, started: 6400, args: { waves: waves(['T1']) } })
  const planned = readItem(redone, findRuns(homes, [shop], [redone], new Map(), memory).runs, 9000, memory).parts[0].steps[0].agents[0].state
  assert.equal(planned, 'todo', `planned again, not started = ${planned}, want todo`)
  run('slow', { dir, started: 6100, last: 6200, args: { waves: waves(['T1']) }, workers: [worker('T1', { state: 'stopped' })] })
  const halted = readItem(redone, findRuns(homes, [shop], [redone], new Map(), { files: new Map(), transcripts: new Map(), answers: new Map() }).runs, 9000, memory)
  const state = halted.parts[0].steps[0].agents[0].state
  assert.equal(state, 'todo', `planned again after a stop = ${state}, want todo`)
})

test('two parts built on one branch: a merged pull request is that of the run that had begun by its merge', () => {
  const branch = 'apex/v1-07-shared'
  run('first', { dir: `${shop}/${PHASE}/07.1-cart`, branch, started: 7000 })
  run('second', { dir: `${shop}/${PHASE}/07.2-pay`, branch, started: 8000 })
  const { whose } = findRuns(homes, [shop, lib], docs, new Map(), memory)
  const merged = (number: number, at: number) => ({
    number, title: 't', url: `https://github.com/example/shop/pull/${number}`, headRefName: branch, state: 'MERGED',
    mergedAt: new Date(at * 1000).toISOString(), isCrossRepository: false,
  })
  const got = pulls({
    docs: [checkout], whose, repos: [shop], named: new Map(), tags: new Map(), open: new Map([[shop, {}]]),
    all: new Map([[shop, [merged(1, 7500), merged(2, 8500)]]]),
  })
  assert.deepEqual(got.items.get(checkout.id)!.map((p) => [p.number, p.part]), [[1, '07.1'], [2, '07.2']])
  assert.equal(whose(shop, branch)?.part, '07.2', 'asked without a time, as for an open one: the newest')
})

test('a phase without subphases has one part, named by the number of the phase in its ids', () => {
  const single = doc('phase', '08', '.apex/milestones/v1/phases/08-one', 'active', [])
  run('one', { dir: `${shop}/${single.folder}`, started: 6000, args: { waves: waves(['T1']) }, workers: [worker('T1')] })
  const again = findRuns(homes, [shop, lib], [single], new Map(), memory)
  const got = readItem(single, again.runs, 9000, memory)
  assert.deepEqual(got.parts.map((p) => [p.num, p.name, p.state]), [[null, null, 'active']])
  assert.deepEqual(got.parts[0].steps[0].agents.map((x) => x.id), ['08/T1'])
})

// Seen red with the runs of a cancelled part drawn: `parts = 07.1,07.2,07.3,07.4, want no 07.2`.
test('a subphase that was cancelled is no part, and what it cost is still counted', () => {
  const got = readItem({ ...checkout, dropped: ['07.2'] }, found.runs.filter((r) => r.item === checkout.id), 9000, memory)
  const nums = got.parts.map((p) => p.num).filter((n) => n !== null)
  assert.ok(!nums.includes('07.2'), `parts = ${nums}, want no 07.2`)
  assert.ok(got.work.some((w) => w.agent === '07.2/T1'))
})

// Seen red with every unfinished agent of a part that is over shown as done: `planned, never ran, cancelled = done, want todo`.
test('in a phase or part that was cancelled a planned agent that never ran is not done', () => {
  const whole = { ...doc('phase', '09', PHASE, 'cancelled', [part(`${PHASE}/09.1-a`, '09.1', 'executing', [['T1']])]), id: 'shop:v1/phase/09' }
  const one = doc('phase', '10', PHASE, 'done', [part(`${PHASE}/10.1-a`, '10.1', 'cancelled', [['T1']])])
  for (const d of [whole, one]) {
    const got = readItem(d, [], 9000, memory).parts[0].steps[0].agents[0].state
    assert.equal(got, 'todo', `planned, never ran, cancelled = ${got}, want todo`)
  }
})

// Seen red with the folder's name taken as written: `x/a/../../report.json is no report: ended 1070, place <run>/reports/../report.json`.
test('a worker\'s path that leaves no folder of the run is no report', () => {
  const written = ['x/a/../../report.json', 'report.json', '/report.json']
  const folder = run('outside', {
    dir: `${shop}/${PHASE}/07.1-cart`, started: 6000, args: { waves: waves(written.map((_, i) => `T${i}`)) },
    workers: written.map((report, i) => worker(`T${i}`, { report })),
  })
  // where each of the three names leads: above reports/, or reports/ itself
  write(`${folder}/report.json`, '{}', 1070)
  write(`${folder}/reports/report.json`, '{}', 1070)
  const seen: Memory = { files: new Map(), transcripts: new Map(), answers: new Map() }
  const its = findRuns(homes, [shop], docs, new Map(), seen).runs.filter((r) => r.id === 'outside')
  const got = readItem(checkout, its, 9000, seen)
  for (const [i, path] of written.entries()) {
    const ended = agents(got.parts, '07.1').find((x) => x.id === `07.1/T${i}`)?.ended
    const at = got.places[`07.1/T${i}`].report
    assert.deepEqual([ended, at], [6500, null], `${path} is no report: ended ${ended}, place ${at?.replace(folder, '<run>')}`)
  }
})
