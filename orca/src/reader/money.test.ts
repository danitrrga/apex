// Seen red with a message that was written on three lines counted three times: `dollars = 57.6, want 19.2`.
// Seen red with a file read again from its start: `dollars after 10 new lines = 38.4, want 19.4`.
// Seen red with the whole folder counted for each run: `dollars of the second run = 28.8, want 9.6`.
// Seen red with no call in a window priced at 0: `no call inside the window`, actual [0, 0, 0], expected [null, null, null].
// Seen red with a phase closed in the second it began priced: `an end that is not after the start`, actual [1, 0, 1].
import assert from 'node:assert/strict'
import { appendFileSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join } from 'node:path'
import { after, test } from 'node:test'
import type { Memory, Talk, Work } from './inside.ts'
import { money } from './money.ts'

const top = mkdtempSync(join(tmpdir(), 'apex-money-'))
after(() => rmSync(top, { recursive: true, force: true, maxRetries: 5 }))
process.env.CLAUDE_CONFIG_DIR = top

const START = 1_800_000_000
const nobody: Talk = { sessions: [], from: null, to: null }
const fresh = (): Memory => ({ files: new Map(), transcripts: new Map(), answers: new Map() })

/** One line of a transcript: `out` output tokens, so Opus at $20 a million makes 960 000 of them $19.20. */
function line(id: string, second: number, out: number, more: { model?: string; side?: boolean } = {}): string {
  return JSON.stringify({
    timestamp: new Date((START + second) * 1000).toISOString(), isSidechain: more.side ?? false,
    message: { id, model: more.model ?? 'claude-opus-9', usage: { output_tokens: out } },
  }) + '\n'
}

/** A transcript under `projects/`, its folder made. */
function write(path: string, text: string): string {
  const file = join(top, 'projects', path)
  mkdirSync(dirname(file), { recursive: true })
  writeFileSync(file, text)
  return file
}

const agent = (id: string, worktree: string | null, more: Partial<Work> = {}): Work =>
  ({ agent: id, by: 'build', harness: 'claude', worktree, from: START, to: START + 1000, ...more })

const cents = (usd: number | null) => (usd === null ? null : Math.round(usd * 100) / 100)
const is = (what: string, got: number | null, want: number | null) => assert.equal(cents(got), want, `${what} = ${cents(got)}, want ${want}`)

test('a message counts once, at its last line, wherever in the folder of its worktree it lies', () => {
  // the folder's name is the worktree's path with every other sign as `-`
  write('C--w-one-a/s.jsonl', line('m', 1, 10) + line('m', 2, 500_000) + line('m', 3, 960_000) + '{"usage": half a thought\n')
  write('C--w-one-a/s/subagents/x.jsonl', line('n', 4, 50_000))
  const got = money([agent('01/T1', 'C:/w/one_a')], nobody, START + 2000, fresh())
  is('dollars', got.usd['01/T1'], 20.2)
  is('dollars of the builds', got.cost.by.build, 20.2)
  is('dollars in all', got.cost.usd, 20.2)
  assert.deepEqual(got.cost.by, { plan: null, lead: null, build: got.cost.by.build, review: 0, fix: 0 })
})

test('the same message on three lines, alone', () => {
  write('-w-three/s.jsonl', line('m', 1, 960_000).repeat(3))
  is('dollars', money([agent('a', '/w/three')], nobody, START, fresh()).usd.a, 19.2)
})

test('a transcript that grows between two readings, and half a line that waits', () => {
  const file = write('-w-grows/s.jsonl', line('first', 1, 950_000))
  const memory = fresh()
  const read = () => money([agent('a', '/w/grows')], nobody, START, memory).usd.a
  is('dollars at first', read(), 19)
  const more = Array.from({ length: 10 }, (_, i) => line(`new${i}`, 10 + i, 2000)).join('')
  const next = line('last', 30, 30_000)
  appendFileSync(file, more + next.slice(0, 40))
  is('dollars after 10 new lines', read(), 19.4)
  appendFileSync(file, next.slice(40))
  is('dollars with the line whole', read(), 20)
})

test('a folder that Orca gave to two runs: each counts the calls of its own time', () => {
  write('-w-twice/first.jsonl', line('m', 100, 960_000))
  write('-w-twice/second.jsonl', line('n', 2100, 480_000))
  const got = money([agent('a', '/w/twice'), agent('b', '/w/twice', { by: 'fix', from: START + 2000, to: START + 3000 })], nobody, START + 3000, fresh())
  is('dollars of the second run', got.usd.b, 9.6)
  is('dollars of the first run', got.usd.a, 19.2)
  is('dollars in all', got.cost.usd, 28.8)
  assert.deepEqual(got.beats, { a: [START + 100], b: [START + 2100] })
})

test('two tries in one folder and one time are paid once', () => {
  write('-w-again/s.jsonl', line('m', 1, 960_000))
  const got = money([agent('a', '/w/again'), agent('a', '/w/again')], nobody, START, fresh())
  is('dollars', got.usd.a, 19.2)
  is('dollars of the builds', got.cost.by.build, 19.2)
})

test('what has no price or cannot be read is empty, never 0', () => {
  write('-w-odd/s.jsonl', line('m', 1, 960_000) + line('n', 2, 5, { model: 'claude-nova-1' }) + line('o', 3, 5, { model: '<synthetic>' }))
  write('-w-new/s.jsonl', line('p', 1, 5, { model: 'claude-nova-1' }))
  const got = money([
    agent('odd', '/w/odd'),
    agent('new', '/w/new', { by: 'fix' }),
    agent('gemini', '/w/odd', { by: 'review', harness: 'antigravity' }),
  ], nobody, START, fresh())
  assert.deepEqual(got.usd, { odd: null, new: null, gemini: null })
  is('dollars of the builds, those with a price', got.cost.by.build, 19.2)
  assert.equal(got.cost.by.fix, null, 'no call of the fixes has a price')
  assert.equal(got.cost.by.review, null, 'the reviews were all another program')
  is('dollars in all', got.cost.usd, 19.2)
  assert.deepEqual(got.cost.unpriced, ['antigravity'])
  assert.equal(got.beats.odd?.length, 2)
  assert.equal(got.beats.gemini, null)

  const gone = money([agent('a', '/w/odd'), agent('b', '/w/nowhere'), agent('c', null, { by: 'fix' })], nobody, START, fresh())
  assert.deepEqual([gone.usd.b, gone.beats.b, gone.cost.by.build, gone.cost.by.fix, gone.cost.usd], [null, null, null, null, null])
})

test('an agent gets one dot for each call, and at most 48 over its time', () => {
  write('-w-few/s.jsonl', [5, 6, 900].map((s) => line(`m${s}`, s, 1)).join(''))
  write('-w-many/s.jsonl', Array.from({ length: 961 }, (_, s) => line(`m${s}`, s, 1)).join(''))
  const { beats } = money([agent('few', '/w/few'), agent('many', '/w/many')], nobody, START, fresh())
  assert.deepEqual(beats.few, [START + 5, START + 6, START + 900])
  assert.equal(beats.many?.length, 48, `dots of 961 calls = ${beats.many?.length}, want 48`)
  assert.deepEqual(beats.many?.slice(0, 3), [START, START + 20, START + 40], 'the first call of each of 48 equal steps')
})

test('the chat that leads, what its subagents cost, and its model', () => {
  write('-r-shop/chat.jsonl', line('before', -5, 960_000) + line('a', 1, 100_000, { model: 'claude-sonnet-9' }) +
    line('side', 2, 960_000, { side: true }) + line('b', 3, 50_000) + line('after', 600, 960_000))
  write('-r-shop/chat/subagents/agent-1.jsonl', line('c', 2, 480_000, { side: true }))
  const talk: Talk = { sessions: ['chat'], from: START, to: START + 500 }
  const got = money([], talk, START + 1000, fresh())
  is('dollars of the chat', got.cost.by.lead, 2)
  is('dollars of its subagents', got.cost.by.plan, 9.6)
  is('dollars in all', got.cost.usd, 11.6)
  assert.equal(got.model, 'opus')
  is('dollars of the chat, until now', money([], { ...talk, to: null }, START + 1000, fresh()).cost.by.lead, 21.2)

  const none: [string, Talk][] = [
    ['no session', { ...talk, sessions: [] }], ['no start', { ...talk, from: null }],
    ['a session without a transcript', { ...talk, sessions: ['chat', 'lost'] }],
    ['no call inside the window', { ...talk, from: START + 700, to: START + 800 }],
    ['an end that is not after the start, with a call in that second', { ...talk, from: START + 1, to: START + 1 }],
  ]
  for (const [what, nothing] of none) {
    const { cost } = money([], nothing, START + 1000, fresh())
    assert.deepEqual([cost.by.lead, cost.by.plan, cost.usd], [null, null, null], what)
  }
})

test('a worktree with transcripts and no call in the time of its try has no price', () => {
  write('-w-before/s.jsonl', line('m', -100, 960_000))
  const got = money([agent('a', '/w/before')], nobody, START + 2000, fresh())
  assert.deepEqual([got.usd.a, got.cost.by.build, got.cost.usd], [null, null, null])
})

// Seen red with the dots dropped as soon as one try was another program's: actual null, expected [1800000001].
test('an agent whose first try was another program’s keeps the dots of its Claude try', () => {
  write('-w-second/s.jsonl', line('m', 1, 5))
  const got = money([agent('a', '/w/first', { harness: 'antigravity' }), agent('a', '/w/second')], nobody, START, fresh())
  assert.deepEqual(got.beats.a, [START + 1])
})
