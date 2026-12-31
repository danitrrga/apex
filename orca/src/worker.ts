// The sidebar's worker. It reads the picture of the project in view (`reader/`) every 5 s and after an event of Orca, one reading at a
// time, posts it to the panel with what it hears of each agent, and folds it into the status bar item. A click in the panel is carried out
// here: the panel never runs anything itself.
import { realpathSync } from 'node:fs'
import type { OrcaWorkerApi } from 'orca/worker'
import { hearing } from './live.ts'
import type { Opened, Sidebar } from './protocol.ts'
import { checkout, homesOf, showsOf } from './reader/inside.ts'
import type { Ask, Memory, Reading } from './reader/inside.ts'
import { read } from './reader/read.ts'
import { openPanel, runTool, type Runner } from './run.ts'

const EVERY_MS = 5000
const OPEN_MS = 10000

let run: Runner = runTool
/** Tests replace the runner, so no program runs. */
export function setRunner(r: Runner): void {
  run = r
}

let timer: ReturnType<typeof setInterval> | undefined

type Workspace = { id: string; path: string }

const slashed = (path: string) => path.replaceAll('\\', '/').replace(/\/+$/, '')
const same = (a: string, b: string) =>
  process.platform === 'win32' ? slashed(a).toLowerCase() === slashed(b).toLowerCase() : slashed(a) === slashed(b)
const seconds = () => Math.floor(Date.now() / 1000)
/** The path with its links followed, as Plasma writes it; a folder that is gone stays as it is. */
function real(path: string): string {
  try {
    return realpathSync.native(path)
  } catch {
    return path
  }
}

/** The status bar item: the phase in view, how many agents work and whether something waits for the owner. */
function chip({ picture, since }: Sidebar) {
  if (!picture) return { id: 'session', visible: false }
  const items = Object.values(picture.items).filter((i) => i.id === picture.view || picture.active.includes(i.id))
  const viewed = items.find((i) => i.id === picture.view)
  const which = viewed ? `${viewed.kind} ${viewed.num}` : items.length ? `${items.length} at work` : ''
  const working = (viewed ? [viewed] : items).flatMap((i) => i.parts).flatMap((p) => p.steps).flatMap((s) => s.agents)
    .filter((a) => a.state === 'working').length
  const lead = (state: string) => items.some((i) => i.lead.state === state)
  const calls = lead('waiting') ? 'waits for you' : lead('stopped') ? 'stopped' : ''
  const tail = since !== null ? ['no news'] : [working ? `${working} working` : '', calls]
  const text = ['apex', which, ...tail].filter(Boolean).join(' · ')
  const tone = since !== null ? 'neutral' as const : calls ? 'warning' as const : working ? 'accent' as const : 'neutral' as const
  return { id: 'session', visible: true, text, tone, tooltip: viewed?.name ?? 'Apex' }
}

export default function activate(orca: OrcaWorkerApi): void {
  const memory: Memory = { files: new Map(), transcripts: new Map(), answers: new Map() }
  const heard = hearing()
  const out = new Set<Promise<unknown>>() // the programs that have not answered
  let workspaces: Workspace[] = []
  let reading: Reading | null = null
  let shown: Sidebar = { picture: null, none: false, since: null, live: {} }
  let wanted: string | null = null
  let lastProblem = ''

  const problem = (p: string) => {
    if (p && p !== lastProblem) orca.log(p)
    lastProblem = p
  }

  const ask: Ask = (program, args, folder, ms) => {
    const answer = run(folder, program, args, ms).then((r) => ({ ok: r.code === 0, out: r.stdout }))
    const settled = () => void out.delete(answer)
    out.add(answer)
    void answer.then(settled, settled)
    return answer
  }

  function live({ places, picture }: Reading): Sidebar['live'] {
    const all: Sidebar['live'] = {}
    for (const [id, { agents }] of Object.entries(places)) {
      for (const agent of picture.items[id].parts.flatMap((p) => p.steps).flatMap((s) => s.agents)) {
        // Orca gives the folder of a removed worktree to a later one: only an agent still at work is heard there
        if (agent.state !== 'working' && agent.state !== 'asking') continue
        const path = agents[agent.id]?.worktree
        const workspace = path ? workspaces.find((w) => same(w.path, path)) : undefined
        const said = workspace && heard.of(workspace.id, seconds())
        if (said) (all[id] ??= {})[agent.id] = said
      }
    }
    return all
  }

  async function readOnce(): Promise<void> {
    try {
      const context = await orca.host.call('workspace.readContext')
      const listed = await orca.host.call('workspace.list')
      const { projects } = await orca.host.call('project.list')
      workspaces = listed.workspaces.filter((w) => w.hostId === null || w.hostId === 'local')
      const at = workspaces.find((w) => w.id === context?.workspaceId)?.path
      const home = at && (checkout(at)?.main ?? at)
      const roots = projects.filter((p) => p.kind === 'git' && p.hostId === 'local').map((p) => p.path)
      // a repository of somebody else can name any folder: only a project that the owner opened in Orca is looked at, by Orca's path
      const linked = home ? showsOf(home).flatMap((name) => roots.find((r) => same(r, name) || same(real(r), name)) ?? []) : []
      const homes = home ? [home, ...linked] : []
      // whether there is a project is read from its files alone: a program that refuses says nothing about it
      if (!at || !homesOf(homes).length) {
        reading = null
        shown = { picture: null, none: true, since: null, live: {} }
      } else {
        reading = await read({ homes, roots, at, want: wanted ? [wanted] : [], now: seconds(), memory, ask })
        shown = { picture: reading.picture, none: false, since: null, live: live(reading) }
      }
      problem('')
    } catch (e) {
      problem(`reading failed: ${e instanceof Error ? e.message : String(e)}`)
      shown = { ...shown, since: shown.picture?.at ?? null }
    }
    void orca.host.call('statusBar.update', chip(shown)).catch(() => undefined)
    orca.panels.post('sidebar.changed', shown)
  }

  let running: Promise<void> | null = null
  let again = false
  /** One reading at a time; it ends after a reading that began once this was called. */
  function refresh(): Promise<void> {
    again = true
    running ??= (async () => {
      while (again) {
        again = false
        await readOnce()
      }
      running = null
    })()
    return running
  }
  const current = async () => {
    await refresh()
    return shown
  }

  /** An agent's report in an editor tab of the repository it lies in, by Orca's API or else by its CLI. */
  async function openReport(repo: string, report: string): Promise<boolean> {
    const main = workspaces.find((w) => same(w.path, repo))
    if (main) {
      try {
        await orca.host.call('editor.open', { workspaceId: main.id, path: slashed(report).slice(slashed(repo).length + 1) })
        await orca.host.call('workspace.open', { workspaceId: main.id }) // the tab opens out of sight
        return true
      } catch (e) {
        orca.log(`editor.open of ${report} failed: ${e instanceof Error ? e.message : String(e)}`)
      }
    }
    return (await run(repo, 'orca', ['file', 'open', report, '--worktree', `path:${repo}`, '--focus', '--json'], OPEN_MS)).code === 0
  }

  async function open(id: string, agentId: string | undefined, report: boolean): Promise<Opened> {
    const done: Opened = { ok: true, message: '' }
    const item = reading?.picture.items[id]
    const places = reading?.places[id]
    if (!item || !places) return { ok: false, message: 'this is no longer in the picture' }
    if (agentId === undefined) {
      const lead = workspaces.find((w) => w.id === places.lead)
      if (!lead) return { ok: false, message: "the orchestrator's chat is in no workspace here" }
      await orca.host.call('workspace.open', { workspaceId: lead.id })
      return done
    }
    const part = item.parts.find((p) => p.steps.some((s) => s.agents.some((a) => a.id === agentId)))
    const agent = part?.steps.flatMap((s) => s.agents).find((a) => a.id === agentId)
    const place = places.agents[agentId]
    const path = place?.worktree
    // a finished agent has no workspace any more; Orca gives the folder of a removed one to a later agent, so the folder of one that no
    // longer works is its own only while it has a branch of its run
    const running = agent?.state === 'working' || agent?.state === 'asking'
    const own = (folder: string) => running || checkout(folder)?.branch?.startsWith(`apex-wt/${place.run}-`)
    const workspace = path && !report && agent?.state !== 'done' ? workspaces.find((w) => same(w.path, path) && own(w.path)) : undefined
    if (workspace) {
      const { agents } = await orca.host.call('agents.list', { workspaceId: workspace.id })
      // never the first of `terminal.list`: in the workspace of a chat that is an empty shell
      const terminal = agents.find((a) => a.terminalId && a.state !== 'done')?.terminalId
      if (terminal && (await orca.host.call('terminal.focus', { terminalId: terminal })).focused) return done
      await orca.host.call('workspace.open', { workspaceId: workspace.id })
      return done
    }
    if (place?.report && (await openReport(place.repo, place.report))) return done
    const pr = item.prs?.filter((p) => p.part === part?.num).at(-1)
    return pr ? { ...done, url: pr.url } : { ok: false, message: 'there is nothing to open' }
  }

  orca.events.on('workspace.changed', () => void refresh())
  orca.events.on('agent.status.changed', (e) => {
    const workspace = e.workspaceListId ?? e.workspaceId
    if (workspace && e.terminalId) heard.tie(e.terminalId, workspace)
    void refresh()
  })
  orca.hooks.on('agent.tool.after', (e) => heard.call(e, seconds()))

  orca.commands.register('open', async () => {
    const r = await openPanel()
    if (r.code !== 0) orca.log(`opening the panel failed: ${r.stderr.trim() || `exit ${r.code}`}`)
  })
  orca.panels.handle('sidebar.get', current)
  orca.panels.handle('sidebar.item', (input) => {
    wanted = (input as { id: string }).id
    return current()
  })
  orca.panels.handle('sidebar.refresh', async () => {
    for (const answer of memory.answers.values()) answer.asked = -Infinity
    await refresh()
    await Promise.allSettled(out)
    return current()
  })
  orca.panels.handle('sidebar.open', (input) => {
    const { item, agent, report } = input as { item: string; agent?: string; report?: boolean }
    return open(item, agent, report === true)
  })

  void refresh()
  timer = setInterval(() => void refresh(), EVERY_MS)
}

/** Orca awaits it before stopping the worker; the tests rely on it to let the process end. */
export function deactivate(): void {
  clearInterval(timer)
}
