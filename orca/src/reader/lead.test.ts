// Seen red with every idle chat taken as waiting: `an idle chat with nothing open = waiting, want idle`.
// Seen red with a chat that is not in the list taken as stopped: `a chat Orca does not list = stopped, want nothing`.
// Seen red with only the newest run asked: `a newer run that is over beside an older one at work: doing null`, and
// `a stopped run of one part, older than a good run of another = idle, want stopped`.
// Seen red with the closed phase asked first: `a closed phase with #143 open for the owner = done, want waiting`.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import type { Chat, Doc, Facts, Run } from './inside.ts'
import { chatOf, chats, lead, turn } from './lead.ts'
import type { Lead, Pr } from './shape.ts'

const doc: Doc = {
  id: 'shop:v1/phase/07', project: 'shop', kind: 'phase', num: '07', name: 'Checkout', state: 'active', closed: null, usd: null,
  milestone: 'shop:v1', home: { id: 'shop', name: 'shop', main: '/r/shop' }, folder: '.apex/milestones/v1/phases/07-checkout',
  stage: 'executing', stageAt: 100, first: 50, goals: [], parts: [], dropped: [], events: [], prs: [], note: null, sessions: [],
}
const run: Run = {
  id: 'r', repo: '/r/shop', branch: 'apex/v1-07', item: doc.id, part: null,
  live: true, bad: false, orca: 'lead', started: 200, last: 300, doing: { step: 'wave', n: 2, of: 3, part: null },
}
const dead: Run = { ...run, live: false, doing: null }
const chat = (state: string): Chat => ({ id: 'lead', state, updatedAt: 500, worktreeId: 'w' })
const pr: Pr = {
  number: 143, title: 't', url: 'u', state: 'open', part: null, merged_at: null, owner_merges: true, since: 400,
  checks: { passed: 1, failed: 0, total: 1 },
}
const closed: Doc = { ...doc, state: 'done', stage: 'closed', closed: 600 }
const facts: Facts = { doc, runs: [run], asked: null, prs: [], chats: [chat('done')], turn: null, model: 'opus' }

const word = (state: Lead['state']) => state ?? 'nothing'

test('which facts make the line say waits, idle, stopped, working or nothing', () => {
  const over: Run = { ...dead, part: '07.2', started: 250 }
  const rows: [string, Partial<Facts>, Lead['state'], number | null, Lead['doing']?][] = [
    ['an idle chat with nothing open', {}, 'idle', 500],
    ['an open question and a turn that ended', { asked: 450, turn: 'done' }, 'waiting', 450],
    ['an open question and a turn at work', { asked: 450, turn: 'working', chats: [chat('working')] }, 'working', null],
    ['a pull request that is the owner\'s', { prs: [{ ...pr, owner_merges: false }, pr] }, 'waiting', 400],
    ['a closed phase with #143 open for the owner', { doc: closed, prs: [pr] }, 'waiting', 400],
    ['a closed phase', { doc: closed }, 'done', 600],
    ['a cancelled phase', { doc: { ...closed, state: 'cancelled' }, chats: null }, 'done', 600],
    ['a chat Orca does not list', { chats: [] }, null, null],
    ['a list that Orca has not given', { chats: null }, null, null],
    ['no chat known', { runs: [] }, null, null],
    ['a chat at a prompt', { chats: [chat('blocked')] }, 'waiting', 500],
    ['a chat that waits', { chats: [chat('waiting')] }, 'waiting', 500],
    ['a chat at work beside a failed run', { chats: [chat('working')], runs: [{ ...dead, bad: true }] }, 'working', null],
    ['an idle chat with a failed or cut run', { runs: [{ ...dead, bad: true }] }, 'stopped', 300],
    ['an idle chat after a run that ended well', { runs: [dead] }, 'idle', 500],
    ['a newer run that is over beside an older one at work', { chats: [chat('working')], runs: [over, { ...run, part: '07.1' }] }, 'working', null,
      run.doing],
    ['a stopped run of one part, older than a good run of another', { runs: [over, { ...dead, part: '07.1', bad: true, last: 280 }] }, 'stopped', 280],
    ['a stopped run of a part that is closed', { doc: { ...doc, parts: [{ num: '07.1', name: 'a', folder: 'a', stage: 'closed', stageAt: 150, waves: [] }] },
      runs: [over, { ...dead, part: '07.1', bad: true }] }, 'idle', 500],
    ['the checks before the building done', { doc: { ...doc, stage: 'postmortem', note: { orca: 'lead', claude: null, at: 90 } }, runs: [] },
      'waiting', 100],
    ['a phase without subphases in its review', { doc: { ...doc, stage: 'phase-review' }, runs: [dead] }, 'waiting', 100],
    ['the newest part in its review', { doc: { ...doc, parts: [
      { num: '07.1', name: 'a', folder: 'a', stage: 'closed', stageAt: 150, waves: [] },
      { num: '07.2', name: 'b', folder: 'b', stage: 'phase-review', stageAt: 350, waves: [] },
    ] }, runs: [dead] }, 'waiting', 350],
    // seen red with the cancelled part's run still asked: `a failed run of a part that was cancelled = stopped, want idle`
    ['a failed run of a part that was cancelled', { doc: { ...doc, dropped: ['07.1'] }, runs: [{ ...dead, part: '07.1', bad: true }] }, 'idle', 500],
    ['a part in its review that is not the newest', { doc: { ...doc, parts: [
      { num: '07.1', name: 'a', folder: 'a', stage: 'phase-review', stageAt: 150, waves: [] },
      { num: '07.2', name: 'b', folder: 'b', stage: 'executing', stageAt: 160, waves: [] },
    ] }, runs: [{ ...dead, part: '07.2' }] }, 'idle', 500],
    ['a review while a run lives', { doc: { ...doc, stage: 'postmortem' } }, 'idle', 500],
    ['a review while nobody has said whether the run lives', { doc: { ...doc, stage: 'postmortem' }, runs: [{ ...run, live: null }] }, 'idle', 500],
  ]
  for (const [name, change, state, since, doing] of rows) {
    const got = lead({ ...facts, ...change })
    assert.equal(word(got.state), word(state), `${name} = ${word(got.state)}, want ${word(state)}`)
    assert.equal(got.since, since, `${name}: since ${got.since}, want ${since}`)
    if (doing !== undefined) assert.deepEqual(got.doing, doing, `${name}: doing ${JSON.stringify(got.doing)}`)
  }
})

test('the line names the chat, its model and what a run does', () => {
  assert.deepEqual(lead(facts), { session: 'lead', model: 'opus', state: 'idle', since: 500, doing: run.doing })
})

test('the chat of the newest run leads, or that of a later note', () => {
  const noted = (at: number): Doc => ({ ...doc, note: { orca: 'orca_session_id:noted', claude: null, at } })
  assert.equal(chatOf(doc, [run, { ...run, orca: 'older' }]), 'lead')
  assert.equal(chatOf(noted(199), [run]), 'lead')
  assert.equal(chatOf(noted(201), [run]), 'noted')
  assert.equal(chatOf(noted(1), []), 'noted')
  assert.equal(chatOf(noted(1), [{ ...run, orca: null }]), 'noted')
  assert.equal(chatOf(doc, []), null)
})

// The fields are those of Orca 1.4.321.
test('nothing of a chat but its state gets past the door', () => {
  const list = JSON.stringify({ ok: true, result: { agents: [
    { orcaSessionId: 'a', state: 'done', updatedAt: 1500999, worktreeId: 'w', title: 'secret', lastAssistantMessage: 'secret' },
    { state: 'working', updatedAt: 2000, title: 'a terminal that has not reported' },
  ] } })
  assert.deepEqual(chats(list), [{ id: 'a', state: 'done', updatedAt: 1500, worktreeId: 'w' }])
  assert.equal(turn(JSON.stringify({ ok: true, result: { state: 'done', entries: ['secret'] } })), 'done')
  assert.equal(turn(JSON.stringify({ ok: true, result: { entries: [] } })), null)
  for (const broken of ['', '{"ok":true', 'null', '{"ok":false}']) {
    assert.deepEqual(chats(broken), [])
    assert.equal(turn(broken), null)
  }
})
