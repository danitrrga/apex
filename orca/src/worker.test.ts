// The worker over a mock host and a toy project, with a fake runner in place of apex, gh, git and Orca's CLI: no program runs.
import { assert, mockHost, mountWorker, test } from 'orca/testing'
import { mkdirSync, mkdtempSync, realpathSync, rmSync, symlinkSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join } from 'node:path'
import { after } from 'node:test'
import type { Sidebar } from './protocol.ts'
import type { Result, Runner } from './run.ts'
import * as main from './worker.ts'

const top = realpathSync.native(mkdtempSync(join(tmpdir(), 'apex-worker-'))).replaceAll('\\', '/')
after(() => rmSync(top, { recursive: true, force: true, maxRetries: 5 }))
process.env.CLAUDE_CONFIG_DIR = `${top}/claude` // never the real transcripts

function write(path: string, content: string) {
  mkdirSync(dirname(path), { recursive: true })
  writeFileSync(path, content)
}

// A project with a phase of two subphases, each with a run of its own that has a T1, and a phase closed long ago.
const HOME = `${top}/shop`
write(`${HOME}/.git/HEAD`, 'ref: refs/heads/apex/v1-07-x\n')
write(`${HOME}/.git/config`, '[remote "origin"]\n\turl = https://github.com/example/shop.git\n')
const PHASE = `${HOME}/.apex/milestones/v1/phases/07-checkout`
const audit = (stage: string) => `date\tkind\tdetail\trc\n1970-01-01T00:05:00Z\tstage\t${stage}\t\n`
write(`${PHASE}/audit.tsv`, audit('executing'))
write(`${PHASE}/07.1-cart/audit.tsv`, audit('executing'))
write(`${PHASE}/07.2-pay/audit.tsv`, audit('executing'))
write(`${HOME}/.apex/milestones/v1/phases/06-old/audit.tsv`, audit('closed'))
write(`${top}/plain/.git/HEAD`, 'ref: refs/heads/master\n') // a repository without Apex

const worktree = (name: string) => `${top}/wt/${name}`
// a folder the worker reads needs a repository of its own: without one, a temp folder inside a checkout makes it that checkout's
write(`${worktree('07.2-T1')}/.git/HEAD`, 'ref: refs/heads/apex-wt/b-T1\n')
const worker = (unit: string, part: string, more: object = {}) =>
  ({ unit, role: 'executor', agent: 'claude', model: 'sonnet', state: null, released: false, started: 1001, attempt: 1, worktree: worktree(`${part}-${unit}`), ...more })
const done = (report?: string) => ({ released: true, state: 'succeeded', line: 'done r.json commits=1', report })
function runState(id: string, part: string, folder: string, started: number, workers: ReturnType<typeof worker>[]) {
  write(`${HOME}/.git/apex/runs/${id}/state.json`, JSON.stringify({
    branch: 'apex/v1-07-x', part_dir: `${PHASE}/${folder}`, state: 'active', step: 'wave 1', started,
    flags: { orchestrator: 'orca_session_id:chat-1' }, args: { waves: [{ n: 1, tasks: workers.map((w) => ({ id: w.unit })) }] },
    workers: Object.fromEntries(workers.map((w) => [`${w.unit}/1`, w])),
  }))
}
const REPORT = `${HOME}/.git/apex/runs/a/reports/T3/report.json`
write(REPORT, '{}')
runState('a', '07.1', '07.1-cart', 1000, [
  worker('T1', '07.1'), worker('T2', '07.1', { asking: 1500, ask_since: 1500 }), worker('T3', '07.1', done(REPORT)), worker('T4', '07.1', done()),
  // failed, and Orca has since given its folder to T1 of 07.2
  worker('T5', '07.1', { released: true, line: 'failed: broke', worktree: worktree('07.2-T1') }),
])
runState('b', '07.2', '07.2-pay', 2000, [worker('T1', '07.2'), worker('T2', '07.2', done())])

const ITEM = 'shop:v1/phase/07'
const PR = 'https://github.com/example/shop/pull/12'
const merged = [{ number: 12, title: 'cart', url: PR, headRefName: 'apex/v1-07-x', state: 'MERGED', mergedAt: '1970-01-01T00:30:00Z', isCrossRepository: false }]

type Call = { cwd: string; line: string }
/** The answers of the programs; a command line that they would refuse is refused. */
function runner(calls: Call[] = [], gone: string[] = []): Runner {
  return async (cwd, tool, args): Promise<Result> => {
    const line = `${tool} ${args.join(' ')}`
    calls.push({ cwd, line })
    const said = (value: unknown) => ({ code: 0, stdout: JSON.stringify(value), stderr: '' })
    const refused = { code: 1, stdout: '', stderr: `refused: ${line}` }
    if (gone.includes(tool)) return refused
    if (line === 'orca agent list --json') {
      return said({ result: { agents: [{ orcaSessionId: 'orca_session_id:chat-1', state: 'done', updatedAt: Date.now(), worktreeId: 'ws-main' }] } })
    }
    if (line === 'orca agent read orca_session_id:chat-1 --limit 1 --json') return said({ result: { state: 'done' } })
    if (line === `orca file open ${REPORT} --worktree path:${HOME} --focus --json`) return said({ ok: true })
    if (line === 'apex wave list --json') return said({ runs: [{ run: 'a', alive: true }, { run: 'b', alive: true }] })
    if (/^gh api graphql /.test(line)) return said({ data: { repository: { pullRequests: { nodes: [] } } } })
    if (line.startsWith('gh pr list --state all ')) return said(merged)
    return refused
  }
}

type Given = { view?: string; broken?: () => boolean; terminal?: string | null; editor?: boolean; projects?: object[] }
const project = (path: string, more: object = {}) => ({ id: path, name: 'p', kind: 'git', hostId: 'local', path, ...more })
const WORKSPACES = [['ws-main', HOME], ['ws-plain', `${top}/plain`], ['ws-071', worktree('07.1-T1')], ['ws-072', worktree('07.2-T1')], ['ws-bot', `${top}/bot`]]
  .map(([id, path]) => ({ id, kind: 'worktree', name: id, path, branch: null, hostId: null }))
const host = (given: Given = {}) => mockHost({
  results: {
    'workspace.readContext': () => ({ workspaceId: given.view ?? 'ws-main', branch: 'x', displayName: 'x', terminals: [] }),
    'workspace.list': () => {
      if (given.broken?.()) throw new Error('Orca does not answer')
      return { workspaces: WORKSPACES, truncated: false }
    },
    'project.list': { projects: [project(HOME), ...(given.projects ?? [])], truncated: false },
    'statusBar.update': { ok: true },
    'agents.list': { agents: given.terminal ? [{ terminalId: given.terminal, title: null, agent: 'claude', state: 'working', stateStartedAt: 1 }] : [] },
    'terminal.focus': { focused: true },
    'workspace.open': { opened: true },
    'editor.open': () => {
      if (given.editor === false) throw new Error('no editor for this file')
      return { opened: true }
    },
  },
})

type Mounted = Awaited<ReturnType<typeof mountWorker>>
async function withWorker(h: ReturnType<typeof host>, body: (w: Mounted) => Promise<void>): Promise<void> {
  const w = await mountWorker(main, { host: h, events: ['workspace.changed', 'agent.status.changed'], hooks: ['agent.tool.after'] })
  try {
    await body(w)
    assert.deepEqual(w.refusals, [])
  } finally {
    await w.deactivate()
  }
}

const settle = () => new Promise((r) => setImmediate(r))
const posted = (w: Mounted) => w.posts.filter((p) => p.event === 'sidebar.changed').at(-1)?.payload as Sidebar | undefined
/** Reads until the answers of the programs that the first reading started are in the picture. */
async function read(w: Mounted): Promise<Sidebar> {
  for (let i = 0; i < 2; i++) {
    await w.request('sidebar.get')
    await settle()
  }
  await w.request('sidebar.get')
  return posted(w)!
}
const chip = (h: ReturnType<typeof host>) => (h.callsOf('statusBar.update') as { visible: boolean; text?: string; tone?: string }[]).at(-1)!

test('the last picture stays with its age when a reading fails', async () => {
  main.setRunner(runner())
  const real = Date.now
  let broken = false
  try {
    Date.now = () => 9_000_000
    await withWorker(host({ broken: () => broken }), async (w) => {
      await read(w)
      broken = true
      Date.now = () => 9_040_000
      await w.request('sidebar.get')
      const last = posted(w)
      const got = last?.picture ?? null
      assert.ok(got, `picture after a failed reading = ${JSON.stringify(got)}, want the last one, 40 s old`)
      assert.equal(Date.now() / 1000 - last!.since!, 40)
    })
  } finally {
    Date.now = real
  }
})

test('one silent source takes only what rests on it: the page still says who waits', async () => {
  main.setRunner(runner([], ['gh']))
  await withWorker(host(), async (w) => {
    const s = await read(w)
    const lead = s?.picture?.items[ITEM]?.lead.state
    const says = !s?.picture || s.since !== null ? 'no news' : lead === 'waiting' ? 'waits for you' : String(lead)
    assert.equal(says, 'waits for you', `page while GitHub is silent = ${says}, want waits for you`)
    assert.ok(s.picture!.silent.github, 'GitHub is not named as silent')
    assert.equal(s.none, false)
  })
})

test('every program refusing is not a workspace without Apex', async () => {
  main.setRunner(runner([], ['orca', 'apex', 'gh', 'git']))
  await withWorker(host(), async (w) => {
    const s = await read(w)
    assert.equal(s.none, false)
    assert.ok(s.picture!.items[ITEM])
  })
})

test('a click on an agent leads to its own tab, else to its workspace, never that of another run', async () => {
  main.setRunner(runner())
  for (const terminal of [null, 'term-1']) {
    const h = host({ terminal })
    await withWorker(h, async (w) => {
      await read(w)
      await w.request('sidebar.open', { item: ITEM, agent: '07.1/T1' }).catch(() => null)
      if (terminal) return assert.deepEqual(h.callsOf('terminal.focus'), [{ terminalId: 'term-1' }])
      const opened = (h.callsOf('workspace.open') as { workspaceId: string }[])[0]?.workspaceId
      const name = opened === 'ws-071' ? '07.1-T1' : opened === 'ws-072' ? '07.2-T1' : String(opened)
      assert.equal(name, '07.1-T1', `a click on T1 of 07.1 opened ${name}, want 07.1-T1`)
      await w.request('sidebar.open', { item: ITEM })
      assert.deepEqual(h.callsOf('workspace.open').at(-1), { workspaceId: 'ws-main' }, 'the lead: the workspace of its chat')
    })
  }
})

// Seen red with every unfinished agent led to the workspace at its path: `a failed agent focused another's terminal`.
test('a failed agent whose folder another run now has leads to what it left, not to that run', async () => {
  main.setRunner(runner())
  const h = host({ terminal: 'term-1' })
  await withWorker(h, async (w) => {
    await read(w)
    const answer = await w.request('sidebar.open', { item: ITEM, agent: '07.1/T5' })
    assert.deepEqual(h.callsOf('terminal.focus'), [], "a failed agent focused another's terminal")
    assert.deepEqual(answer, { ok: true, message: '', url: PR })
  })
})

test('a finished agent: its report in an editor tab, else by the CLI, else the pull request, else a line', async () => {
  const calls: Call[] = []
  main.setRunner(runner(calls))
  const h = host()
  await withWorker(h, async (w) => {
    await read(w)
    assert.deepEqual(await w.request('sidebar.open', { item: ITEM, agent: '07.1/T3' }), { ok: true, message: '' })
    assert.deepEqual(h.callsOf('editor.open'), [{ workspaceId: 'ws-main', path: '.git/apex/runs/a/reports/T3/report.json' }])
    assert.deepEqual(h.callsOf('workspace.open'), [{ workspaceId: 'ws-main' }], 'the tab opens out of sight')
    assert.deepEqual(await w.request('sidebar.open', { item: ITEM, agent: '07.1/T4' }), { ok: true, message: '', url: PR })
    assert.deepEqual(await w.request('sidebar.open', { item: ITEM, agent: '07.2/T2' }), { ok: false, message: 'there is nothing to open' })
  })
  await withWorker(host({ editor: false }), async (w) => {
    await read(w)
    assert.deepEqual(await w.request('sidebar.open', { item: ITEM, agent: '07.1/T3' }), { ok: true, message: '' })
    assert.ok(calls.some((c) => c.line.startsWith('orca file open ')))
  })
})

test('the chip says apex, the phase, how many work and that something waits; hidden without a project', async () => {
  main.setRunner(runner())
  let broken = false
  const given: Given = { broken: () => broken }
  const h = host(given)
  await withWorker(h, async (w) => {
    await read(w)
    assert.deepEqual([chip(h).text, chip(h).tone], ['apex · phase 07 · 2 working · waits for you', 'warning'])
    broken = true
    await w.request('sidebar.get')
    assert.equal(chip(h).text, 'apex · phase 07 · no news')
    broken = false
    given.view = 'ws-plain'
    await w.request('sidebar.get')
    assert.equal(chip(h).visible, false)
    assert.deepEqual(posted(w), { picture: null, none: true, since: null, live: {} })
  })
})

test('another row is sent once it is asked for, and refresh asks the programs again', async () => {
  const calls: Call[] = []
  main.setRunner(runner(calls))
  await withWorker(host(), async (w) => {
    const old = 'shop:v1/phase/06'
    assert.equal((await read(w)).picture!.items[old], undefined)
    const s = (await w.request('sidebar.item', { id: old })) as Sidebar
    assert.ok(s.picture!.items[old])
    const lists = () => calls.filter((c) => c.line.startsWith('gh pr list ')).length
    const before = lists()
    await w.request('sidebar.refresh')
    assert.equal(lists(), before + 1)
  })
})

test("an agent's last calls go beside the picture, by item and agent", async () => {
  main.setRunner(runner())
  await withWorker(host(), async (w) => {
    await read(w)
    await w.emit('agent.status.changed', { workspaceId: 'x', workspaceListId: 'ws-071', paneKey: 'p', terminalId: 'term-1', state: 'working', receivedAt: 5 })
    await w.hooks.fire('agent.tool.after', { agent: 'claude', workspaceId: null, terminalId: 'term-1', tool: 'Edit', input: { file_path: '/a/thread.ts' } })
    const s = (await w.request('sidebar.get')) as Sidebar
    assert.deepEqual(s.live[ITEM]?.['07.1/T1']?.steps.map(([, words]) => words), ['Editing thread.ts'])
    assert.equal(s.live[ITEM]['07.2/T1'], undefined)
  })
})

// Seen red on the worker that read the folder in view alone: `the picture in a folder that names shop and till: none, want projects
// shop, till`; and with the list of Orca not asked: `projects read = shop, till, elsewhere, want shop, till`; and, the temp folder
// inside a checkout, with no repository of bot's own: `projects read = apex, want shop, till`.
test('a folder without documents shows the projects it names that Orca has, and no other place', async () => {
  const calls: Call[] = []
  main.setRunner(runner(calls))
  // `till` is in Orca by a link to it, `elsewhere` only as a plain folder and on another computer, `far` is named by `till`
  for (const name of ['till', 'elsewhere', 'far']) {
    write(`${top}/${name}/.git/HEAD`, 'ref: refs/heads/master\n')
    write(`${top}/${name}/.apex/milestones/v1/phases/01-x/audit.tsv`, audit('executing'))
  }
  symlinkSync(`${top}/till`, `${top}/till-link`, 'junction')
  write(`${top}/till/.claude/apex.json`, JSON.stringify({ shows: [`${top}/far`] }))
  write(`${top}/bot/.git/HEAD`, 'ref: refs/heads/master\n')
  write(`${top}/bot/.claude/apex.json`, JSON.stringify({ shows: [HOME, `${top}/till`, `${top}/elsewhere`, 7] }))
  const projects = [
    project(`${top}/till-link`), project(`${top}/far`),
    project(`${top}/elsewhere`, { kind: 'folder' }), project(`${top}/elsewhere`, { hostId: 'ssh:box' }),
  ]
  await withWorker(host({ view: 'ws-bot', projects }), async (w) => {
    const picture = (await read(w)).picture
    assert.ok(picture, 'the picture in a folder that names shop and till: none, want projects shop, till')
    const got = picture.projects.map((p) => p.id).join(', ')
    assert.equal(got, 'shop, till', `projects read = ${got}, want shop, till`)
    assert.deepEqual(calls.filter((c) => c.cwd.startsWith(`${top}/elsewhere`)), [], 'a program was started in a place Orca has not opened')
  })
})
