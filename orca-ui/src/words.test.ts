// What a person reads in the sidebar: one table. The expected words come from the plan of the page, not from a run of the code.
// Seen failing, each with the code broken on purpose: `188000 seconds = 52h 13m, want 2d 4h` (a day counted in hours),
// `closed, #143 is yours = Finished, want Waits for you` (a closed phase looked at first), `a part in its review = nothing, want
// 07.2 is ready to look at` (the waits for a plan and for a review left without words).
import assert from 'node:assert/strict'
import { test } from 'node:test'
import type { Agent, Item, Lead, Part, Pr, Step } from '../../orca/src/reader/shape.ts'
import { openPart } from './part.ts'
import { agentName, atRest, begun, clock, mergedCount, money, orchestrator, over, severitySays, shortGoal, span, stepState, workTone } from './words.ts'

const agent = (role: Agent['role'], state: Agent['state'] = 'done', title = 'r1-x'): Agent => ({
  id: `${role}-${title}`, title, role, harness: null, model: null, state, needs: [], started: null, ended: null, asked: null,
  usd: null, result: null, beats: null,
})
const step = (kind: Step['kind'], n: number, ...agents: Agent[]): Step => ({ kind, n, agents })
const part = (num: string | null, ...steps: Step[]): Part => ({ num, name: null, state: 'active', steps })
const pr = (number: number, owner_merges: boolean): Pr => ({
  number, title: 't', url: 'https://example.com', state: 'open', part: null, merged_at: null, owner_merges, since: owner_merges ? 1 : null, checks: null,
})
const lead = (state: Lead['state'], doing: Lead['doing'] = null): Lead => ({ session: null, model: null, state, since: null, doing })
const item = (over: Partial<Item> = {}): Item => ({
  id: 'p/07', project: 'p', kind: 'phase', num: '07', name: 'Factory', stage: 'executing', started: null, ended: null,
  lead: lead('working'), cost: { usd: null, by: { plan: null, lead: null, build: null, review: null, fix: null }, unpriced: [] },
  goals: [], commits: null, findings: null, prs: null, parts: [], events: [], ...over,
})

const building = part('07.2', step('build', 2, agent('build', 'working')))
const asking = part('07.2', step('build', 2, agent('build', 'asking')))
const two = [part('07.1'), asking]
const inReview = { stage: 'phase-review', parts: [part('07.2')], events: [{ at: 9, code: 'stage' as const, part: '07.2', stage: 'phase-review' }] }
const closed = { stage: 'closed', ended: 9, lead: lead('done') }

test('times', () => {
  const rows: [number, string][] = [[20, '20s'], [200, '3m'], [21780, '6h 3m'], [90000, '25h 0m'], [188000, '2d 4h']]
  for (const [seconds, want] of rows) assert.equal(span(seconds), want, `${seconds} seconds = ${span(seconds)}, want ${want}`)
})

test('the time of the day is that of this computer', () => {
  assert.equal(clock(new Date(2026, 0, 1, 20, 5).getTime() / 1000), '20:05')
})

test('money', () => {
  assert.equal(money(0), '$0.00')
  assert.equal(money(59.970000000000006), '$59.97')
  assert.equal(money(1234.4), '$1,234')
})

test('a goal is short up to its first full stop, colon or ", and"', () => {
  const rows: [string, string][] = [
    ['Threads end merged. At least one holds several.', 'Threads end merged'],
    ['It runs alone: no step by hand.', 'It runs alone'],
    ['The tests protect as much, and in less time.', 'The tests protect as much'],
    ['words.test.ts is one table', 'words.test.ts is one table'],
  ]
  for (const [text, want] of rows) assert.equal(shortGoal(text), want)
})

test('the word on top and the line of the orchestrator', () => {
  const rows: [string, Partial<Item>, string, string | null, boolean?][] = [
    // name, item, word, line (null: not looked at), stale
    ['no news wins over a question', { lead: lead('waiting'), parts: two }, 'No news', '07.2 asks', true],
    ['an open question', { lead: lead('waiting'), parts: two }, 'Waits for you', '07.2 asks'],
    ['a question in the only subphase', { lead: lead('waiting'), parts: [asking] }, 'Waits for you', 'asks'],
    ['closed, #143 is yours', { ...closed, prs: [pr(143, true)] }, 'Waits for you', '#143 is yours'],
    // seen failing with the question looked at first: `the wait is that of the pull request = 07.2 asks, want #143 is yours`
    ['the wait is that of the pull request', { lead: { ...lead('waiting'), since: 1 }, parts: two, prs: [pr(143, true)] }, 'Waits for you', '#143 is yours'],
    // seen failing with the first pull request taken: `two pull requests, the second is why it waits = 07.2 asks, want #143 is yours`
    ['two pull requests, the second is why it waits', { lead: { ...lead('waiting'), since: 2 }, parts: two, prs: [pr(141, true), { ...pr(143, true), since: 2 }] }, 'Waits for you', '#143 is yours'],
    ['a part in its review', { lead: lead('waiting'), ...inReview }, 'Waits for you', '07.2 is ready to look at'],
    ['a plan that is ready', { lead: lead('waiting'), stage: 'postmortem' }, 'Waits for you', 'The plan is ready'],
    ['a prompt', { lead: lead('waiting') }, 'Waits for you', 'Asks you in the chat'],
    ['paused', { lead: lead('paused'), parts: [building] }, 'Paused', 'Paused'],
    ['idle', { lead: lead('idle') }, 'Idle', 'Idle'],
    ['stopped, no reason known', { lead: lead('stopped'), parts: [building] }, 'Stopped', 'Stopped'],
    ['finished', { ...closed, prs: [pr(143, false)] }, 'Finished', 'Closed the phase'],
    ['building', { lead: lead('working', { step: 'wave', n: 2, of: 3, part: '07.2' }), parts: [building] }, 'Building', '07.2 wave 2 of 3'],
    ['a phase without subphases', { lead: lead('working', { step: 'wave', n: 2, of: 2, part: null }), parts: [building] }, 'Building', 'Wave 2 of 2'],
    ['a second round of review', { lead: lead('working', { step: 'review', n: null, of: null, part: '07.2' }), parts: [part('07.2', step('review', 1, agent('review')), step('review', 2, agent('review', 'working')))] }, 'Reviewing', '07.2 review 2'],
    ['reviewing', { parts: [part('07.2', step('review', 1, agent('review', 'working')))] }, 'Reviewing', null],
    ['repairing', { parts: [part('07.2', step('fix', 1, agent('fix', 'working')))] }, 'Repairing', null],
    ['failed, nothing works', { parts: [part('07.2', step('build', 1, agent('build', 'failed')))] }, 'Failed', null],
    ['nothing has started', {}, 'Starting', null],
    // seen failing with every lead between two steps read as starting: `between two steps = Starting, want Working`
    ['between two steps', { parts: [part('07.2', step('build', 1, agent('build'), agent('build', 'todo')))] }, 'Working', 'Working'],
    ['in discussion', { stage: 'discuss' }, 'In discussion', null],
    // seen failing with the empty stage asked before the lead: `a lead at work, no first step written = Not started, want Starting`
    ['a lead at work, no first step written', { stage: null }, 'Starting', 'Starting'],
    ['a lead at work on an open heal', { kind: 'heal', stage: null }, 'Starting', 'Starting'],
    // seen failing before the words came from what is known: `never begun = In discussion, want Not started`
    ['never begun', { stage: null, lead: lead(null) }, 'Not started', 'Not started'],
    ['its chat unknown, nothing at work', { lead: lead(null) }, '', ''],
    // seen failing with a heal read as a phase: `an open heal without a run = Not started, want `
    ['an open heal without a run', { kind: 'heal', stage: null, lead: lead(null) }, '', ''],
  ]
  for (const [name, over, word, line, stale] of rows) {
    const got = orchestrator(item(over), stale ?? false)
    assert.equal(got.word, word, `${name} = ${got.word}, want ${word}`)
    if (line !== null) assert.equal(got.line, line, `${name} = ${got.line || 'nothing'}, want ${line}`)
  }
})

// seen failing with every idle lead read as not started: `resting with work done = not started, want nothing`
test('beside the count, with nobody at work: only what is known', () => {
  const done = [part('07.1', step('build', 1, agent('build', 'done'), agent('build', 'todo')))]
  const rows: [string, Partial<Item>, string][] = [
    ['resting with work done', { lead: lead('idle'), parts: done }, ''],
    ['resting before any work', { lead: lead('idle') }, 'not started'],
    ['its chat unknown', { lead: lead(null), parts: done }, ''],
    // seen failing with these three left to the last line: `cancelled = nothing, want cancelled`
    ['cancelled', { stage: 'cancelled', ended: 9, lead: lead('done') }, 'cancelled'],
    ['paused', { lead: lead('paused') }, 'paused'],
    ['at a prompt', { lead: lead('waiting') }, 'waits'],
    // seen failing the same way: `between two steps = starting, want working`
    ['between two steps', { parts: done }, 'working'],
    // seen failing the same way: `a lead at work, no first step written = not started, want starting`
    ['a lead at work, no first step written', { stage: null }, 'starting'],
    ['a lead at work on an open heal', { kind: 'heal', stage: null }, 'starting'],
    // seen failing the same way: `an open heal without a run = not started, want nothing`
    ['an open heal without a run', { kind: 'heal', stage: null, lead: lead(null) }, ''],
  ]
  for (const [name, over, want] of rows) {
    const got = atRest(item(over))
    assert.equal(got, want, `${name} = ${got || 'nothing'}, want ${want || 'nothing'}`)
  }
})

// seen failing with no answer counted as none: `GitHub has not answered = 0, want no count`
test('merged repairs are counted once GitHub has said them', () => {
  const unknown = mergedCount([{ prs: null }])
  assert.equal(unknown, null, `GitHub has not answered = ${unknown}, want no count`)
  assert.equal(mergedCount([{ prs: null }, { prs: [] }]), 0)
})

// seen failing with the price asked instead: `closed, never run here: begun = false, want true`
test('the merge block waits only for an item that has not begun', () => {
  const got = begun(item(closed))
  assert.equal(got, true, `closed, never run here: begun = ${got}, want true`)
  assert.equal(begun(item({ parts: [part(null, step('build', 1, agent('build', 'todo')))] })), false)
})

// seen failing with the part chosen by its own num: `the closing step was chosen, open = 0, want 1`
test('the step of a run over the whole phase has the number of the phase, and opens', () => {
  const parts = [part('07.1', step('build', 1, agent('build', 'working'))), part(null, step('review', 1, agent('review', 'asking')))]
  const closing = item({ lead: lead('waiting'), parts })
  const line = orchestrator(closing, false).line
  assert.equal(line, '07 asks', `a closing reviewer asks = ${line}, want 07 asks`)
  const got = openPart(item({ parts: [parts[0], part(null)] }), '07')
  assert.equal(got, 1, `the closing step was chosen, open = ${got}, want 1`)
})

// seen failing with only the stage looked at: `a heal that ended is not over`
test('over: the stage closed, the end set or the lead done, never a cancelled one', () => {
  assert.equal(over(item({ stage: 'premortem', ended: 9, lead: lead('done') })), true, 'a heal that ended is not over')
  assert.equal(over(item({ stage: 'cancelled', ended: 9, lead: lead('done') })), false, 'a cancelled phase is over as if it were done')
})

// seen failing before the repair: `done beside a stopped one = todo, want done`
test('a stopped agent does not keep a part from being done', () => {
  const of = (...states: Agent['state'][]) => stepState(part('07.2', step('build', 1, ...states.map((s, i) => agent('build', s, `T${i}`)))))
  assert.equal(of('stopped', 'done'), 'done', `done beside a stopped one = ${of('stopped', 'done')}, want done`)
  assert.equal(of('stopped'), 'todo', 'nothing was done')
})

// seen failing with the colour read from the word on top: `stopped in a build = n, want b`
test('the colour of an item: that of the step it stands at, unless it waits', () => {
  const stopped = item({ lead: lead('stopped'), parts: [part('07.2', step('build', 1, agent('build', 'failed')))] })
  assert.equal(workTone(stopped), 'b', `stopped in a build = ${workTone(stopped)}, want b`)
})

test('the name of an agent: its title from the plan, else its role, never its unit', () => {
  const review = step('review', 1, agent('review'))
  const one = part('07.1', step('build', 1, agent('build', 'done', 'the folder on disk')), review, step('fix', 1, agent('fix')))
  assert.equal(agentName(one.steps[0].agents[0], one), 'The folder on disk')
  assert.equal(agentName(review.agents[0], one), 'Review')
  assert.equal(agentName(one.steps[2].agents[0], one), 'Fix the findings')

  const two = step('review', 2, agent('review', 'done', 'r1-a'), agent('review', 'done', 'r1-b'), agent('security', 'done', 'r1-sec'), agent('check', 'done', 'r1-v'))
  const many = part('07.1', step('review', 1, agent('review')), two)
  assert.deepEqual(two.agents.map((a) => agentName(a, many)), ['First review', 'Second review', 'Security review 2', 'Check the findings 2'])
  assert.equal(agentName(many.steps[0].agents[0], many), 'Review')

  const repairs = part('07.1', step('fix', 1, agent('fix', 'done', 'fix-1')), step('fix', 2, agent('fix', 'done', 'fix-2')))
  assert.deepEqual(repairs.steps.map((s) => agentName(s.agents[0], repairs)), ['Repair', 'Repair 2'])
})

// seen failing with the first that is not done taken: `three parts built, none closed: open = 07.1, want 07.3`
test('at rest the subphase that is open is the one worked on last, not the first that is not closed', () => {
  const at = (num: string, started: number | null, ended: number | null = null) =>
    part(num, step('build', 1, { ...agent('build'), started, ended }))
  const rows: [string, Part[], string][] = [
    ['three parts built, none closed', [at('07.1', 100, 900), at('07.2', 200), at('07.3', 300)], '07.3'],
    ['only an end is known', [at('07.1', null, 100), at('07.2', null, 200)], '07.2'],
    ['a part that is done does not count', [at('07.1', 100), at('07.2', 200), { ...at('07.3', 300), state: 'done' }], '07.2'],
    ['nobody has begun', [{ ...at('07.1', null), state: 'done' }, at('07.2', null), at('07.3', null)], '07.2'],
  ]
  for (const [name, parts, want] of rows) {
    const got = parts[openPart(item({ lead: lead('idle'), parts }), null)].num
    assert.equal(got, want, `${name}: open = ${got}, want ${want}`)
  }
})

// seen failing with the owner's move taken from the severity alone: `a medium one that waits for a look = Then it merges by itself,
// want Then you merge it`
test('whose move it is, by the severity of a pull request', () => {
  type Level = NonNullable<Pr['severity']>['level']
  const rows: [string, Pr['state'], Level, boolean, boolean, string, string][] = [
    // name, state, level, reviewed, held, what was done, whose move
    ['a critical one that is reviewed', 'open', 'critical', true, true, 'The reviews are done.', 'You merge it.'],
    ['a critical one before its reviews', 'open', 'critical', false, true, 'It needs two reviews.', 'Then you merge it.'],
    ['a high one that is reviewed', 'open', 'high', true, false, 'The reviews are done.', 'It merges by itself.'],
    ['a high one before its reviews', 'open', 'high', false, false, 'It needs two reviews.', 'Then it merges by itself.'],
    ['a medium one that is reviewed', 'open', 'medium', true, false, 'The review is done.', 'It merges by itself.'],
    ['a medium one that waits for a look', 'open', 'medium', false, true, 'It needs one review.', 'Then you merge it.'],
    ['a low one', 'draft', 'low', false, false, 'It needs no review.', 'It merges by itself.'],
    ['a low one that is held', 'open', 'low', true, true, 'It needs no review.', 'You merge it.'],
    ['a merged critical one', 'merged', 'critical', true, true, 'Merged, after two reviews.', ''],
    ['a merged medium one', 'merged', 'medium', true, false, 'Merged, after one review.', ''],
    ['a merged low one', 'merged', 'low', true, false, 'Merged.', ''],
    ['a merged one that nobody reviewed', 'merged', 'high', false, true, 'Merged.', ''],
  ]
  const bare = (text: string) => text.replace(/\.$/, '')
  for (const [name, state, level, reviewed, held, done, move] of rows) {
    const got = severitySays({ ...pr(7, false), state, severity: { level, why: [], also: [], held, reviewed } })
    assert.equal(got.move, move, `${name} = ${bare(got.move) || 'nothing'}, want ${bare(move) || 'nothing'}`)
    assert.equal(got.done, done, `${name} = ${got.done}, want ${done}`)
    assert.equal(got.yours, state !== 'merged' && held, `${name}: yours = ${got.yours}`)
  }
})
