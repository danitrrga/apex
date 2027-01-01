// What stays inside the worker: the types where two parts of the reader meet, the ids, and the few reads of files they all need.
import { readFileSync, realpathSync, statSync } from 'node:fs'
import { basename, dirname, join, resolve } from 'node:path'
import type { Agent, Cost, Event, Goal, Item, Lead, Milestone, Part, Picture, Pr, Row, RowPr, Time } from './shape.ts'

export type Program = 'orca' | 'apex' | 'gh' | 'git'
/** Starts a program in a folder and ends it after `ms`. Never throws. */
export type Ask = (program: Program, args: string[], folder: string, ms: number) => Promise<{ ok: boolean; out: string }>

export type Input = {
  homes: string[] // the main checkouts whose documents are read
  roots: string[] // every repository in which runs may lie; the homes count as roots too
  at: string | null // the folder of the workspace in view
  want: string[] // items asked for by id
  now: Time; memory: Memory; ask: Ask
  wait?: boolean // only for main.ts and tests
}
export type Reading = { picture: Picture; places: Places }
export type Places = Record<string, { agents: Record<string, Place>; lead: string | null }> // by item, by agent; lead: Orca's worktreeId
export type Place = { worktree: string | null; repo: string; run: string; report: string | null } // full paths; run is its id

/** Kept by the caller between two readings. Each map has one writer. */
export type Memory = {
  files: Map<string, { size: number; mtime: number; value: unknown }> // kept()
  transcripts: Map<string, { read: number; calls: Map<string, Call> }> // money.ts: bytes read, calls by message id
  answers: Map<string, { asked: Time; open: boolean; at: Time | null; failed: boolean; value: unknown }> // read.ts
}
export type Call = { at: Time; model: string; side: boolean; tokens: Record<'input' | 'output' | 'cache_read' | 'write_5m' | 'write_1h', number> }

export type Home = { id: string; name: string; main: string }
export type Where = { item: string; part: string | null } // part: the num of the shape
export type Whose = (repo: string, branch: string, by?: Time) => Where | null // by: when it was merged

// T2: documents(homes, memory): Documents
export type Documents = { milestones: Omit<Milestone, 'rows'>[]; docs: Doc[] }
export type Doc = Pick<Row, 'id' | 'project' | 'kind' | 'num' | 'name' | 'state' | 'closed' | 'usd'> & {
  milestone: string; home: Home
  folder: string // from .apex/ on, with /
  stage: string | null; stageAt: Time | null
  first: Time | null // the first row of audit.tsv
  goals: Goal[]; parts: DocPart[]; events: Event[]
  dropped: string[] // the nums of the subphases that were cancelled: no parts, whatever ran for them
  prs: { repo: string | null; number: number }[] // a heal's line; repo is owner/name, null is its own
  note: { orca: string; claude: string | null; at: Time } | null
  sessions: string[] // of Claude Code, bound to the item or noted
}
export type DocPart = Pick<Part, 'num' | 'name'> & {
  folder: string; stage: string | null; stageAt: Time | null
  waves: { n: number; agents: Agent[] }[] // from the plan, all `todo`
}

// T3: findRuns(homes, roots, docs, alive, memory): { runs: Run[]; whose: Whose }   readItem(doc, runs of the item, now, memory): Built
export type Run = {
  id: string; repo: string; branch: string; item: string; part: string | null
  live: boolean | null // null: its file says active, and nobody has said yet whether it lives
  bad: boolean // its file says failed or needs-owner, or active while it is dead
  orca: string | null // the chat that leads it
  started: Time; last: Time // last: when its state.json was written last
  doing: Lead['doing']
}
export type Built = {
  parts: Part[]; places: Record<string, Place>; work: Work[]
  met: Record<string, boolean>; findings: Item['findings']; events: Event[]
}
export type Work = { agent: string; by: 'build' | 'review' | 'fix'; harness: string; worktree: string | null; from: Time; to: Time }

// T4: money(work, talk, now, memory): Money
export type Talk = { sessions: string[]; from: Time | null; to: Time | null } // to null: until now
export type Money = { cost: Cost; model: string | null; usd: Record<string, number | null>; beats: Record<string, Time[] | null> }

// T5: chats(raw): Chat[]   turn(raw): string | null   chatOf(doc, runs): string | null   lead(facts): Lead
export type Chat = { id: string; state: string; updatedAt: Time; worktreeId: string | null }
export type Facts = {
  doc: Doc; runs: Run[] // of the item, newest first
  asked: Time | null // the oldest open question
  prs: Pr[] | null; chats: Chat[] | null; turn: string | null; model: string | null
}
// T5: pulls(given): Pulls   OPEN: the text of the request   named(missing), gated(...), gates(urls): the text of the request
/** A repository's `.github/tags.json`: its tags by name. */
export type TagList = Record<string, { floor?: string; description?: string }>
/** What the review gate said at the head of a pull request, and its labels. */
export type Gate = { state: string; description: string; createdAt?: string; labels: string[] }
export type Given = {
  docs: Doc[]; whose: Whose
  open: Map<string, unknown>; all: Map<string, unknown> // by repository, the JSON of its answer; no entry: no answer
  repos: string[] // those that are asked
  named: Map<string, RowPr | null> // `owner/name#7`; null: GitHub knows no such one, or it is not merged
  tags: Map<string, TagList> // by repository, that of its main checkout
}
export type Pulls = { rows: Map<string, RowPr[] | null>; items: Map<string, Pr[] | null>; missing: string[] }

const slashed = (path: string) => path.replaceAll('\\', '/')

/** The text of a file, or null when there is none to read. */
function text(path: string): string | null {
  try {
    return readFileSync(path, 'utf8').replace(/^\uFEFF/, '')
  } catch {
    return null
  }
}

/**
 * The repository a folder lies in, read from git's own files: its main checkout, the git folder that its worktrees share (Apex's
 * folder is `<git>/apex`) and the branch of the folder's worktree. `main` is how a repository is written everywhere.
 */
export function checkout(folder: string): { main: string; git: string; branch: string | null } | null {
  let at = resolve(folder)
  try {
    at = realpathSync.native(at) // one spelling on Windows, whatever the case of the letters that came in
  } catch {
    // a folder that is gone can still lie in a repository
  }
  for (; ; at = dirname(at)) {
    const dot = join(at, '.git')
    const stat = statSync(dot, { throwIfNoEntry: false })
    if (stat) {
      const link = stat.isDirectory() ? null : text(dot)?.match(/^gitdir: (.+?)\s*$/m)?.[1]
      const own = stat.isDirectory() ? dot : link ? resolve(at, link) : null
      const head = own && text(join(own, 'HEAD'))
      if (own && head) {
        const common = resolve(own, text(join(own, 'commondir'))?.trim() ?? '.')
        return {
          main: slashed(basename(common) === '.git' ? dirname(common) : at),
          git: slashed(common),
          branch: head.match(/^ref: refs\/heads\/(.+?)\s*$/)?.[1] ?? null,
        }
      }
    }
    if (dirname(at) === at) return null
  }
}

/** The projects of these folders, in their order: a folder without documents is left out, a name that is taken gets `-2`. */
export function homesOf(folders: string[]): Home[] {
  const homes: Home[] = []
  for (const folder of folders) {
    if (!statSync(join(folder, '.apex', 'milestones'), { throwIfNoEntry: false })?.isDirectory()) continue
    const main = checkout(folder)?.main ?? slashed(resolve(folder))
    if (homes.some((h) => h.main === main)) continue
    let configured: unknown
    try {
      configured = JSON.parse(text(join(main, '.claude', 'apex.json')) ?? '{}')?.project?.name
    } catch {
      // a half written file: the folder's name stands in
    }
    const name = typeof configured === 'string' && configured ? configured : basename(main)
    let id = name
    for (let n = 2; homes.some((h) => h.id === id); n++) id = `${name}-${n}`
    homes.push({ id, name, main })
  }
  return homes
}

/** The folders that a folder's `.claude/apex.json` names under `shows`; a file that is missing or of another shape names none. */
export function showsOf(folder: string): string[] {
  try {
    const shows: unknown = JSON.parse(text(join(folder, '.claude', 'apex.json')) ?? '{}')?.shows
    return Array.isArray(shows) ? shows.filter((s): s is string => typeof s === 'string') : []
  } catch {
    return [] // half written
  }
}

const MILESTONE = String.raw`v\d+(?:\.\d+)?`
const FOLDER = new RegExp(String.raw`^\.apex/(?:subprojects/([^/]+)/)?milestones/(${MILESTONE})/(phases|heal)/(\d+(?:\.\d+)*)-[^/]*(?:/(\d+(?:\.\d+)*)-[^/]*)?(?:/|$)`)
const BRANCH = new RegExp(String.raw`^(?:apex|fwx)/(?:([^/]+)/)?(${MILESTONE})-(heal-)?(\d+)(.*)$`)

function where(home: Home, subproject: string | undefined, milestone: string, heal: boolean, num: string, part: string | undefined): Where {
  const scope = subproject ? `${subproject}/` : ''
  return { item: `${home.id}:${scope}${milestone}/${heal ? 'heal' : 'phase'}/${num}`, part: part ?? null }
}

/** Whose a path from `.apex/` on is: that of a phase or a heal, of one of its parts, or of anything in them. */
export function fromFolder(home: Home, folder: string): Where | null {
  const m = slashed(folder).match(FOLDER)
  return m && where(home, m[1], m[2], m[3] === 'heal', m[4], m[5])
}

/** Whose a branch is by its name: `apex/`, or the old `fwx/`. A phase's part is `07.2`, a heal's piece the number after its own. */
export function fromBranch(home: Home, branch: string): Where | null {
  const m = branch.match(BRANCH)
  if (!m) return null
  const [, subproject, milestone, heal, num, rest] = m
  if (rest && !/^[.-]/.test(rest)) return null
  const next = rest.match(heal ? /^[.-](\d+)(?:[.-]|$)/ : /^\.(\d+)(?:[.-]|$)/)?.[1]
  return where(home, subproject, milestone, !!heal, num, heal || !next ? next : `${num}.${next}`)
}

export const NUMBERED = /^\d+(\.\d+)*-/ // a phase, or a piece of a heal

/** The name of a phase, a heal or a part: its title's, or else the folder's slug in words. */
export function named(folder: string, given: string | null): string {
  if (given && given !== folder) return given
  const words = folder.replace(NUMBERED, '').replaceAll('-', ' ')
  return words.charAt(0).toUpperCase() + words.slice(1)
}

/** A task's agent is once in its item; any other one is named by its run too. */
export function agentId(part: string, unit: string, run?: string): string {
  return run ? `${part}/${run}/${unit}` : `${part}/${unit}`
}

/**
 * What `parse` gave for the file's text, read again only when its size or time has changed. A file that cannot be read or parsed
 * right now keeps its last value, since a run writes it while it is read; one that is gone is null. One path, one `parse`.
 */
export function kept<T>(memory: Memory, path: string, parse: (text: string) => T): T | null {
  const last = memory.files.get(path)
  try {
    const { size, mtimeMs: mtime } = statSync(path)
    if (last?.size === size && last.mtime === mtime) return last.value as T
    const value = parse(readFileSync(path, 'utf8'))
    memory.files.set(path, { size, mtime, value })
    return value
  } catch (error) {
    if (['ENOENT', 'ENOTDIR'].includes((error as NodeJS.ErrnoException).code ?? '')) {
      memory.files.delete(path)
      return null
    }
    return (last?.value as T | undefined) ?? null
  }
}
