// The pure model: what the sidebar shows from `apex panel`'s JSON and Orca's live facts.
import { join } from 'node:path'
import { assert, test } from 'orca/testing'
import { DATA } from './fixture'
import { chip, modelName, needsYou, parsePanel, partState, planStep, rowState, samePath, span, stageState, toolSummary, usd, view, type Live } from './model'
import { apexCommand } from './run'

const WT = 'C:\\ws\\apex\\01-T1'

const live = (over: Partial<Live>): Map<string, Live> =>
  new Map([[samePath(WT), { workspaceId: 'ws-T1', terminalId: 't-1', state: 'working', since: 1, tool: null, ...over }]])

test('parsePanel takes apex panel JSON and refuses anything else', () => {
  assert.equal(parsePanel(JSON.stringify(DATA))?.project, 'atlas')
  assert.equal(parsePanel(''), null)
  assert.equal(parsePanel('{"project": "x"}'), null)
})

test('a worker: live first, its state from Orca, its worktree matched whatever the slashes and case', () => {
  const v = view(DATA, null, live({ tool: { name: 'Edit', summary: 'lib/a.py', at: 5 } }), 2000)
  assert.deepEqual(v.run!.workers.map((w) => [w.unit, w.state]), [['T1', 'working'], ['fix-1', 'failed'], ['T2', 'done']])
  const t1 = v.run!.workers[0]
  assert.equal(t1.model, 'Sonnet')
  assert.equal(t1.tool?.summary, 'lib/a.py')
  assert.equal(t1.canOpen, true)
  assert.equal(v.run!.workers[2].canOpen, false)
  assert.equal(v.run!.workers[1].model, 'Sonnet 5.5')
})

test('a worker waiting on the owner (Orca says waiting, or apex says asking) needs him', () => {
  const v = view(DATA, null, live({ state: 'waiting' }), 2000)
  assert.equal(v.run!.workers[0].state, 'waiting')
  assert.equal(chip(v).tone, 'warning')
  assert.match(chip(v).text, /1 need you/)
})

// Review round 1, F3. Seen red before the fix: Expected values to be strictly equal: 'working' !== 'failed'
test('a run whose process died: its unreleased workers no longer run, unless Orca still sees the agent', () => {
  const dead = { ...DATA, run: { ...DATA.run!, alive: false } }
  const v = view(dead, null, new Map(), 2000)
  const t1 = v.run!.workers.find((w) => w.unit === 'T1')!
  assert.equal(t1.state, 'failed')
  assert.equal(t1.line, 'its run stopped before it finished')
  assert.equal(chip(v).text, 'apex · 01-a · executing')
  assert.equal(view(dead, null, live({ state: 'waiting' }), 2000).run!.workers[0].state, 'waiting')
})

// Review round 1, F6. Seen red before the fix: null !== 'exit 1: gh is not logged in'
test('a worker started again counts once, as its newest attempt', () => {
  const [, t1] = DATA.run!.workers
  const again = { ...DATA, run: { ...DATA.run!, workers: [{ ...t1, state: 'stopped', released: true, model: 'opus' }, { ...t1, started: 1030 }] } }
  assert.deepEqual(view(again, null, new Map(), 0).run!.workers.map((w) => [w.unit, w.model, w.state]), [['T1', 'Sonnet', 'working']])
})

// Negative control, only `closed` left out: 1 !== 0 (the cancelled phase)
test('a run that stopped for the owner needs him; one that died does not, nor one of a closed or cancelled phase', () => {
  const ended = (state: string, stage = 'executing') => needsYou(view({ ...DATA, phase: { ...DATA.phase!, stage }, run: { ...DATA.run!, alive: false, state, result: { status: state, why: 'a conflict' }, workers: [] } }, null, new Map(), 0))
  assert.equal(ended('needs-owner'), 1)
  assert.equal(ended('failed'), 0)
  assert.equal(ended('needs-owner', 'closed'), 0)
  assert.equal(ended('needs-owner', 'cancelled'), 0)
})

test('a Gemini model keeps its name and loses its effort', () => {
  assert.equal(modelName('gemini-4-neon-high', 'gemini'), 'Gemini 4 Neon')
})

test('a slow read that failed says so, instead of a first read that never ends', () => {
  assert.equal(view(DATA, null, new Map(), 2000, 'exit 1: gh is not logged in').prsError, 'exit 1: gh is not logged in')
  assert.equal(view(DATA, null, new Map(), 2000).prsError, null)
})

test('cost and PRs come from the slow read; a figure nobody read is a dash, never $0', () => {
  const slow = { ...DATA, cost: { workers: { T1: { usd: 1.234, tokens: 10 } }, phase: { usd: 9.5, unread: [] } }, prs: [], prs_error: undefined }
  const v = view(DATA, slow, live({}), 2000)
  assert.equal(v.run!.workers[0].usd, 1.234)
  assert.equal(v.phaseUsd, 9.5)
  assert.deepEqual(v.prs, [])
  assert.equal(view(DATA, null, live({}), 2000).prs, null)
  assert.equal(usd(null), '—')
  assert.equal(usd(0.004), '<$0.01')
  assert.equal(usd(12.3), '$12.30')
})

test('the chip: the phase, its stage, what runs; hidden with no project', () => {
  const v = view(DATA, null, live({}), 2000)
  assert.equal(chip(v).text, 'apex · 01-a · executing · 1 running')
  assert.equal(chip(v).tone, 'accent')
  assert.equal(chip(null).visible, false)
  assert.equal(chip({ ...v, phase: null, candidates: ['01-a', '02-b'] }).text, 'apex · 2 open phases')
})

test('the plan rail: stages before the current are done, after it upcoming; a closed phase is all done', () => {
  assert.equal(stageState('planning', 'executing'), 'done')
  assert.equal(stageState('executing', 'executing'), 'current')
  assert.equal(stageState('reviewing', 'executing'), 'upcoming')
  assert.equal(stageState('reviewing', 'closed'), 'done')
  assert.equal(stageState('discuss', null), 'upcoming')
})

// Negative control, the rule without the phase's `closed`: actual [ 'done', 'upcoming', 'upcoming' ], expected [ 'done', 'done', 'done' ]
test('the plan rail\'s parts: all done in a closed phase; a cancelled one closes none; a running one is at its part', () => {
  const rail = (stage: string, part: number | null, parts: (string | null)[]) => parts.map((s, i) => partState(i + 1, s, { stage, part }))
  assert.deepEqual(rail('closed', 2, ['closed', 'executing', null]), ['done', 'done', 'done'])
  assert.deepEqual(rail('cancelled', null, ['closed', null, null]), ['done', 'upcoming', 'upcoming'])
  assert.deepEqual(rail('executing', 2, ['closed', 'executing', null]), ['done', 'current', 'upcoming'])
})

// Negative control, the part current in `executing` alone: actual [ 'done', 'upcoming', 'upcoming' ], expected [ 'done', 'current', 'upcoming' ]
test('the plan rail\'s parts: a part in review is still the current one', () => {
  for (const stage of ['reviewing', 'phase-review']) {
    const rail = ['closed', stage, null].map((s, i) => partState(i + 1, s, { stage, part: 2 }))
    assert.deepEqual(rail, ['done', 'current', 'upcoming'])
  }
})

// Negative control, the step counted for every stage: actual 'step 0 of 7', expected 'cancelled'
test('the head of the plan: a cancelled phase says so, the others count their step', () => {
  assert.equal(planStep('cancelled'), 'cancelled')
  assert.equal(planStep('executing'), 'step 5 of 7')
  assert.equal(planStep('closed'), 'step 7 of 7')
  assert.equal(planStep(null), 'step 1 of 7')
})

// Negative control, the X for a cancelled phase: actual 'failed', expected null
// Negative control, `current` asked before `open`: actual 'current', expected 'done'
test('the milestone\'s phases: a cancelled one has no mark, a closed one is done even in view', () => {
  const row = (stage: string | null, open: boolean, current = false) => rowState({ name: 'x', stage, open, current, parts: [] })
  assert.equal(row('cancelled', false), null)
  assert.equal(row('cancelled', false, true), null)
  assert.equal(row('closed', false), 'done')
  assert.equal(row('closed', false, true), 'done')
  assert.equal(row('executing', true, true), 'current')
  assert.equal(row(null, true), 'upcoming')
})

test('a tool call in one line', () => {
  assert.equal(toolSummary('Bash', { command: 'python3 tests/test_a.py\necho x' }), 'python3 tests/test_a.py')
  assert.equal(toolSummary('Edit', { file_path: 'C:\\r\\lib\\apex\\core\\tags.py' }), 'apex/core/tags.py')
  assert.equal(toolSummary('Grep', { pattern: 'def main' }), 'def main')
  assert.equal(toolSummary('Mystery', null), '')
  assert.equal(modelName(null, 'gemini'), 'Gemini')
  assert.equal(span(59), '59s')
  assert.equal(span(3725), '1h 2m')
})

test('apex is its checkout bin/apex through Python, never apex.cmd; apex on PATH when the plugin is not in a checkout', () => {
  const yes = () => true
  const on = (...names: string[]) => (name: string) => (names.includes(name) ? `/bin/${name}` : null)
  const script = join('/c/apex/orca', '..', 'bin', 'apex')
  assert.deepEqual(apexCommand('/c/apex/orca', 'win32', yes, on('python', 'py'), (c) => c[0] === '/bin/py'), ['/bin/py', '-3', script])
  assert.deepEqual(apexCommand('/c/apex/orca', 'linux', yes, on('python3', 'python'), yes), ['/bin/python3', script])
  assert.deepEqual(apexCommand('/c/apex/orca', 'linux', () => false, on('python3', 'apex'), yes), ['/bin/apex'])
  assert.deepEqual(apexCommand(null, 'win32', yes, on('apex'), yes), ['/bin/apex'])
  assert.equal(apexCommand(null, 'win32', yes, on(), yes), null)
})
