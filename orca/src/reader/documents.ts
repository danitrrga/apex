// The phases, heals and planned waves of each home, read from its documents where the main checkout has them. No program is
// started: `apex phase list` may fetch from the remote first.
import { readdirSync } from 'node:fs'
import { agentId, checkout, fromFolder, kept } from './inside.ts'
import type { Doc, DocPart, Documents, Home, Memory } from './inside.ts'
import type { Agent, Event, Goal, Time } from './shape.ts'

type Task = { id: string; wave: number; size?: string; title?: string; depends_on?: string[] }
type Plan = { criteria: Goal[]; tasks: Task[]; headings: Map<string, string> }
type Row = { at: Time; kind: string; detail: string; rc: string }
type Executor = { harness: string; models: Record<string, string> }
type Note = NonNullable<Doc['note']>

const MILESTONE = /^v\d+(\.\d+)?$/
const NUMBERED = /^\d+(\.\d+)*-/ // a phase, or a piece of a heal
const SUBPHASE = /^\d+\.\d+-/
// as `heal_open` of state.py reads it: directly under the title, a note above it or not
const CLOSED = /^(?:\s|<!--(?:(?!-->)[\s\S])*-->)*# .*\n\s*Closed: (\d{4}-\d\d-\d\d)\b.*/

const seconds = (iso: string): Time | null => (Number.isNaN(Date.parse(iso)) ? null : Math.floor(Date.parse(iso) / 1000))
const byNumber = (a: string, b: string) => a.localeCompare(b, 'en', { numeric: true })
const lines = (text: string) => text.replaceAll('\r\n', '\n')

/** The folders of `parent` whose name `pattern` takes, in the order of their numbers. */
function folders(parent: string, pattern: RegExp): string[] {
  try {
    return readdirSync(parent, { withFileTypes: true }).filter((e) => e.isDirectory() && pattern.test(e.name)).map((e) => e.name).sort(byNumber)
  } catch {
    return []
  }
}

/** What stands after the colon of the title; null without one. */
const title = (text: string) => ({ title: lines(text).match(/^# [^:\n]*:[ \t]*(.*?)[ \t]*$/m)?.[1] || null })

/** The name of a phase, a heal or a part: its title's, or else the folder's slug in words. */
function named(folder: string, given: string | null): string {
  if (given && given !== folder) return given
  const words = folder.replace(NUMBERED, '').replaceAll('-', ' ')
  return words.charAt(0).toUpperCase() + words.slice(1)
}

function status(text: string) {
  const closed = lines(text).match(CLOSED)
  // the line of the pull requests stands under the text of `Closed:`, before the first blank line or heading
  const after = closed ? lines(text).slice(closed[0].length + 1).split('\n') : []
  const end = after.findIndex((line) => !line.trim() || line.startsWith('#'))
  const line = after.slice(0, end < 0 ? after.length : end).find((l) => l.startsWith('Pull requests:'))
  const listed = line?.slice(line.indexOf(':') + 1).split(',') ?? []
  const prs = listed.flatMap((entry) => {
    const m = entry.trim().match(/^(?:([\w.-]+\/[\w.-]+)#)?(\d+)$/)
    return m ? [{ repo: m[1] ?? null, number: Number(m[2]) }] : []
  })
  return { ...title(text), closed: closed ? seconds(`${closed[1]}T12:00:00Z`) : null, prs }
}

/** A plan without frontmatter has no tasks; one whose frontmatter does not parse is being written, and keeps its last value. */
function plan(text: string): Plan {
  const all = lines(text)
  const headings = new Map([...all.matchAll(/^### (\S+?):[ \t]+(.+?)[ \t]*$/gm)].map((m) => [m[1], m[2]]))
  if (!all.startsWith('---\n')) return { criteria: [], tasks: [], headings }
  const data = JSON.parse(all.slice(4, all.indexOf('\n---', 3))) as { criteria?: Goal[]; tasks?: Task[] }
  return {
    criteria: (data.criteria ?? []).map(({ id, text }) => ({ id, text, met: null })),
    tasks: (data.tasks ?? []).filter((t) => typeof t.id === 'string' && Number.isInteger(t.wave)),
    headings,
  }
}

function audit(text: string): Row[] {
  const [header, ...rows] = lines(text).split('\n')
  const columns = header.split('\t')
  return rows.filter(Boolean).flatMap((row) => {
    const cells = row.split('\t')
    const get = (name: string) => cells[columns.indexOf(name)] ?? ''
    const at = seconds(get('date'))
    return at === null ? [] : [{ at, kind: get('kind'), detail: get('detail'), rc: get('rc') }]
  })
}

/** Nothing when something was not read: a sum that leaves a part of the work out is no price. */
function price(text: string): { usd: number | null } {
  const total = (JSON.parse(text) as { total?: { usd?: unknown; unread?: unknown[] } }).total
  return { usd: !total?.unread?.length && typeof total?.usd === 'number' ? total.usd : null }
}

function executor(text: string): Executor {
  const config = JSON.parse(text) as { agents?: { executor?: string }; models?: { executor?: Record<string, string> } }
  return { harness: config.agents?.executor ?? 'claude', models: config.models?.executor ?? {} }
}

function waves(memory: Memory, folder: string, part: string, who: Executor): DocPart['waves'] {
  const { tasks, headings } = kept(memory, `${folder}/plan.md`, plan) ?? { tasks: [], headings: new Map<string, string>() }
  return [...new Set(tasks.map((t) => t.wave))].sort((a, b) => a - b).map((n) => ({
    n,
    agents: tasks.filter((t) => t.wave === n).map((t): Agent => ({
      id: agentId(part, t.id), title: t.title || headings.get(t.id) || t.id, role: 'build', harness: who.harness,
      model: who.models[t.size ?? ''] ?? null, state: 'todo', needs: (t.depends_on ?? []).map((d) => agentId(part, d)),
      started: null, ended: null, asked: null, usd: null, result: null, beats: null,
    })),
  }))
}

/** What a folder's audit.tsv says: its stage, its first day and what happened. */
function history(memory: Memory, folder: string, part: string | null) {
  const rows = kept(memory, `${folder}/audit.tsv`, audit)
  const of = part ? { part } : {}
  const stages = (rows ?? []).filter((r) => r.kind === 'stage').map((r) => ({ at: r.at, stage: r.detail.split(' ')[0] }))
  return {
    ran: rows !== null,
    stage: stages.at(-1)?.stage ?? null,
    stageAt: stages.at(-1)?.at ?? null,
    first: rows?.[0]?.at ?? null,
    events: (rows ?? []).flatMap((r): Event[] => {
      if (r.kind === 'stage') return [{ at: r.at, code: 'stage', ...of, stage: r.detail.split(' ')[0] }]
      return r.kind === 'evidence' ? [{ at: r.at, code: 'checks', ...of, ok: r.rc === '0' }] : []
    }),
  }
}

/** The sessions of Claude Code by the folder they are bound to, read as `read_session` of state.py reads it. */
function sessions(memory: Memory, apex: string): Map<string, string[]> {
  const bound = new Map<string, string[]>()
  let files: string[]
  try {
    files = readdirSync(`${apex}/sessions`).sort()
  } catch {
    return bound
  }
  for (const file of files) {
    if (!file.endsWith('.json') || file.endsWith('.budget.json')) continue
    const at = kept(memory, `${apex}/sessions/${file}`, (text) => String((JSON.parse(text) as { phase_dir?: unknown }).phase_dir ?? ''))
    const folder = at?.replaceAll('\\', '/').replace(/^\.fwx\//, '.apex/')
    if (folder) bound.set(folder, [...(bound.get(folder) ?? []), file.slice(0, -'.json'.length)])
  }
  return bound
}

function note(text: string): Note | null {
  const n = JSON.parse(text) as { schema?: number; orca?: unknown; claude?: unknown; at?: unknown }
  if (n.schema !== 1 || typeof n.orca !== 'string' || typeof n.at !== 'number') return null
  return { orca: n.orca, claude: typeof n.claude === 'string' ? n.claude : null, at: n.at }
}

type Project = { home: Home; who: Executor; apex: string | null; bound: Map<string, string[]> }

function item(memory: Memory, project: Project, milestone: string, kind: Doc['kind'], folder: string): Doc {
  const { home, who, apex, bound } = project
  const path = `${home.main}/${folder}`
  const id = fromFolder(home, folder)!.item
  const num = id.slice(id.lastIndexOf('/') + 1)
  const heal = kind === 'heal' ? kept(memory, `${path}/status.md`, status) : null
  const given = heal ? heal.title : kept(memory, `${path}/context.md`, title)?.title
  const own = history(memory, path, null)

  const names = folders(path, kind === 'heal' ? NUMBERED : SUBPHASE)
  const subs = names.map((name) => {
    const at = `${path}/${name}`
    const num = name.slice(0, name.indexOf('-'))
    return { name, at, num, ...history(memory, at, num) }
  }).filter((p) => p.stage !== 'cancelled')
  const parts: DocPart[] = subs.map((p) => ({
    num: p.num, name: named(p.name, kept(memory, `${p.at}/context.md`, title)?.title ?? null), folder: `${folder}/${p.name}`,
    stage: p.stage, stageAt: p.stageAt, waves: waves(memory, p.at, p.num, who),
  }))
  if (!names.length) {
    const planned = waves(memory, path, num, who)
    if (planned.length) parts.push({ num: null, name: null, folder, stage: own.stage, stageAt: own.stageAt, waves: planned })
  }

  let usd = kept(memory, `${path}/research/cost.json`, price)?.usd ?? null
  if (usd === null) {
    const costs = subs.map((p) => ({ ran: p.ran, cost: kept(memory, `${p.at}/research/cost.json`, price) })).filter((p) => p.ran || p.cost)
    if (costs.length && costs.every((p) => typeof p.cost?.usd === 'number')) usd = costs.reduce((sum, p) => sum + p.cost!.usd!, 0)
  }

  const noted = apex ? kept(memory, `${apex}/leads/${folder.slice('.apex/'.length).replaceAll('/', '--')}.json`, note) : null
  const ended = own.stage === 'closed' || own.stage === 'cancelled'
  const state = kind === 'heal' ? (heal?.closed != null ? 'done' : 'active')
    : own.stage === 'closed' ? 'done' : own.stage === 'cancelled' ? 'cancelled' : own.stage === null ? 'todo' : 'active'

  return {
    id, project: home.id, kind, num, name: named(folder.slice(folder.lastIndexOf('/') + 1), given ?? null), state,
    closed: kind === 'heal' ? (heal?.closed ?? null) : ended ? own.stageAt : null, usd,
    milestone, home, folder, stage: own.stage, stageAt: own.stageAt, first: own.first,
    goals: kind === 'phase' ? (kept(memory, `${path}/plan.md`, plan)?.criteria ?? []) : [],
    parts,
    events: [own, ...subs].flatMap((h) => h.events).sort((a, b) => b.at - a.at),
    prs: heal?.prs ?? [],
    note: noted,
    sessions: [...new Set([...(bound.get(folder) ?? []), ...(noted?.claude ? [noted.claude] : [])])],
  }
}

export function documents(homes: Home[], memory: Memory): Documents {
  const found: Documents = { milestones: [], docs: [] }
  for (const home of homes) {
    const git = checkout(home.main)?.git
    const apex = git ? `${git}/apex` : null
    const project: Project = {
      home, apex,
      who: kept(memory, `${home.main}/.claude/apex.json`, executor) ?? { harness: 'claude', models: {} },
      bound: apex ? sessions(memory, apex) : new Map(),
    }
    const scopes = ['', ...folders(`${home.main}/.apex/subprojects`, /^[^.]/).map((name) => `subprojects/${name}/`)]
    for (const scope of scopes) {
      const root = `.apex/${scope}milestones`
      const all = folders(`${home.main}/${root}`, MILESTONE).sort((a, b) => byNumber(a.slice(1), b.slice(1)))
      for (const name of all) {
        const num = scope ? `${scope.slice('subprojects/'.length)}${name}` : name
        const id = `${home.id}:${num}`
        const given = kept(memory, `${home.main}/${root}/${name}/milestone.md`, title)?.title
        found.milestones.push({ id, project: home.id, num, name: given && !given.includes('<') && given !== name ? given : null, current: name === all.at(-1) })
        for (const [kind, dir] of [['phase', 'phases'], ['heal', 'heal']] as const) {
          for (const folder of folders(`${home.main}/${root}/${name}/${dir}`, NUMBERED)) {
            found.docs.push(item(memory, project, id, kind, `${root}/${name}/${dir}/${folder}`))
          }
        }
      }
    }
  }
  return found
}
