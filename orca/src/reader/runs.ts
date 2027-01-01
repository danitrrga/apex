// Which run belongs where, and the parts of one item as its runs and its plans say them.
import { readdirSync, statSync } from 'node:fs'
import { basename, dirname } from 'node:path'
import { agentId, checkout, fromBranch, fromFolder, kept, named } from './inside.ts'
import type { Built, Doc, DocPart, Home, Memory, Place, Run, Where, Whose, Work } from './inside.ts'
import type { Agent, Event, Lead, Part, Step, Time } from './shape.ts'

/** What `apex wave list` says of each run, by its id: whether it lives. */
export type Alive = ReadonlyMap<string, boolean>

/** A worker of `state.json`, as `apex wave run` records it. */
type Worker = {
  unit: string; role?: string; agent?: string | null; model?: string | null; state?: string | null; released?: boolean
  line?: string | null; started?: number; attempt?: number; worktree?: string | null; asking?: unknown; ask_since?: number | null
  report?: string | null
}
type State = {
  branch?: string; part_dir: string; state?: string; step?: string; started?: number; flags?: { orchestrator?: string | null }
  args?: { from?: string; fix?: unknown; waves?: { n: number; tasks?: { id: string }[] }[]; done?: string[] }
  workers?: Record<string, Worker>
}
/** A step's file, `N-<kind>.json`. */
type StepFile = {
  step?: string; args?: { findings?: string[] }
  result?: {
    ok?: boolean; locked?: unknown[]; findings_check?: { ok?: boolean; open?: string[] }
    criteria?: { id: string; met: string }[]; items?: { id: string }[]; routes?: Record<string, string>
  }
}

const slashed = (path: string) => path.replaceAll('\\', '/')
const fold = (path: string) => (process.platform === 'win32' ? path.toLowerCase() : path)
const under = (path: string, folder: string) => fold(path) === fold(folder) || fold(path).startsWith(`${fold(folder)}/`)
const seconds = (t: number | null | undefined): Time => Math.floor(t ?? 0)

const runsFolder = (repo: string) => `${checkout(repo)?.git}/apex/runs`

function list(folder: string): string[] {
  try {
    return readdirSync(folder)
  } catch {
    return []
  }
}

const modified = (path: string): Time | null => {
  const stat = statSync(path, { throwIfNoEntry: false })
  return stat ? seconds(stat.mtimeMs / 1000) : null
}

function stateOf(memory: Memory, folder: string): State | null {
  const state = kept(memory, `${folder}/state.json`, (text) => JSON.parse(text) as State | null)
  return typeof state?.part_dir === 'string' ? state : null
}

/** The item and part of a run of the repository `repo`, by the first rule that fits; null: nobody's. */
function owner(homes: Home[], repo: string, state: State, docs: Doc[]): Where | null {
  const dir = slashed(state.part_dir).replace(/\/+$/, '')
  const own = homes.find((h) => h.main === repo)
  let home = homes.find((h) => under(dir, `${h.main}/.apex`))
  let path = home && dir.slice(home.main.length + 1)
  if (!home && own && dir.includes('/.fwx/')) {
    home = own
    path = `.apex/${dir.slice(dir.indexOf('/.fwx/') + '/.fwx/'.length)}`
  }
  if (home && path) {
    const where = fromFolder(home, path)
    return where && docs.some((d) => d.id === where.item && under(path, d.folder)) ? where : null
  }
  if (!own || dir.includes('/.apex/')) return null
  const where = fromBranch(own, state.branch ?? '')
  if (!where || !docs.some((d) => d.id === where.item)) return null
  // the folder is a temporary one, and still the one that says which piece: a branch may be named after another
  const num = basename(dir).match(/^(\d+(?:\.\d+)*)-/)?.[1]
  const piece = where.item.includes('/heal/') || num?.includes('.')
  return { item: where.item, part: (piece && num) || null }
}

function doing(state: State, part: string | null): Lead['doing'] {
  const [, step, n] = state.step?.match(/^(start|wave|gate|review|close review|fix|fix base|update)(?: (\d+))?$/) ?? []
  if (!step) return null
  const word = step === 'close review' ? 'review' : step === 'fix base' ? 'fix' : (step as NonNullable<Lead['doing']>['step'])
  const wave = word === 'wave'
  return { step: word, n: wave && n ? Number(n) : null, of: wave ? (state.args?.waves?.length ?? null) : null, part }
}

export function findRuns(homes: Home[], roots: string[], docs: Doc[], alive: Alive, memory: Memory): { runs: Run[]; whose: Whose } {
  const runs: Run[] = []
  const branches: { repo: string; branch: string; id: string; started: Time; where: Where | null }[] = []
  for (const repo of new Set([...homes.map((h) => h.main), ...roots])) {
    const folder = runsFolder(repo)
    for (const id of list(folder)) {
      const state = stateOf(memory, `${folder}/${id}`)
      if (!state) continue
      const where = owner(homes, repo, state, docs)
      const branch = state.branch ?? ''
      const started = seconds(state.started)
      branches.push({ repo, branch, id, started, where })
      if (!where) continue
      const live = state.state === 'active' ? (alive.get(id) ?? null) : false
      runs.push({
        id, repo, branch, ...where, live, started,
        bad: state.state === 'failed' || state.state === 'needs-owner' || (state.state === 'active' && live === false),
        orca: state.flags?.orchestrator?.replace(/^orca_session_id:/, '') ?? null,
        last: modified(`${folder}/${id}/state.json`) ?? started,
        doing: state.state === 'active' && live !== false ? doing(state, where.part) : null,
      })
    }
  }
  runs.sort((a, b) => b.started - a.started)
  branches.sort((a, b) => b.started - a.started)
  const whose: Whose = (repo, branch, by) => {
    const here = branches.filter((r) => r.repo === repo)
    // all parts of a phase share its branch, so a merge is not of a run that began after it; the longest id: one run's name may
    // begin another's
    const run = here.find((r) => r.branch === branch && (by === undefined || r.started <= by)) ??
      here.filter((r) => branch.startsWith(`apex-wt/${r.id}-`)).sort((a, b) => b.id.length - a.id.length)[0]
    if (run) return run.where
    const home = homes.find((h) => h.main === repo)
    const where = home ? fromBranch(home, branch) : null
    return where && docs.some((d) => d.id === where.item) ? where : null
  }
  return { runs, whose }
}

type Ran = { run: Run; state: State; folder: string }
type Try = Ran & { worker: Worker }
type Kind = Step['kind']
/** An agent of a part before its state is known: from a plan, from the waves of a run, or from its workers. */
type Unit = { agent: Agent; unit: string; kind: Kind; wave: number; round: string; tries: Try[] }

const ROLES: Record<string, Agent['role']> = { 'security-reviewer': 'security', 'review-verifier': 'check', reviewer: 'review' }

const blank = (id: string, title: string, role: Agent['role']): Agent => ({
  id, title, role, harness: null, model: null, state: 'todo', needs: [], started: null, ended: null, asked: null, usd: null,
  result: null, beats: null,
})

/** `old`: its part is closed or has a newer run, so a failure is no longer one to act on. */
function stateOfTry({ worker, run }: Try, old: boolean): Agent['state'] {
  if (worker.state === 'stopped') return 'stopped'
  const failed = old ? 'stopped' : 'failed'
  if (worker.released) return /^(done|reviewed|verdicts)(\s|$)/.test(worker.line ?? '') ? 'done' : failed
  if (run.live === false) return failed
  return worker.asking ? 'asking' : 'working'
}

/** The report as the run folder keeps it: the path the worker's record names may be from before a rename. */
function reportOf({ worker, folder }: Try): { path: string; at: Time } | null {
  if (!worker.report) return null
  const name = basename(dirname(slashed(worker.report)))
  if (['', '.', '..'].includes(name)) return null // a worker wrote the path, and these leave the folder of its report
  const path = `${folder}/reports/${name}/report.json`
  const at = modified(path)
  return at === null ? null : { path, at }
}

function result(line: string | null | undefined): Agent['result'] {
  const found = Object.fromEntries([...(line ?? '').matchAll(/\b(commits|findings)=(\d+)/g)].map((m) => [m[1], Number(m[2])]))
  return Object.keys(found).length ? found : null
}

/** The agents of one part: the plan's, then what its runs planned and started, each once. `runs` are oldest first. */
function unitsOf(key: string, plan: DocPart | undefined, runs: Ran[], closed: boolean, cancelled: boolean): Unit[] {
  const units = new Map<string, Unit>()
  const build = (unit: string, wave: number) => {
    const id = agentId(key, unit)
    if (!units.has(id)) units.set(id, { agent: blank(id, unit, 'build'), unit, kind: 'build', wave, round: '', tries: [] })
    return units.get(id) as Unit
  }
  for (const wave of plan?.waves ?? []) {
    for (const agent of wave.agents) {
      const unit = agent.id.slice(agent.id.lastIndexOf('/') + 1)
      units.set(agent.id, { agent: { ...agent }, unit, kind: 'build', wave: wave.n, round: '', tries: [] })
    }
  }
  let done: string[] = []
  let planning: Ran | undefined // the newest run that planned waves
  for (const ran of runs) {
    const { state } = ran
    const waves = state.args?.fix ? [] : (state.args?.waves ?? [])
    for (const wave of waves) for (const task of wave.tasks ?? []) build(task.id, wave.n)
    // a fix or a close plans no wave, so it says nothing about which tasks are done
    if (waves.length) {
      done = state.args?.done ?? []
      planning = ran
    }
  }
  for (const ran of runs) {
    const workers = Object.values(ran.state.workers ?? {}).filter((w) => typeof w?.unit === 'string')
    for (const worker of workers.sort((a, b) => (a.attempt ?? 1) - (b.attempt ?? 1))) {
      const { unit } = worker
      const fix = /^(fix|resolve)/.test(unit)
      const role = fix ? 'fix' : (ROLES[worker.role ?? ''] ?? 'build')
      let found: Unit
      if (role === 'build') found = build(unit, 1)
      else {
        const id = agentId(key, unit, ran.run.id)
        const round = `${ran.run.id}/${fix ? unit : (unit.match(/^r\d+/)?.[0] ?? unit)}`
        found = units.get(id) ?? { agent: blank(id, unit, role), unit, kind: fix ? 'fix' : 'review', wave: 0, round, tries: [] }
        units.set(id, found)
      }
      found.tries.push({ ...ran, worker })
    }
  }
  for (const u of units.values()) {
    const last = u.tries.at(-1)
    if (!last) {
      if (u.kind === 'build' && ((closed && !cancelled) || done.includes(u.unit))) u.agent.state = 'done'
      continue
    }
    const { worker } = last
    // planned again by a newer run that has not started it: still to do
    const again = !closed && planning && planning.run.started > last.run.started && !done.includes(u.unit) &&
      planning.state.args?.waves?.some((w) => w.tasks?.some((t) => t.id === u.unit))
    if (again && ['failed', 'stopped'].includes(stateOfTry(last, false))) continue
    const state = stateOfTry(last, closed || last.run !== runs.at(-1)?.run)
    Object.assign(u.agent, {
      harness: worker.agent ?? u.agent.harness, model: worker.model ?? u.agent.model, state, started: u.tries[0].run.started,
      ended: reportOf(last)?.at ?? (worker.released ? last.run.last : null), asked: state === 'asking' && worker.ask_since ? seconds(worker.ask_since) : null,
      result: result(worker.line),
    })
  }
  return [...units.values()]
}

const firstStart = (units: Unit[]): Time => Math.min(...units.flatMap((u) => u.tries.map((t) => seconds(t.worker.started))))

/** Build steps by wave, then the reviews and fixes as they began; each kind counts on, since every run begins again at `r1`. */
function stepsOf(units: Unit[]): { kind: Kind; n: number; units: Unit[] }[] {
  const groups = new Map<string, Unit[]>()
  for (const u of units) {
    const key = u.kind === 'build' ? `build ${u.wave}` : `${u.kind} ${u.round}`
    groups.set(key, [...(groups.get(key) ?? []), u])
  }
  const all = [...groups.values()]
  const builds = all.filter((g) => g[0].kind === 'build').sort((a, b) => a[0].wave - b[0].wave)
  const others = all.filter((g) => g[0].kind !== 'build').sort((a, b) => firstStart(a) - firstStart(b))
  const count = { review: 0, fix: 0 }
  return [...builds, ...others].map((g) => {
    const { kind, wave } = g[0]
    return { kind, n: kind === 'build' ? wave : ++count[kind], units: g }
  })
}

function eventsOf(part: string | null, steps: ReturnType<typeof stepsOf>): Event[] {
  const events: Event[] = []
  const of = part === null ? {} : { part }
  for (const { kind, n, units } of steps) {
    const word = kind === 'build' ? 'wave' : kind
    const start = firstStart(units)
    if (Number.isFinite(start)) events.push({ at: start, code: `${word}-started`, ...of, n })
    if (units.every((u) => u.agent.ended !== null)) {
      events.push({ at: Math.max(...units.map((u) => u.agent.ended as Time)), code: `${word}-ended`, ...of, n })
    }
    for (const { agent, tries } of units) {
      const last = tries.at(-1)
      if (agent.state === 'failed' && last) events.push({ at: agent.ended ?? last.run.last, code: 'failed', ...of, agent: agent.id })
      if (agent.state === 'asking' && agent.asked !== null) events.push({ at: agent.asked, code: 'asked', ...of, agent: agent.id })
    }
  }
  return events
}

/** The steps a run's folder records, in their order. */
function calls(memory: Memory, folder: string): { kind: string; call: StepFile }[] {
  return list(folder)
    .map((name) => ({ name, m: name.match(/^(\d+)-(.+)\.json$/) }))
    .filter((f) => f.m)
    .sort((a, b) => Number(a.m?.[1]) - Number(b.m?.[1]))
    .flatMap(({ name, m }) => {
      const call = kept(memory, `${folder}/${name}`, (text) => JSON.parse(text) as StepFile | null)
      return call?.result ? [{ kind: m?.[2] as string, call }] : []
    })
}

/** As `findings_cost` of `cost.py` counts them: a finding once per run and id, fixed when a merge that was ok held its fix. */
function counted(memory: Memory, runs: Ran[]): Built['findings'] {
  let files = 0
  let found = 0
  let fixed = 0
  let due = 0
  for (const { folder } of runs) {
    const routes = new Map<string, string>()
    const merged = new Set<string>()
    let carried: string[] = []
    for (const { kind, call } of calls(memory, folder)) {
      const result = call.result ?? {}
      if (kind === 'findings') {
        files++
        for (const item of result.items ?? []) if (!routes.has(item.id)) routes.set(item.id, 'note')
        for (const [id, route] of Object.entries(result.routes ?? {})) if (routes.has(id)) routes.set(id, route)
      }
      if (call.step === 'review') carried = []
      if (call.step !== 'integrate') continue
      const ids = (call.args?.findings ?? []).filter((id) => !result.findings_check?.open?.includes(id))
      if (result.ok === true) {
        for (const id of [...ids, ...carried]) merged.add(id)
        carried = []
      } else if (result.findings_check?.ok !== false && !result.locked?.length) carried.push(...ids)
    }
    found += routes.size
    const toFix = [...routes].filter(([, route]) => route === 'fix')
    due += toFix.length
    fixed += toFix.filter(([id]) => merged.has(id)).length
  }
  return files ? { found, fixed, due } : null
}

/** What the closes of the whole item said of each goal, the later word over the earlier: a second pass names only what was open. */
function judged(memory: Memory, runs: Ran[]): Built['met'] {
  const met: Built['met'] = {}
  for (const { run, state, folder } of runs) {
    const args = state.args ?? {}
    const close = 'from' in args ? args.from === 'close' : /-close-[^-]+-\d+$/.test(run.id)
    if (!close || run.part !== null) continue
    for (const { kind, call } of calls(memory, folder)) {
      if (kind !== 'findings') continue
      for (const c of call.result?.criteria ?? []) met[c.id] = c.met === 'yes'
    }
  }
  return met
}

const byNumber = (a: string | null, b: string | null) =>
  a === null ? 1 : b === null ? -1 : a.localeCompare(b, 'en', { numeric: true })

export function readItem(doc: Doc, runs: Run[], now: Time, memory: Memory): Built {
  const all: Ran[] = [...runs].sort((a, b) => a.started - b.started).flatMap((run) => {
    const folder = `${runsFolder(run.repo)}/${run.id}`
    const state = stateOf(memory, folder)
    return state ? [{ run, state, folder }] : []
  })
  const closed = doc.state === 'done' || doc.state === 'cancelled'
  const parts: Part[] = []
  const places: Record<string, Place> = {}
  const work: Work[] = []
  const events: Event[] = []
  const nums = new Set([...doc.parts.map((p) => p.num), ...all.map((r) => r.run.part)])
  for (const num of [...nums].sort(byNumber)) {
    const plan = doc.parts.find((p) => p.num === num)
    const here = all.filter((r) => r.run.part === num)
    const early = [null, 'discuss', 'premortem', 'planning', 'postmortem'].includes(plan?.stage ?? null)
    // in a closed item a numbered part that never got to its building was not built
    if (closed && num !== null && !here.length && early) continue
    const state: Part['state'] = closed || plan?.stage === 'closed' ? 'done' : !here.length && early ? 'todo' : 'active'
    // what was cancelled is over too, but what never ran in it was not done
    const cancelled = doc.state === 'cancelled' || plan?.stage === 'cancelled'
    const steps = stepsOf(unitsOf(num ?? doc.num, plan, here, state === 'done', cancelled))
    // a cancelled subphase is not drawn; what its agents did is still paid for
    const dropped = num !== null && doc.dropped.includes(num)
    if (!dropped) events.push(...eventsOf(num, steps))
    for (const { agent, kind, tries } of steps.flatMap((s) => s.units)) {
      for (const { run, worker } of tries) {
        work.push({
          agent: agent.id, by: kind, harness: worker.agent ?? 'claude', worktree: worker.worktree ? slashed(worker.worktree) : null,
          from: run.started, to: run.live === false ? run.last : now,
        })
      }
      const last = tries.at(-1)
      if (!last) continue
      places[agent.id] = {
        worktree: last.worker.worktree ? slashed(last.worker.worktree) : null, repo: last.run.repo, run: last.run.id,
        report: reportOf(last)?.path ?? null,
      }
    }
    if (dropped) continue
    // a numbered part with no folder among the documents is named after the folder its runs worked in
    const folder = num === null || plan ? null : basename(slashed(here[0].state.part_dir))
    parts.push({
      num,
      name: plan ? plan.name : folder && named(folder, null),
      state,
      steps: steps.map((s) => ({ kind: s.kind, n: s.n, agents: s.units.map((u) => u.agent) })),
    })
  }
  events.sort((a, b) => b.at - a.at)
  return { parts, places, work, met: judged(memory, all), findings: counted(memory, all), events }
}
