// The worker over a mock host, with a fake runner in place of apex and gh: no process runs, so it is the same on every platform.
import { assert, mockHost, mountWorker, test } from 'orca/testing'
import { DATA } from './fixture'
import type { Result } from './run'
import * as main from './worker'

const ROOT = '/r'
const T1 = 'C:\\ws\\apex\\01-T1'
const HEAD = 'a'.repeat(40)
const SLOW = { ...DATA, cost: { workers: { T1: { usd: 0.5, tokens: 9 } }, phase: { usd: 3, unread: [] } },
  prs: [{ number: 8, title: 'part 2', url: 'https://github.com/o/r/pull/8', head: 'b'.repeat(40), can_arm: true },
    { number: 7, title: 'part 1', url: 'https://github.com/o/r/pull/7', head: HEAD, owner: true, can_merge: true, merge_needs_admin: true }] }

type Call = { cwd: string; tool: string; args: string[] }
function runner(calls: Call[], answers: (c: Call) => Result | undefined = () => undefined) {
  return async (cwd: string, tool: 'apex' | 'gh', args: string[]): Promise<Result> => {
    const c = { cwd, tool, args }
    calls.push(c)
    const a = answers(c)
    if (a) return a
    if (tool === 'apex' && args.join(' ') === 'panel') return { code: 0, stdout: JSON.stringify(DATA), stderr: '' }
    if (tool === 'apex' && args[0] === 'panel') return { code: 0, stdout: JSON.stringify(SLOW), stderr: '' }
    return { code: 0, stdout: '', stderr: '' }
  }
}

type Agents = { terminalId: string; title: null; agent: string; state: string; stateStartedAt: number }[]
const host = (focused: string | null = 'ws-root', agents: Agents = []) =>
  mockHost({
    capabilities: ['workspace:read', 'workspace:write', 'agent:read'],
    results: {
      'workspace.readContext': focused ? { workspaceId: focused, branch: 'apex/v1-01-a', displayName: 'a', terminals: [] } : null,
      'workspace.list': { workspaces: [
        { id: 'ws-root', kind: 'worktree', name: 'a', path: ROOT, branch: 'apex/v1-01-a', hostId: null },
        { id: 'ws-T1', kind: 'worktree', name: 'T1', path: 'c:/ws/apex/01-T1', branch: 'apex-wt/x-T1', hostId: null }
      ], truncated: false },
      'statusBar.update': { ok: true },
      'agents.list': { agents },
      'terminal.list': { terminals: [{ id: 'term-T1' }], truncated: false },
      'terminal.focus': { focused: true },
      'workspace.open': { opened: true }
    }
  })

type Mounted = Awaited<ReturnType<typeof mountWorker>>
/** Mounts the worker on `h` and stops it whatever `body` does, so a failed assertion cannot leave its poll running. */
async function withWorker(h: ReturnType<typeof host>, body: (w: Mounted) => Promise<void>): Promise<void> {
  const w = await mountWorker(main, { host: h, events: ['workspace.changed', 'agent.status.changed'], hooks: ['agent.tool.after'] })
  try {
    await body(w)
  } finally {
    await w.deactivate()
  }
}

const settle = () => new Promise((r) => setTimeout(r, 30))
type Posted = { view: { run: { workers: { unit: string; state: string; tool: { summary: string } | null; usd: number | null }[] } | null; prs: unknown[] | null } | null }
const lastView = (w: { posts: readonly { event: string; payload?: unknown }[] }) =>
  (w.posts.filter((p) => p.event === 'sidebar.changed').at(-1)?.payload as Posted | undefined)?.view ?? null

test('the workspace in view: apex panel runs there, the chip and the panel show its phase, the slow read follows', async () => {
  const calls: Call[] = []
  main.setRunner(runner(calls))
  const h = host()
  await withWorker(h, async (w) => {
    await w.request('sidebar.get')
    await settle()
    await w.request('sidebar.get')
    assert.ok(calls.some((c) => c.cwd === ROOT && c.args.join(' ') === 'panel'))
    assert.ok(calls.some((c) => c.cwd === ROOT && c.args.join(' ') === 'panel --cost --prs'))
    const chip = (h.callsOf('statusBar.update') as Record<string, unknown>[]).at(-1)!
    assert.equal(chip.text, 'apex · 01-a · executing · 1 running · 1 need you')
    const v = lastView(w)!
    assert.equal(v.run!.workers.find((x) => x.unit === 'T1')!.usd, 0.5)
    assert.equal(v.prs!.length, 2)
    assert.deepEqual(w.refusals, [])
  })
})

test("a worker's live state and last tool call come from Orca, matched to its worktree by path", async () => {
  main.setRunner(runner([]))
  await withWorker(host(), async (w) => {
    await w.emit('agent.status.changed', { workspaceId: 'ws-T1', workspaceListId: 'ws-T1', paneKey: 'p', terminalId: 'term-T1', state: 'waiting', receivedAt: 5 })
    await w.hooks.fire('agent.tool.after', { agent: 'claude', workspaceId: null, terminalId: 'term-T1', tool: 'Bash', input: { command: 'python3 tests/test_a.py' } })
    await w.request('sidebar.get')
    const t1 = lastView(w)!.run!.workers.find((x) => x.unit === 'T1')!
    assert.equal(t1.state, 'waiting')
    assert.equal(t1.tool?.summary, 'python3 tests/test_a.py')
  })
})

test("opening a worker focuses its workspace's agent terminal", async () => {
  main.setRunner(runner([]))
  const h = host()
  await withWorker(h, async (w) => {
    await w.request('sidebar.get')
    const r = (await w.request('sidebar.focus', { unit: 'T1' })) as { ok: boolean }
    assert.equal(r.ok, true)
    assert.deepEqual(h.callsOf('terminal.focus'), [{ terminalId: 'term-T1' }])
    const none = (await w.request('sidebar.focus', { unit: 'fix-1' })) as { ok: boolean; message: string }
    assert.equal(none.ok, false)
  })
})

test('a worker started again opens its newest attempt', async () => {
  const [, t1] = DATA.run!.workers
  const run = { ...DATA.run!, workers: [{ ...t1, state: 'stopped', released: true, worktree: 'C:/ws/apex/gone' }, { ...t1, started: 1030 }] }
  main.setRunner(runner([], (c) => c.args[0] === 'panel' ? { code: 0, stdout: JSON.stringify({ ...DATA, run }), stderr: '' } : undefined))
  await withWorker(host(), async (w) => {
    await w.request('sidebar.get')
    assert.equal(((await w.request('sidebar.focus', { unit: 'T1' })) as { ok: boolean }).ok, true)
  })
})

test('the PR actions: arm runs apex tags arm, merge runs gh pr merge pinned to the head, --admin only on the PR the gate holds', async () => {
  const calls: Call[] = []
  main.setRunner(runner(calls))
  const ran = () => calls.filter((c) => c.tool === 'gh' || c.args[0] === 'tags').map((c) => `${c.tool} ${c.args.join(' ')}`)
  await withWorker(host(), async (w) => {
    await w.request('sidebar.get')
    await settle()
    const press = async (input: { kind: 'arm' | 'merge'; pr: number; head: string; admin: boolean }) => (await w.request('sidebar.action', input)) as { ok: boolean; message: string }
    assert.equal((await press({ kind: 'arm', pr: 8, head: 'b'.repeat(40), admin: false })).ok, true)
    assert.equal((await press({ kind: 'merge', pr: 7, head: HEAD, admin: true })).ok, true)
    assert.deepEqual(ran(), ['apex tags arm --pr 8', `gh pr merge 7 --merge --match-head-commit ${HEAD} --admin`])
    // Review round 1, F8 and F14: what the owner pressed must still be what the last read says. Seen red before the fix: each of these ran.
    for (const stale of [
      { kind: 'merge', pr: 7, head: 'c'.repeat(40), admin: true }, // a push came after the card was drawn
      { kind: 'merge', pr: 7, head: HEAD, admin: false }, // the button did not say admin
      { kind: 'merge', pr: 8, head: 'b'.repeat(40), admin: true }, // not a PR he may merge
      { kind: 'arm', pr: 7, head: HEAD, admin: false },
      { kind: 'arm', pr: 99, head: HEAD, admin: false }, // another project's PR
      { kind: 'merge', pr: -7, head: HEAD, admin: true }
    ] as const) assert.equal((await press(stale)).ok, false, JSON.stringify(stale))
    assert.equal(ran().length, 2, ran().join(' | '))
  })
})

// Review round 1, F5. Seen red before the fix: 'working' !== 'waiting'
test('a worker already waiting when the plugin loads is seen waiting, before any status event', async () => {
  main.setRunner(runner([]))
  const h = host('ws-root', [{ terminalId: 'term-T1', title: null, agent: 'claude', state: 'waiting', stateStartedAt: 5 }])
  await withWorker(h, async (w) => {
    await w.request('sidebar.get')
    await settle()
    assert.equal(lastView(w)!.run!.workers.find((x) => x.unit === 'T1')!.state, 'waiting')
    await w.request('sidebar.get')
    assert.deepEqual(h.callsOf('agents.list'), [{ workspaceId: 'ws-T1' }], 'asked once, only for a live worker')
  })
})

test('re-check reruns the Review gate run of the head', async () => {
  const calls: Call[] = []
  main.setRunner(runner(calls, (c) => c.tool === 'gh' && c.args[1] === 'list' ? { code: 0, stdout: '[{"databaseId": 42}]', stderr: '' } : undefined))
  await withWorker(host(), async (w) => {
    await w.request('sidebar.get')
    await settle()
    const r = (await w.request('sidebar.action', { kind: 'recheck', pr: 7, head: HEAD, admin: false })) as { ok: boolean }
    assert.equal(r.ok, true)
    assert.ok(calls.some((c) => c.tool === 'gh' && c.args.join(' ') === 'run rerun 42'))
  })
})

test('the PRs and the cost of the phase before are not shown under the next one of the same checkout', async () => {
  const phase = { ...DATA.phase!, name: '02-b', dir: '/r/.apex/milestones/v1/phases/02-b' }
  let next = false
  main.setRunner(runner([], (c) => !next || c.args[0] !== 'panel' ? undefined
    : { code: 0, stdout: JSON.stringify({ ...DATA, phase, prs: c.args.includes('--prs') ? [] : null }), stderr: '' }))
  await withWorker(host(), async (w) => {
    await w.request('sidebar.get')
    await settle()
    assert.equal(lastView(w)!.prs!.length, 2)
    next = true
    assert.notEqual(((await w.request('sidebar.get')) as Posted).view!.prs?.length, 2)
    await settle()
    assert.deepEqual(lastView(w)!.prs, []) // read again at once, not in 30 s
  })
})

test('a refresh asked for while a slow read runs reads again after it, so the older answer does not stay', async () => {
  const answers: ((r: Result) => void)[] = []
  const slowRead = (prs: unknown[]) => ({ code: 0, stdout: JSON.stringify({ ...SLOW, prs }), stderr: '' })
  main.setRunner(async (_cwd, _tool, args) => args.includes('--prs') ? new Promise((r) => answers.push(r)) : { code: 0, stdout: JSON.stringify(DATA), stderr: '' })
  await withWorker(host(), async (w) => {
    await w.request('sidebar.get')
    await settle()
    assert.equal(answers.length, 1)
    const asked = w.request('sidebar.refresh')
    await settle()
    assert.equal(answers.length, 1)
    answers[0](slowRead(SLOW.prs))
    await settle()
    assert.equal(answers.length, 2)
    answers[1](slowRead([]))
    await asked
    assert.deepEqual(lastView(w)!.prs, [])
  })
})

test('an action that fails without a word gives its exit code', async () => {
  main.setRunner(runner([], (c) => c.args[0] === 'tags' ? { code: 3, stdout: '', stderr: '' } : undefined))
  await withWorker(host(), async (w) => {
    await w.request('sidebar.get')
    await settle()
    assert.deepEqual(await w.request('sidebar.action', { kind: 'arm', pr: 8, head: 'b'.repeat(40), admin: false }), { ok: false, message: 'exit 3' })
  })
})

test('no workspace in view, or apex printing no JSON: the chip hides and the panel gets null', async () => {
  main.setRunner(runner([], () => ({ code: 2, stdout: '', stderr: 'apex: unknown command' })))
  const h = host(null)
  await withWorker(h, async (w) => {
    await w.request('sidebar.get')
    assert.equal((h.callsOf('statusBar.update') as Record<string, unknown>[]).at(-1)!.visible, false)
    assert.equal(lastView(w), null)
  })
})
