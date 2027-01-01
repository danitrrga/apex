// Seen red with a run looked for only beside its documents: `agents of 07.1 = 0, want 3`.
// Seen red with ids that leave out the project: `rows called v2/phase/07 = 1, want 2`.
// Seen red with a program that failed taken as an empty answer: `a run whose life is not known = dead, want not known`.
// Seen red with a reading that waits for a program: `the first picture = none, want one`.
// Seen red with a merged pull request left without its question: `actual: [ undefined, undefined ]` for its severity and tags.
// Seen red with the row of `orca agent list` passed on whole: `the picture holds "last words of the chat"`.
import assert from 'node:assert/strict'
import { mkdirSync, mkdtempSync, realpathSync, rmSync, utimesSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join } from 'node:path'
import { after, test } from 'node:test'
import type { Ask, Input, Memory, Program, Reading } from './inside.ts'
import { read } from './read.ts'
import type { Agent } from './shape.ts'

const top = realpathSync.native(mkdtempSync(join(tmpdir(), 'apex-read-'))).replaceAll('\\', '/')
after(() => rmSync(top, { recursive: true, force: true, maxRetries: 5 }))
process.env.CLAUDE_CONFIG_DIR = `${top}/claude` // the transcripts of the toy world, never the real ones

function write(path: string, content: string) {
  mkdirSync(dirname(path), { recursive: true })
  writeFileSync(path, content)
}
const json = (path: string, value: unknown) => write(path, JSON.stringify(value))
const iso = (seconds: number) => new Date(seconds * 1000).toISOString()

// Two projects with a v2 and a 07 each. `shop` is on GitHub, and the runs of its 07.1 lie in the repository of `blog`.
const shop = `${top}/shop`
const blog = `${top}/blog`
for (const repo of [shop, blog]) write(`${repo}/.git/HEAD`, 'ref: refs/heads/master\n')
write(`${shop}/.git/config`, '[remote "origin"]\n\turl = https://github.com/example/shop.git\n')
write(`${shop}/.git/refs/remotes/origin/HEAD`, 'ref: refs/remotes/origin/master\n')
write(`${blog}/.git/refs/remotes/origin/HEAD`, 'ref: refs/remotes/origin/master\n')

const audit = (...stages: [number, string][]) =>
  ['date\tkind\tdetail\trc', ...stages.map(([at, stage]) => `${iso(at)}\tstage\t${stage}\t`), ''].join('\n')
const plan = (criteria: string[]) => `---\n${JSON.stringify({ criteria: criteria.map((id) => ({ id, text: `goal ${id}` })), tasks: [] })}\n---\n`

const PHASE = `${shop}/.apex/milestones/v2/phases/07-checkout`
write(`${PHASE}/context.md`, '# Phase: Checkout\n')
write(`${PHASE}/plan.md`, plan(['C1']))
write(`${PHASE}/audit.tsv`, audit([600, 'executing']))
// no plan of its own: its agents are those of the run alone
write(`${PHASE}/07.1-cart/audit.tsv`, audit([700, 'executing']))
const DONE = `${shop}/.apex/milestones/v2/phases/08-search`
write(`${DONE}/audit.tsv`, audit([100, 'closed']))
write(`${shop}/.apex/milestones/v2/heal/02-cleanup/status.md`, '# Heal: Cleanup\nClosed: 1970-01-02\nPull requests: 7, example/other#71\n')
write(`${blog}/.apex/milestones/v2/phases/07-comments/context.md`, '# Phase: Comments\n')
write(`${blog}/.apex/milestones/v2/phases/07-comments/audit.tsv`, audit([800, 'executing']))
json(`${blog}/.git/apex/leads/milestones--v2--phases--07-comments.json`, { schema: 1, orca: 'chat-2', claude: null, at: 900 })

const worker = (unit: string, more: Record<string, unknown> = {}) => ({
  unit, role: 'executor', agent: 'claude', model: 'sonnet', state: 'succeeded', released: true, line: 'done r.json commits=2', started: 1001,
  attempt: 1, worktree: `${top}/wt/${unit}`, ...more,
})
json(`${blog}/.git/apex/runs/a/state.json`, {
  branch: 'apex/v2-07-a', part_dir: `${PHASE}/07.1-cart`, state: 'active', step: 'wave 1', started: 1000,
  flags: { orchestrator: 'orca_session_id:chat-1' }, args: { waves: [{ n: 1, tasks: [{ id: 'T1' }, { id: 'T2' }] }, { n: 2, tasks: [{ id: 'T3' }] }], done: [] },
  workers: {
    'T1/1': worker('T1'),
    'T2/1': worker('T2', { state: null, released: false, line: null, asking: 8500, ask_since: 8500 }),
  },
})

// a transcript of T1's worktree: one call
const folder = `${top}/wt/T1`.replace(/[^A-Za-z0-9]/g, '-')
write(`${top}/claude/projects/${folder}/s.jsonl`, `${JSON.stringify({
  timestamp: iso(1100), message: { id: 'm1', model: 'claude-sonnet-5', usage: { input_tokens: 1000000, output_tokens: 0 } },
})}\n`)

// a worktree of `shop` on the branch of the phase
write(`${top}/view/.git`, `gitdir: ${shop}/.git/worktrees/view\n`)
write(`${shop}/.git/worktrees/view/HEAD`, 'ref: refs/heads/apex/v2-07-a\n')
write(`${shop}/.git/worktrees/view/commondir`, '../..\n')

const gate = { __typename: 'StatusContext', context: 'Review gate', state: 'SUCCESS', description: 'critical [area:gate]: review record valid; owner merges', createdAt: iso(4000) }
const green = { __typename: 'CheckRun', name: 'tests', status: 'COMPLETED', conclusion: 'SUCCESS' }
const open = [{
  number: 9, title: 'search', url: 'https://github.com/example/shop/pull/9', isDraft: false, isCrossRepository: false,
  headRefName: 'apex/v2-08-search', mergeStateStatus: 'CLEAN', labels: { nodes: [] },
  commits: { nodes: [{ commit: { statusCheckRollup: { contexts: { totalCount: 2, pageInfo: { hasNextPage: false }, nodes: [gate, green] } } } }] },
}]
const listed = [{ number: 7, title: 'repair', url: 'https://github.com/example/shop/pull/7', headRefName: 'x', state: 'MERGED', mergedAt: iso(3000), isCrossRepository: false }]
const agent = (id: string, state: string) => ({
  orcaSessionId: `orca_session_id:${id}`, state, updatedAt: 8_000_000, worktreeId: `w-${id}`,
  title: 'title of the chat', lastAssistantMessage: 'last words of the chat',
})

/** The answers of the programs; a command line that they would refuse is refused. */
function answer(program: Program, args: string[], at: string): string | null {
  const line = `${program} ${args.join(' ')}`
  if (line === 'orca agent list --json') return JSON.stringify({ result: { agents: [agent('chat-1', 'done'), agent('chat-2', 'working')] } })
  if (line === 'orca agent read orca_session_id:chat-1 --limit 1 --json') {
    return JSON.stringify({ result: { state: 'done', entries: [{ text: 'last words of the chat' }] } })
  }
  if (line === 'apex wave list --json') return JSON.stringify({ runs: at === blog ? [{ run: 'a', alive: true }] : [] })
  if (/^gh api graphql -f query=query\(\$owner.* -F owner=\{owner\} -F name=\{repo\}$/s.test(line)) {
    return JSON.stringify({ data: { repository: { pullRequests: { nodes: open } } } })
  }
  if (line === 'gh pr list --state all --limit 1000 --json number,title,url,headRefName,state,mergedAt,isCrossRepository') {
    return JSON.stringify(listed)
  }
  // the addresses go sorted: the other repository first
  if (/^gh api graphql -f query=query \{ p0: repository\(owner: "example", name: "other"\) \{ pullRequest\(number: 71\) \{ labels.* p1: repository\(owner: "example", name: "shop"\) \{ pullRequest\(number: 7\)/.test(line)) {
    const status = { context: { state: 'SUCCESS', description: 'critical [area:gate]: review record valid at abc1234' } }
    const at = (said: unknown) => ({ pullRequest: { labels: { nodes: [] }, commits: { nodes: [{ commit: { status: said } }] } } })
    return JSON.stringify({ data: { p0: at(null), p1: at(status) } })
  }
  if (/^gh api graphql -f query=query \{ p0: repository\(owner: "example", name: "other"\)/.test(line)) {
    return JSON.stringify({ data: { p0: { pullRequest: { number: 71, title: 'elsewhere', url: 'https://github.com/example/other/pull/71', mergedAt: iso(3500) } } } })
  }
  if (line === 'git rev-list --count --no-merges --ignore-missing refs/heads/apex/v2-07-a --not refs/remotes/origin/HEAD') return '4\n'
  return null
}

const programs: Ask = async (program, args, at) => {
  const out = answer(program, args, at)
  return { ok: out !== null, out: out ?? '' }
}
const without = (gone: Program, how: 'fails' | 'hangs'): Ask => (program, ...rest) =>
  program !== gone ? programs(program, ...rest) : how === 'fails' ? Promise.resolve({ ok: false, out: '' }) : new Promise(() => {})

const memory = (): Memory => ({ files: new Map(), transcripts: new Map(), answers: new Map() })
const input = (more: Partial<Input> = {}): Input => ({
  homes: [shop, blog], roots: [shop, blog], at: `${top}/view`, want: [], now: 9000, memory: memory(), ask: programs, ...more,
})

const SHOP = 'shop:v2/phase/07'
const BLOG = 'blog:v2/phase/07'
const agents = (r: Reading): Agent[] => r.picture.items[SHOP]?.parts.find((p) => p.num === '07.1')?.steps.flatMap((s) => s.agents) ?? []
const of = (r: Reading, id: string) => agents(r).find((a) => a.id === id)
/** What no program can take away: the items, the rows and the agents. */
const shape = (r: Reading) => ({
  active: r.picture.active, view: r.picture.view, items: Object.keys(r.picture.items).sort(),
  rows: r.picture.milestones.flatMap((m) => m.rows.map((row) => `${row.id} ${row.state} ${row.pieces}`)),
  agents: agents(r).map((a) => `${a.id} ${a.title} ${a.state}`),
})

const settle = () => new Promise((done) => setImmediate(done))

test('one whole picture of two projects', async () => {
  const r = await read(input({ wait: true }))
  const called = new Set(r.picture.milestones.flatMap((m) => m.rows).filter((row) => row.id.endsWith('v2/phase/07')).map((row) => row.id)).size
  assert.equal(called, 2, `rows called v2/phase/07 = ${called}, want 2`)
  const got = agents(r).length
  assert.equal(got, 3, `agents of 07.1 = ${got}, want 3`)

  assert.deepEqual(r.picture.projects, [{ id: 'shop', name: 'shop' }, { id: 'blog', name: 'blog' }])
  assert.deepEqual(r.picture.active.toSorted(), [BLOG, SHOP, 'shop:v2/phase/08'])
  assert.equal(r.picture.view, SHOP)
  assert.deepEqual(r.picture.silent, {})
  assert.deepEqual(agents(r).map((a) => [a.id, a.state, a.started, a.usd, a.beats]), [
    ['07.1/T1', 'done', 1100, 2, [1100]], // a million input tokens of Sonnet, at the price of data/prices.json
    ['07.1/T2', 'asking', 1000, null, null],
    ['07.1/T3', 'todo', null, null, null],
  ])
  const item = r.picture.items[SHOP]
  assert.deepEqual([item.stage, item.started, item.ended, item.commits], ['executing', 600, null, 4])
  assert.deepEqual([item.lead.session, item.lead.state, item.lead.since], ['chat-1', 'waiting', 8500])
  assert.equal(r.picture.items[BLOG].lead.state, 'working')
  assert.deepEqual(item.goals, [{ id: 'C1', text: 'goal C1', met: null }])
  assert.equal(r.picture.items['shop:v2/phase/08'].prs?.[0].owner_merges, true)
  const heal = r.picture.milestones.flatMap((m) => m.rows).find((row) => row.id === 'shop:v2/heal/02')
  assert.deepEqual(heal?.prs?.map((p) => p.number), [7, 71])
  assert.equal(r.places[SHOP].lead, 'w-chat-1')
  assert.equal(r.places[SHOP].agents['07.1/T1'].repo, blog)
})

test('what happened has the merged pull requests, newest first', async () => {
  const r = await read(input({ wait: true, want: ['shop:v2/heal/02'] }))
  const events = r.picture.items['shop:v2/heal/02'].events
  assert.deepEqual(events.map((e) => [e.at, e.code, e.number]), [[3500, 'merged', 71], [3000, 'merged', 7]])
})

test('no text of a chat is in the picture or in the memory', async () => {
  const given = input({ wait: true })
  const r = await read(given)
  const all = JSON.stringify([r, [...given.memory.answers]])
  for (const words of ['last words of the chat', 'title of the chat']) assert.ok(!all.includes(words), `the picture holds "${words}"`)
})

test('a first reading does not wait for a program', async () => {
  const first = await Promise.race([read(input({ ask: () => new Promise(() => {}) })), settle().then(() => null)])
  assert.ok(first, `the first picture = ${first ? 'one' : 'none'}, want one`)
  assert.equal(agents(first).length, 3)
  assert.equal(first.picture.items[SHOP].commits, null)
})

for (const gone of ['orca', 'apex', 'gh', 'git'] as const) {
  for (const how of ['fails', 'hangs'] as const) {
    test(`the same picture when ${gone} ${how}`, async () => {
      const good = shape(await read(input({ wait: true })))
      const given = input({ ask: without(gone, how) })
      // each step of a reading rests on the answers of the one before
      for (let i = 0; i < 4; i++) {
        await read(given)
        await settle()
      }
      const r = await read(given)
      const t2 = of(r, '07.1/T2')?.state
      assert.equal(t2, 'asking', `a run whose life is not known = ${t2 === 'failed' ? 'dead' : t2}, want not known`)
      // what rests on the missing program alone goes away with it
      const want = gone === 'gh' ? { ...good, active: good.active.filter((id) => !id.endsWith('08')), items: good.items.filter((id) => !id.endsWith('08')) }
        : gone === 'orca' ? { ...good, active: good.active.filter((id) => id !== BLOG), items: good.items.filter((id) => id !== BLOG) }
        : good
      const got = shape(r)
      assert.deepEqual({ ...got, active: got.active.toSorted() }, { ...want, active: want.active.toSorted() })
      const later = await read({ ...given, now: 9031 })
      const source = { orca: 'orca', apex: 'runs', gh: 'github', git: 'git' }[gone]
      assert.deepEqual(later.picture.silent[source as 'orca'], { at: null }, `${gone} is not named as silent`)
    })
  }
}

test('an Orca that answered once and never again takes the line away, not the item', async () => {
  const given = input({ wait: true })
  await read(given)
  const r = await read({ ...given, wait: false, now: 9060, ask: without('orca', 'hangs') })
  assert.ok(r.picture.active.includes(BLOG), 'the item whose chat Orca listed is gone')
  assert.equal(r.picture.items[BLOG].lead.state, null)
  assert.deepEqual(r.picture.silent, {})
  const later = await read({ ...given, wait: false, now: 9070, ask: without('orca', 'hangs') })
  assert.deepEqual(later.picture.silent.orca, { at: 9000 })
})

// Seen red with a failed list asked again at its own interval: `asks of the list of all, 30 s after it failed = 1, want 2`.
test('a program that failed is due again after 30 seconds, however long its interval is', async () => {
  let asks = 0
  const given = input({ ask: (program, args, ...rest) => {
    if (program !== 'gh' || args[1] !== 'list') return programs(program, args, ...rest)
    asks++
    return Promise.resolve({ ok: false, out: '' })
  } })
  for (const now of [9000, 9029]) {
    await read({ ...given, now })
    await settle()
  }
  assert.equal(asks, 1, `asks of the list of all, 29 s after it failed = ${asks}, want 1`)
  await read({ ...given, now: 9030 })
  await settle()
  assert.equal(asks, 2, `asks of the list of all, 30 s after it failed = ${asks}, want 2`)
})

// Seen red with one key for the question of all named pull requests: `pull requests of the heal = [], want 7, 71, 72`.
test('a pull request that a heal names later is asked for at once', async () => {
  const status = `${shop}/.apex/milestones/v2/heal/02-cleanup/status.md`
  const heal = (named: string) => write(status, `# Heal: Cleanup\nClosed: 1970-01-02\nPull requests: 7, ${named}\n`)
  after(() => heal('example/other#71'))
  const given = input({ wait: true, ask: (program, args, ...rest) => {
    const asked = [...(args.at(-1) ?? '').matchAll(/(p\d+): repository\(owner: "example", name: "other"\) \{ pullRequest\(number: (\d+)\)/g)]
    if (!asked.length) return programs(program, args, ...rest)
    const data = asked.map(([, alias, n]) =>
      [alias, { pullRequest: { number: Number(n), title: 't', url: `https://github.com/example/other/pull/${n}`, mergedAt: iso(3500) } }])
    return Promise.resolve({ ok: true, out: JSON.stringify({ data: Object.fromEntries(data) }) })
  } })
  const numbers = (r: Reading) => r.picture.milestones.flatMap((m) => m.rows).find((row) => row.id === 'shop:v2/heal/02')?.prs?.map((p) => p.number).sort((a, b) => a - b) ?? []
  await read(given)
  const records = given.memory.answers.size
  heal('example/other#71, example/other#72')
  const got = numbers(await read({ ...given, now: 9015 }))
  assert.deepEqual(got, [7, 71, 72], `pull requests of the heal = [${got}], want 7, 71, 72`)
  assert.equal(given.memory.answers.size, records, 'the record of the list before stayed')
})

// Seen red with the view left empty: `view of a project at rest = null, want rest:v1/phase/01`.
test('at rest the view is the item that was at work last, not the newest open one', async () => {
  const rest = `${top}/rest`
  write(`${rest}/.git/HEAD`, 'ref: refs/heads/master\n')
  write(`${rest}/.apex/milestones/v1/phases/01-done/audit.tsv`, audit([100, 'closed']))
  write(`${rest}/.apex/milestones/v1/phases/02-next/context.md`, '# Phase: Next\n')
  const r = await read(input({ homes: [rest], roots: [rest], at: rest, wait: true }))
  assert.equal(r.picture.view, 'rest:v1/phase/01', `view of a project at rest = ${r.picture.view}, want rest:v1/phase/01`)
  assert.ok(r.picture.items['rest:v1/phase/01'])

  // the heal was closed at the noon of 1970-01-02, second 129600
  write(`${rest}/.apex/milestones/v1/heal/01-tidy/status.md`, '# Heal: Tidy\nClosed: 1970-01-02\n')
  const file = `${rest}/.git/apex/runs/r/state.json`
  json(file, {
    branch: 'apex/v1-01-r', part_dir: `${rest}/.apex/milestones/v1/phases/01-done`, state: 'done', step: 'start', started: 90,
    flags: {}, args: { waves: [], done: [] }, workers: {},
  })
  // a second project, whose one phase was at work before both until its run is written again
  const other = `${top}/other`
  write(`${other}/.git/HEAD`, 'ref: refs/heads/master\n')
  write(`${other}/.apex/milestones/v1/phases/01-there/audit.tsv`, audit([80, 'closed']))
  const there = `${other}/.git/apex/runs/s/state.json`
  json(there, {
    branch: 'apex/v1-01-s', part_dir: `${other}/.apex/milestones/v1/phases/01-there`, state: 'done', step: 'start', started: 80,
    flags: {}, args: { waves: [], done: [] }, workers: {},
  })
  utimesSync(there, 90, 90)
  const rows: [string, number, string, number?][] = [
    // seen failing with any run taken first: `a heal closed after the last run = rest:v1/phase/01, want rest:v1/heal/01`
    ['a heal closed after the last run', 200, 'rest:v1/heal/01'],
    ['a run after the heal closed', 200_000, 'rest:v1/phase/01'],
    ['a run of the other project after that', 200_000, 'other:v1/phase/01', 300_000],
  ]
  for (const [name, last, want, late] of rows) {
    utimesSync(file, last, last)
    if (late) utimesSync(there, late, late)
    const got = (await read(input({ homes: [rest, other], roots: [rest, other], at: rest, wait: true }))).picture.view
    assert.equal(got, want, `${name} = ${got}, want ${want}`)
  }
})

test('the gate is asked once about a merged pull request, and the list of tags of its repository says which decided', async () => {
  write(`${shop}/.github/tags.json`, JSON.stringify({ tags: { 'area:gate': { floor: 'critical', description: 'what decides a merge: CI' } } }))
  let gates = 0
  const counting: Ask = (program, args, ...rest) => {
    if (args.join(' ').includes('status { context')) gates++
    return programs(program, args, ...rest)
  }
  const kept = memory()
  const heal = 'shop:v2/heal/02'
  const ask = () => read(input({ wait: true, want: [heal], memory: kept, ask: counting }))
  await ask()
  const later = await read(input({ wait: true, want: [heal], memory: kept, ask: counting, now: 99_000 }))
  const got = later.picture.items[heal].prs?.find((p) => p.number === 7)?.severity
  assert.deepEqual([got?.level, got?.why], ['critical', [{ name: 'gate', text: 'what decides a merge' }]])
  assert.equal(gates, 1, `questions about the gate = ${gates}, want 1`)
})

// Seen red with the tags looked for only in the repositories that are listed: `actual: [ 'high', [], [ 'core', 'docs' ] ]`.
test('a pull request of a repository that is not listed takes its tags from the checkout with that remote', async () => {
  const other = `${top}/elsewhere`
  write(`${other}/.git/HEAD`, 'ref: refs/heads/master\n')
  write(`${other}/.git/config`, '[remote "origin"]\n\turl = https://github.com/Example/other\n')
  json(`${other}/.github/tags.json`, { tags: { 'area:core': { floor: 'high' }, 'area:docs': { floor: 'low' } } })
  const heal = 'shop:v2/heal/02'
  const said: Ask = async (program, args, ...rest) => {
    const got = await programs(program, args, ...rest)
    if (!args.join(' ').includes('status { context')) return got
    const { data } = JSON.parse(got.out)
    const status = { context: { state: 'SUCCESS', description: 'high [area:core, area:docs]: review record valid at abc1234' } }
    data.p0.pullRequest.commits.nodes[0].commit.status = status // the addresses go sorted: #71 is the first
    return { ok: true, out: JSON.stringify({ data }) }
  }
  const r = await read(input({ wait: true, want: [heal], roots: [shop, blog, other], ask: said }))
  const got = r.picture.items[heal].prs?.find((p) => p.number === 71)?.severity
  assert.deepEqual([got?.level, got?.why.map((t) => t.name), got?.also.map((t) => t.name)], ['high', ['core'], ['docs']])
})
