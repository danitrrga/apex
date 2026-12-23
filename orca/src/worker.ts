// The sidebar's worker. For the workspace in view it runs `apex panel` (every 5 s and on each workspace or agent event) and, less often,
// `apex panel --cost --prs` (every 30 s, and after an action); it keeps what Orca says about each agent (its state from
// `agent.status.changed`, its last tool call from the `agent.tool.after` hook) by workspace, and joins the two by the worker's worktree path
// into one View that it posts to the panel and folds into the status bar item. The panel asks it to open a worker's terminal and to run
// a PR's action; it never runs anything itself.
import type { OrcaWorkerApi } from 'orca/worker'
import { chip, parsePanel, samePath, toolSummary, view, type Live, type PanelData, type View } from './model'
import { openPanel, runTool, type Runner } from './run'

const EVERY_MS = 5000
const SLOW_EVERY_MS = 30000
const FAST_TIMEOUT_MS = 15000
const SLOW_TIMEOUT_MS = 120000
const ACTION_TIMEOUT_MS = 120000

let run: Runner = runTool
/** Tests replace the runner, so no real apex or gh runs. */
export function setRunner(r: Runner): void {
  run = r
}

type Here = { id: string; path: string }
type Agent = { state: Live['state']; since: number; terminalId: string | null }

let timer: ReturnType<typeof setInterval> | undefined

export default function activate(orca: OrcaWorkerApi): void {
  const agents = new Map<string, Agent>() // workspace id -> its agent's last state
  const tools = new Map<string, Live['tool']>() // workspace id or terminal id -> the last tool call
  const terminalWorkspace = new Map<string, string>() // terminal id -> workspace id, from the status events
  const asked = new Set<string>() // the workspaces whose agent `agents.list` was asked for
  let slow: { path: string; at: number; data: PanelData | null; error: string | null } | null = null
  let slowRunning: Promise<void> | null = null
  let current: View | null = null
  let currentPath = '' // where `current` was read: a PR's action runs there, not in a workspace opened since
  let lastData: PanelData | null = null // the newest fast read: the View keeps only what it draws, not the worktrees
  let here: Here | null = null
  let rows: { id: string; path: string }[] = []
  let lastProblem = ''

  const problem = (p: string) => {
    if (p !== lastProblem) orca.log(p)
    lastProblem = p
  }

  async function locate(): Promise<Here | null> {
    const ctx = await orca.host.call('workspace.readContext')
    const list = await orca.host.call('workspace.list')
    rows = list.workspaces.filter((w) => w.hostId === null || w.hostId === 'local').map((w) => ({ id: w.id, path: w.path }))
    const found = ctx?.workspaceId ? list.workspaces.find((w) => w.id === ctx.workspaceId) : undefined
    return found && (found.hostId === null || found.hostId === 'local') ? { id: found.id, path: found.path } : null
  }

  function liveByPath(): Map<string, Live> {
    const out = new Map<string, Live>()
    for (const row of rows) {
      const a = agents.get(row.id)
      const tool = tools.get(row.id) ?? (a?.terminalId ? tools.get(a.terminalId) : undefined) ?? null
      out.set(samePath(row.path), { workspaceId: row.id, terminalId: a?.terminalId ?? null, state: a?.state ?? null, since: a?.since ?? null, tool })
    }
    return out
  }

  /** The status events only tell what changes after the plugin loads: the agent of each live worker is asked for once. */
  async function seedAgents(data: PanelData): Promise<void> {
    const live = (data.run?.workers ?? []).filter((w) => !w.released && w.worktree).map((w) => samePath(w.worktree!))
    const ids = rows.filter((x) => live.includes(samePath(x.path)) && !agents.has(x.id) && !asked.has(x.id)).map((x) => x.id)
    await Promise.all(ids.map(async (id) => {
      asked.add(id)
      const { agents: found } = await orca.host.call('agents.list', { workspaceId: id }).catch(() => ({ agents: [] }))
      const a = found.find((x) => x.state === 'waiting' || x.state === 'blocked') ?? found.find((x) => x.state === 'working') ?? found[0]
      if (a && !agents.has(id)) agents.set(id, { state: a.state, since: a.stateStartedAt, terminalId: a.terminalId })
    }))
  }

  function publish(v: View | null): void {
    current = v
    currentPath = here?.path ?? ''
    const c = chip(v)
    void orca.host.call('statusBar.update', c.visible ? { id: 'session', visible: true, text: c.text, tooltip: c.tooltip, tone: c.tone }
      : { id: 'session', visible: false }).catch(() => undefined)
    orca.panels.post('sidebar.changed', { view: v })
  }

  async function readSlow(path: string, force = false): Promise<void> {
    if (!force && (slowRunning || (slow && slow.path === path && Date.now() - slow.at < SLOW_EVERY_MS))) return
    while (slowRunning) await slowRunning // it began before what `force` wants to see
    let ended = () => {}
    slowRunning = new Promise((resolve) => { ended = resolve })
    try {
      const r = await run(path, 'apex', ['panel', '--cost', '--prs'], SLOW_TIMEOUT_MS)
      const data = parsePanel(r.stdout)
      const error = data ? null : `exit ${r.code} ${r.stderr.trim().split('\n').pop() ?? ''}`.trim()
      slow = { path, at: Date.now(), data, error }
      if (error) problem(`apex panel --cost --prs in ${path}: ${error}`)
    } finally {
      slowRunning = null
      ended()
    }
    if (here?.path === path) await refresh()
  }

  async function read(): Promise<View | null> {
    here = await locate()
    if (!here) return null
    const r = await run(here.path, 'apex', ['panel'], FAST_TIMEOUT_MS)
    const data = parsePanel(r.stdout)
    if (!data) {
      problem(`apex panel in ${here.path}: exit ${r.code} ${r.stderr.trim().split('\n').pop() ?? ''}`)
      return null
    }
    lastProblem = ''
    lastData = data
    await seedAgents(data)
    if (slow?.data && slow.path === here.path && slow.data.phase?.dir !== data.phase?.dir) slow = null // of the phase before
    if (data.phase) void readSlow(here.path)
    const mine = slow?.path === here.path ? slow : null
    return view(data, mine?.data ?? null, liveByPath(), Date.now(), mine?.error ?? null)
  }

  let busy = false
  let again = false
  /** One read at a time; an event during a read asks for one more after it. */
  async function refresh(): Promise<View | null> {
    if (busy) {
      again = true
      return current
    }
    busy = true
    try {
      do {
        again = false
        let v: View | null = null
        try {
          v = await read()
        } catch (e) {
          problem(`reading the workspace failed: ${e instanceof Error ? e.message : String(e)}`)
        }
        publish(v)
      } while (again)
    } finally {
      busy = false
    }
    return current
  }

  orca.events.on('workspace.changed', () => void refresh())
  orca.events.on('agent.status.changed', (e) => {
    const ws = e.workspaceListId ?? e.workspaceId
    if (!ws) return
    if (e.terminalId) terminalWorkspace.set(e.terminalId, ws)
    agents.set(ws, { state: e.state, since: e.receivedAt, terminalId: e.terminalId ?? null })
    void refresh()
  })
  orca.hooks.on('agent.tool.after', (e) => {
    const last = { name: e.tool, summary: toolSummary(e.tool, e.input), at: Date.now() }
    const ws = e.terminalId ? (terminalWorkspace.get(e.terminalId) ?? e.workspaceId) : e.workspaceId
    if (ws) tools.set(ws, last)
    if (e.terminalId) tools.set(e.terminalId, last)
  })

  orca.commands.register('open', async () => {
    const r = await openPanel()
    if (r.code !== 0) orca.log(`opening the panel failed: ${r.stderr.trim() || `exit ${r.code}`}`)
  })
  orca.panels.handle('sidebar.get', async () => ({ view: await refresh() }))
  orca.panels.handle('sidebar.refresh', async () => {
    if (here) await readSlow(here.path, true)
    return { view: await refresh() }
  })
  orca.panels.handle('sidebar.focus', async (input) => {
    const unit = (input as { unit?: string } | null)?.unit
    const wt = lastData?.run?.workers.filter((w) => w.unit === unit).at(-1)?.worktree ?? null
    const ws = wt ? rows.find((r) => samePath(r.path) === samePath(wt)) : undefined
    if (!ws) return { ok: false, message: `no Orca workspace holds ${unit ?? 'that worker'}'s worktree` }
    const terminal = agents.get(ws.id)?.terminalId ?? (await orca.host.call('terminal.list', { workspaceId: ws.id })).terminals[0]?.id
    if (terminal) {
      const r = await orca.host.call('terminal.focus', { terminalId: terminal })
      if (r.focused) return { ok: true, message: '' }
    }
    await orca.host.call('workspace.open', { workspaceId: ws.id })
    return { ok: true, message: '' }
  })
  orca.panels.handle('sidebar.action', async (input) => {
    const a = (input ?? {}) as { kind?: string; pr?: number; head?: string; admin?: boolean }
    const pr = current?.prs?.find((p) => p.number === a.pr)
    // The panel may show an older read than this one: what the owner pressed must still be what the last read says of that PR.
    const same = pr && pr.head === a.head && (a.kind === 'recheck' || (a.kind === 'arm' && pr.can_arm)
      || (a.kind === 'merge' && pr.can_merge && Boolean(pr.merge_needs_admin) === Boolean(a.admin)))
    if (!pr || !same) return { ok: false, message: 'this pull request changed since it was drawn: look at it again' }
    const cwd = currentPath
    const result = await act(cwd, a.kind ?? '', pr.number, pr.head ?? '', Boolean(pr.merge_needs_admin))
    await readSlow(cwd, true)
    return result
  })

  void refresh()
  timer = setInterval(() => void refresh(), EVERY_MS)
}

/** A PR's action, as the owner pressed it: arm it (`apex tags arm`), run its Review gate again (`gh run rerun` of the gate's run at the
 *  head), or merge it (`gh pr merge --merge --match-head-commit`, with `--admin` only where the gate holds the PR for the owner). */
export async function act(cwd: string, kind: string, pr: number, head: string, admin: boolean): Promise<{ ok: boolean; message: string }> {
  const say = (r: { code: number; stdout: string; stderr: string }, done: string) =>
    r.code === 0 ? { ok: true, message: done } : { ok: false, message: (r.stderr.trim() || r.stdout.trim()).split('\n').pop() || `exit ${r.code}` }
  if (kind === 'arm') {
    const r = await run(cwd, 'apex', ['tags', 'arm', '--pr', String(pr)], ACTION_TIMEOUT_MS)
    return say(r, (r.stdout.trim().split('\n').pop() ?? '') || `#${pr} armed`)
  }
  if (!/^[0-9a-f]{40}$/.test(head)) return { ok: false, message: 'the PR head is not known yet: refresh and try again' }
  if (kind === 'recheck') {
    const list = await run(cwd, 'gh', ['run', 'list', '--workflow', 'review-gate.yml', '--commit', head, '--limit', '1', '--json', 'databaseId'], ACTION_TIMEOUT_MS)
    let id: number | undefined
    try {
      id = (JSON.parse(list.stdout) as { databaseId: number }[])[0]?.databaseId
    } catch {
      id = undefined
    }
    if (!id) return { ok: false, message: list.code ? say(list, '').message : `no Review gate run at ${head.slice(0, 7)}` }
    return say(await run(cwd, 'gh', ['run', 'rerun', String(id)], ACTION_TIMEOUT_MS), `Review gate of #${pr} runs again`)
  }
  if (kind === 'merge') {
    const args = ['pr', 'merge', String(pr), '--merge', '--match-head-commit', head, ...(admin ? ['--admin'] : [])]
    return say(await run(cwd, 'gh', args, ACTION_TIMEOUT_MS), `#${pr} merged`)
  }
  return { ok: false, message: `unknown action ${kind}` }
}

/** Orca awaits it before stopping the worker; the tests rely on it to let the process end. */
export function deactivate(): void {
  clearInterval(timer)
}
