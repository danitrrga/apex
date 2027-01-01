// What goes to the page. A new optional field leaves the number alone; a field that goes away or changes its meaning raises it.
export const SCHEMA = 1
export type Time = number // whole seconds since 1970, UTC. A day without an hour is its noon, UTC
export type Source = 'orca' | 'runs' | 'github' | 'git' // orca agent list and read; apex wave list; gh; git

export type Picture = {
  schema: number
  at: Time
  projects: { id: string; name: string }[]
  view: string | null // the item of the workspace that asked
  active: string[] // items
  milestones: Milestone[]
  items: Record<string, Item> // those of `active`, `view`, and what was asked for
  silent: Partial<Record<Source, { at: Time | null }>> // who did not answer, and when it last did
}
export type Milestone = { id: string; project: string; num: string; name: string | null; current: boolean; rows: Row[] }
export type Row = {
  id: string; project: string; kind: 'phase' | 'heal'; num: string; name: string
  state: 'todo' | 'active' | 'done' | 'cancelled'
  closed: Time | null; usd: number | null
  pieces: number // how many of its parts have a run on this PC; 0: there is nothing to open
  prs: RowPr[] | null // the merged ones
}
export type RowPr = { number: number; title: string; url: string; merged_at: Time }

export type Item = {
  id: string; project: string; kind: 'phase' | 'heal'; num: string; name: string
  stage: string | null; started: Time | null; ended: Time | null
  lead: Lead; cost: Cost; goals: Goal[]
  commits: number | null; findings: { found: number; fixed: number; due: number } | null
  prs: Pr[] | null; parts: Part[]
  events: Event[] // newest first, at most 40
}
export type Lead = {
  session: string | null; model: string | null
  state: 'working' | 'idle' | 'waiting' | 'paused' | 'stopped' | 'done' | null
  since: Time | null
  doing: { step: 'start' | 'wave' | 'gate' | 'review' | 'fix' | 'update'; n: number | null; of: number | null; part: string | null } | null
}
export type By = 'plan' | 'lead' | 'build' | 'review' | 'fix'
export type Cost = { usd: number | null; by: Record<By, number | null>; unpriced: string[] } // unpriced: harnesses
export type Goal = { id: string; text: string; met: boolean | null }
export type Pr = {
  number: number; title: string; url: string; state: 'open' | 'draft' | 'merged'; part: string | null
  merged_at: Time | null; owner_merges: boolean
  since: Time | null // when the gate said that the review is valid; only with owner_merges
  checks: { passed: number; failed: number; total: number } | null // only of an open one
  severity?: Severity | null // from the line of the review gate; null: it said none; away: not known
}
/** `why` are the tags whose floor is the level, `also` the others. `held`: it is for the owner to merge. */
export type Severity = { level: 'low' | 'medium' | 'high' | 'critical'; why: Tag[]; also: Tag[]; held: boolean; reviewed: boolean }
export type Tag = { name: string; text: string | null }
export type Part = { num: string | null; name: string | null; state: 'todo' | 'active' | 'done'; steps: Step[] }
export type Step = { kind: 'build' | 'review' | 'fix'; n: number; agents: Agent[] }
export type Agent = {
  id: string; title: string; role: 'build' | 'review' | 'security' | 'check' | 'fix'
  harness: string | null; model: string | null
  state: 'todo' | 'working' | 'asking' | 'stopped' | 'failed' | 'done'
  needs: string[] // ids of agents
  started: Time | null; ended: Time | null; asked: Time | null
  usd: number | null; result: { commits?: number; findings?: number } | null
  beats: Time[] | null // at most 48
}
export type Event = { at: Time; code: Code; part?: string; n?: number; agent?: string; number?: number; stage?: string; ok?: boolean }
export type Code =
  | 'wave-started' | 'wave-ended' | 'review-started' | 'review-ended' | 'fix-started' | 'fix-ended' // part, n
  | 'failed' | 'asked' // part, agent
  | 'stage' // part, stage
  | 'checks' // part, ok
  | 'merged' // number

/** A picture as it came over the wire: itself, or why it cannot be drawn. A newer one is told by its number alone. */
export function accept(value: unknown): Picture | 'newer' | 'unreadable' {
  const v = value as Picture | null
  if (typeof v !== 'object' || v === null) return 'unreadable'
  if (v.schema > SCHEMA) return 'newer'
  const lists = [v.projects, v.active, v.milestones].every(Array.isArray)
  const tables = [v.items, v.silent].every((t) => typeof t === 'object' && t !== null && !Array.isArray(t))
  const view = v.view === null || typeof v.view === 'string'
  return v.schema === SCHEMA && Number.isInteger(v.at) && lists && tables && view ? v : 'unreadable'
}
