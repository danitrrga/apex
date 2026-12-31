// The orchestrator's line: which chat leads an item, and whether it waits for the owner.
import type { Chat, Doc, Facts, Run } from './inside.ts'
import type { Lead, Time } from './shape.ts'

/** The id as `orca agent list` writes it; a run file and a note may say it with its prefix. */
const bare = (id: string) => id.replace(/^orca_session_id:/, '')

/** The `result` of an answer of Orca, or nothing when the text is not one. */
function result(raw: string): any {
  try {
    return JSON.parse(raw)?.result
  } catch {
    return undefined
  }
}

// The answers of Orca hold the text of chats: only what is named here gets past these two.
export function chats(raw: string): Chat[] {
  const agents = result(raw)?.agents ?? []
  return agents.flatMap((a: any) => !a.orcaSessionId ? []
    : [{ id: bare(a.orcaSessionId), state: a.state, updatedAt: Math.floor(a.updatedAt / 1000), worktreeId: a.worktreeId ?? null }])
}

export function turn(raw: string): string | null {
  return result(raw)?.state ?? null
}

/** The chat that the newest run names, or the one that ran `apex stage` after that run began. */
export function chatOf(doc: Doc, runs: Run[]): string | null {
  const [run] = runs
  const id = doc.note && (!run?.orca || doc.note.at > run.started) ? doc.note.orca : run?.orca
  return id ? bare(id) : null
}

/** Since when the newest part, or a phase without subphases, has been in its review. */
function inReview(doc: Doc, runs: Run[]): Time | null {
  const at = (part: Doc['parts'][number]) => Math.max(part.stageAt ?? 0, ...runs.filter((r) => r.part === part.num).map((r) => r.started))
  const parts = doc.parts.filter((p) => p.num !== null)
  const newest = parts.length ? parts.reduce((a, b) => (at(b) > at(a) ? b : a)) : doc
  return newest.stage === 'phase-review' ? newest.stageAt : null
}

/** The first rule of `waits-for-you.md` that fits. Without a fact for one, nothing is said: never that nothing waits. */
export function lead({ doc, runs, asked, prs, chats, turn, model }: Facts): Lead {
  const session = chatOf(doc, runs)
  const says = (state: Lead['state'], since: Time | null): Lead => ({ session, model, state, since, doing: runs.find((r) => r.doing)?.doing ?? null })

  if (asked !== null && turn === 'done') return says('waiting', asked)
  const theirs = prs?.filter((p) => p.owner_merges) ?? []
  if (theirs.length) return says('waiting', Math.min(...theirs.map((p) => p.since!)))
  if (doc.state === 'done' || doc.state === 'cancelled') return says('done', doc.closed)

  const chat = chats?.find((c) => c.id === session)
  if (!chat) return says(null, null)
  if (chat.state === 'blocked' || chat.state === 'waiting') return says('waiting', chat.updatedAt)
  if (chat.state === 'working') return says('working', null)
  // parts run side by side: each speaks through its newest run, so a good one of one part does not speak for another
  const open = (r: Run) => !doc.dropped.includes(r.part ?? '') && (doc.parts.find((p) => p.num === r.part)?.stage ?? (r.part === null ? doc.stage : null)) !== 'closed'
  const failed = runs.filter((r, i) => runs.findIndex((o) => o.part === r.part) === i && r.bad && open(r))
  if (failed.length) return says('stopped', Math.max(...failed.map((r) => r.last)))
  if (runs.every((r) => r.live === false)) {
    const since = doc.stage === 'postmortem' ? doc.stageAt : inReview(doc, runs)
    if (since !== null) return says('waiting', since)
  }
  return chat.state === 'done' ? says('idle', chat.updatedAt) : says(null, null)
}
