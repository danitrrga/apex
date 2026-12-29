// What the sidebar shows, as pure functions over `apex panel`'s JSON and Orca's live agent facts: no host, no process, no clock of its own
// (every function that needs the time takes `now`). The worker gathers the facts; the panel only draws the View.
// referent: marshal-factory-v2 apps/web/src/live/timeline.ts and components/job/replay/model.ts @641b310a (MIT): a typed view folded
// from raw facts apart from the drawing, in words of its own.

export type Stage = 'discuss' | 'premortem' | 'planning' | 'postmortem' | 'executing' | 'reviewing' | 'phase-review' | 'closed'
/** The session stages in order (apex's `stages.SESSION_ORDER`). */
export const STAGES: Stage[] = ['discuss', 'premortem', 'planning', 'postmortem', 'executing', 'reviewing', 'phase-review', 'closed']

export type PanelWorker = {
  unit: string | null
  role: string | null
  agent: string | null
  model: string | null
  state: string | null
  released: boolean
  asking: boolean
  line: string | null
  started: number | null
  worktree: string | null
}
export type PanelRun = {
  run: string | null
  part: string
  state: string | null
  alive: boolean
  step: string | null
  started: number | null
  result: { status?: string; why?: string } | null
  waves: { n: number | null; tasks: string[] }[]
  workers: PanelWorker[]
}
export type PanelPhase = {
  name: string
  dir: string
  milestone: string
  stage: string | null
  part: number | null
  parts: number | null
  branch: string | null
  progress: number | null
}
export type RoadmapRow = { name: string; stage: string | null; open: boolean; current: boolean; parts: { name: string; stage: string | null }[] }
export type ActivityRow = { at: string; kind: string; text: string }
export type PanelPr = {
  number: number
  title: string | null
  url: string | null
  head_ref?: string | null
  state?: string
  head?: string
  severity?: string | null
  tags?: string[]
  gate?: { state: string | null; text: string } | null
  checks?: { passed: number; total: number; failed: string[]; pending: string[] }
  armed?: boolean
  merge_state?: string | null
  owner?: boolean
  action?: string
  why?: string
  can_arm?: boolean
  can_merge?: boolean
  merge_needs_admin?: boolean
  error?: string
}
export type PanelCost = { workers: Record<string, { usd: number | null; tokens: number | null }>; phase: { usd: number | null; unread: string[] } }
export type PanelData = {
  project: string | null
  phase: PanelPhase | null
  candidates: string[]
  roadmap: RoadmapRow[]
  run: PanelRun | null
  activity: ActivityRow[]
  cost: PanelCost | null
  prs: PanelPr[] | null
  prs_error?: string
}

/** Orca's word for an agent's state. */
export type AgentState = 'working' | 'blocked' | 'waiting' | 'done'
/** A worker as the sidebar draws it: `working` and `waiting` live, `done` and `failed` settled. */
export type WorkerState = 'working' | 'waiting' | 'done' | 'failed' | 'starting'
export type LastTool = { name: string; summary: string; at: number }
/** What Orca told the worker about one workspace: its agent's state and its last tool call. */
export type Live = { workspaceId: string | null; terminalId: string | null; state: AgentState | null; since: number | null; tool: LastTool | null }

export type WorkerView = {
  unit: string
  role: string
  model: string
  state: WorkerState
  started: number | null
  line: string | null
  tool: LastTool | null
  usd: number | null
  canOpen: boolean
}
export type View = {
  project: string | null
  phase: PanelPhase | null
  candidates: string[]
  roadmap: RoadmapRow[]
  run: (Omit<PanelRun, 'workers'> & { workers: WorkerView[] }) | null
  activity: ActivityRow[]
  prs: PanelPr[] | null
  prsError: string | null
  phaseUsd: number | null
  costRead: boolean
  updatedAt: number
}

/** The JSON `apex panel` printed, or null when it printed none (an apex without the command, a crash). */
export function parsePanel(stdout: string): PanelData | null {
  try {
    const d = JSON.parse(stdout)
    return d && typeof d === 'object' && Array.isArray(d.roadmap) && Array.isArray(d.activity) ? (d as PanelData) : null
  } catch {
    return null
  }
}

/** A path compared as Windows and git print it alike: forward slashes, no trailing slash, lower case. */
export function samePath(p: string): string {
  return p.replace(/\\/g, '/').replace(/\/+$/, '').toLowerCase()
}

/** The replies `apex wave run` itself counts as a good end. */
const GOOD = /^(done|reviewed|verdicts)(?:\s|$)/

/** The model as the sidebar names it: `opus` → `Opus`, `claude-sonnet-5-5` → `Sonnet 5.5`. */
export function modelName(model: string | null, agent: string | null): string {
  if (!model) return agent ? cap(agent) : '—'
  if (model.startsWith('gemini-')) return model.split('-').filter((x) => !/^(low|medium|high|xhigh)$/.test(x)).map(cap).join(' ')
  const m = model.replace(/^claude-/, '').match(/^([a-z]+)(?:-(\d+)(?:-(\d+))?)?/i)
  if (!m) return model
  return [cap(m[1]), m[2] ? (m[3] ? `${m[2]}.${m[3]}` : m[2]) : ''].filter(Boolean).join(' ')
}

function cap(s: string): string {
  return s.charAt(0).toUpperCase() + s.slice(1)
}

/** One line for a tool call: a Bash command's first line, an edited or read file's path, a search's pattern, else the tool name. */
export function toolSummary(tool: string, input: unknown): string {
  const i = (input && typeof input === 'object' ? input : {}) as Record<string, unknown>
  const str = (k: string) => (typeof i[k] === 'string' ? (i[k] as string) : '')
  const first = (s: string) => s.split('\n')[0].trim()
  const file = str('file_path') || str('path') || str('notebook_path')
  if (tool === 'Bash' && str('command')) return first(str('command'))
  if (file) return file.replace(/\\/g, '/').split('/').slice(-3).join('/')
  if (str('pattern')) return str('pattern')
  if (str('description')) return first(str('description'))
  if (str('url')) return str('url')
  if (str('query')) return first(str('query'))
  return ''
}

function workerState(w: PanelWorker, live: Live | undefined, alive: boolean): WorkerState {
  if (w.released) return w.line && GOOD.test(w.line) ? 'done' : 'failed'
  if (w.asking || live?.state === 'waiting' || live?.state === 'blocked') return 'waiting'
  if (live?.state === 'working') return 'working'
  if (!alive) return 'failed' // the run's process ended without releasing it, and Orca sees no agent at work there
  if (w.state === 'running') return 'working'
  if (live?.state === 'done') return 'working' // the turn ended; apex has not released the worker yet
  return 'starting'
}

/** The View of one read: `apex panel`'s data, the newest cost and PR read (or why it failed), and what Orca said about each worker's
 *  workspace (by path). */
export function view(data: PanelData, slow: PanelData | null, liveByPath: Map<string, Live>, now: number, slowError: string | null = null): View {
  const cost = slow?.cost ?? null
  // A worker started again counts once, as its newest attempt.
  const newest = new Map<string, PanelWorker>()
  for (const w of [...(data.run?.workers ?? [])].sort((a, b) => (a.started ?? 0) - (b.started ?? 0))) newest.set(w.unit ?? '?', w)
  const workers = [...newest.values()].map((w): WorkerView => {
    const live = w.worktree ? liveByPath.get(samePath(w.worktree)) : undefined
    const state = workerState(w, live, data.run?.alive ?? false)
    return {
      unit: w.unit ?? '?',
      role: w.role ?? 'worker',
      model: modelName(w.model, w.agent),
      state,
      started: w.started,
      line: w.line ?? (state === 'failed' && !w.released ? 'its run stopped before it finished' : null),
      tool: live?.tool ?? null,
      usd: w.unit ? (cost?.workers[w.unit]?.usd ?? null) : null,
      canOpen: Boolean(live?.workspaceId)
    }
  })
  const order: Record<WorkerState, number> = { waiting: 0, working: 1, starting: 2, failed: 3, done: 4 }
  workers.sort((a, b) => order[a.state] - order[b.state] || (a.started ?? 0) - (b.started ?? 0))
  return {
    project: data.project,
    phase: data.phase,
    candidates: data.candidates,
    roadmap: data.roadmap,
    run: data.run ? { ...data.run, workers } : null,
    activity: data.activity,
    prs: slow ? slow.prs : null,
    prsError: slow ? (slow.prs_error ?? null) : slowError,
    phaseUsd: cost?.phase.usd ?? null,
    costRead: Boolean(cost),
    updatedAt: now
  }
}

/** How many workers of the run are live (working, waiting or starting). */
export function running(v: View): number {
  return (v.run?.workers ?? []).filter((w) => w.state === 'working' || w.state === 'waiting' || w.state === 'starting').length
}

/** What waits for the owner: a worker waiting on him, a run that stopped for him (`needs-owner`) and a PR whose move is his. */
export function needsYou(v: View): number {
  const run = v.run
  const stopped = run && !run.alive && v.phase?.stage !== 'closed' && (run.result?.status ?? run.state) === 'needs-owner'
  return (run?.workers ?? []).filter((w) => w.state === 'waiting').length + (stopped ? 1 : 0) + (v.prs ?? []).filter((p) => p.owner).length
}

export type Chip = { visible: boolean; text: string; tooltip: string; tone: 'neutral' | 'accent' | 'warning' }

/** The status bar item: the phase and its stage, then what runs and what waits. */
export function chip(v: View | null): Chip {
  if (!v || !v.project) return { visible: false, text: '', tooltip: '', tone: 'neutral' }
  if (!v.phase) {
    const n = v.candidates.length
    return { visible: true, text: `apex · ${n ? `${n} open phase${n === 1 ? '' : 's'}` : 'no phase'}`, tooltip: v.project, tone: 'neutral' }
  }
  const live = running(v)
  const waits = needsYou(v)
  const tail = [live ? `${live} running` : '', waits ? `${waits} need you` : ''].filter(Boolean)
  return {
    visible: true,
    text: ['apex', v.phase.name, v.phase.stage ?? 'no stage', ...tail].join(' · '),
    tooltip: `${v.project} · ${v.phase.milestone}/${v.phase.name}${v.phase.branch ? ` · ${v.phase.branch}` : ''}`,
    tone: waits ? 'warning' : live ? 'accent' : 'neutral'
  }
}

/** Where a stage sits against the phase's: done before it, current, upcoming after it. */
export function stageState(stage: Stage, current: string | null): 'done' | 'current' | 'upcoming' {
  const at = current ? STAGES.indexOf(current as Stage) : -1
  const i = STAGES.indexOf(stage)
  if (current === 'closed') return 'done'
  return at < 0 ? 'upcoming' : i < at ? 'done' : i === at ? 'current' : 'upcoming'
}

/** What the head of the plan says: a cancelled phase has no step on the line. */
export function planStep(stage: string | null): string {
  if (stage === 'cancelled') return stage
  const steps = STAGES.length - 1 // `closed` is no step
  const at = stage ? STAGES.indexOf(stage as Stage) : 0
  return `step ${Math.min(at + 1, steps)} of ${steps}`
}

/** A phase's mark in the milestone's list. A cancelled one, in view or not, takes the only mark that says neither done nor to come. */
export function rowState(r: RoadmapRow): 'done' | 'current' | 'upcoming' | 'failed' {
  return r.stage === 'cancelled' ? 'failed' : r.current ? 'current' : r.open ? 'upcoming' : 'done'
}

/** Where part `n` (from 1), at its own `stage`, sits in the phase's plan. A closed phase closes them all, a cancelled one none. */
export function partState(n: number, stage: string | null, phase: { stage: string | null; part: number | null }): 'done' | 'current' | 'upcoming' {
  if (phase.stage === 'closed' || stage === 'closed' || (phase.part !== null && n < phase.part)) return 'done'
  return phase.part === n && ['executing', 'reviewing', 'phase-review'].includes(phase.stage ?? '') ? 'current' : 'upcoming'
}

/** `4s`, `12m`, `3h 5m`, `2d`: a short span. */
export function span(seconds: number): string {
  const s = Math.max(0, Math.round(seconds))
  if (s < 60) return `${s}s`
  if (s < 3600) return `${Math.floor(s / 60)}m`
  if (s < 86400) return `${Math.floor(s / 3600)}h ${Math.floor((s % 3600) / 60)}m`
  return `${Math.floor(s / 86400)}d`
}

/** `$0.42`, `$12.30`, `<$0.01`, or `—` for a figure nobody could read (never `$0`). */
export function usd(n: number | null): string {
  if (n === null || n === undefined) return '—'
  if (n > 0 && n < 0.01) return '<$0.01'
  return `$${n.toFixed(2)}`
}
