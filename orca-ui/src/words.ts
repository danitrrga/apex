// Every word of the sidebar that is worked out from the picture, in one place, so that two blocks never say one thing two ways.
import type { Agent, Item, Part, Pr, Row, Step, Time } from '../../orca/src/reader/shape.ts'
import type { StepState } from './room.ts'

/** The colour of a state: waiting, bad, quiet, finished, or the kind of work. */
export type Tone = 'w' | 'x' | 'n' | '' | 'b' | 'r' | 'f'

export const KIND: Record<Agent['role'] | 'lead', string> =
  { build: 'Builder', review: 'Reviewer', security: 'Security', check: 'Checker', fix: 'Fixer', lead: 'Orchestrator' }
export const COLOR: Record<Agent['role'] | 'lead', 'b' | 'r' | 'f' | 'o'> = { build: 'b', review: 'r', security: 'r', check: 'r', fix: 'f', lead: 'o' }
export const STATE: Record<Agent['state'], string> = {
  todo: 'not started', working: 'working', asking: 'waits for an answer', failed: 'failed', stopped: 'stopped, its work is kept', done: 'done',
}

export function span(seconds: number): string {
  if (seconds < 60) return `${Math.max(0, Math.round(seconds))}s`
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m`
  if (seconds < 172800) return `${Math.floor(seconds / 3600)}h ${Math.floor((seconds % 3600) / 60)}m`
  return `${Math.floor(seconds / 86400)}d ${Math.floor((seconds % 86400) / 3600)}h`
}

/** The time of the day on the owner's computer. */
export function clock(at: Time): string {
  const d = new Date(at * 1000)
  return [d.getHours(), d.getMinutes()].map((n) => String(n).padStart(2, '0')).join(':')
}

export function money(usd: number): string {
  return usd >= 1000 ? `$${Math.round(usd).toLocaleString('en-US')}` : `$${usd.toFixed(2)}`
}

export const shortGoal = (text: string): string => text.split(/[.:](?=\s|$)|, and /)[0]

const capital = (text: string) => text.charAt(0).toUpperCase() + text.slice(1)
const ORDER = ['First', 'Second', 'Third', 'Fourth', 'Fifth']

// The step of a run over the whole phase has no number or name of its own: it goes by those of the phase.
export const partNum = (part: Part, item: Item): string => part.num ?? item.num
export const partName = (part: Part, item: Item): string => part.name ?? item.name

export const plural = (n: number, word: string): string => `${n} ${word}${n === 1 ? '' : 's'}`

export function stepState(part: Part): StepState {
  const agents = part.steps.flatMap((s) => s.agents)
  if (agents.some((a) => a.state === 'asking')) return 'waits'
  if (agents.some((a) => a.state === 'failed')) return 'failed'
  if (agents.some((a) => a.state === 'working')) return 'live'
  const rest = agents.filter((a) => a.state !== 'stopped')
  if (rest.length ? rest.every((a) => a.state === 'done') : part.state === 'done') return 'done'
  return 'todo'
}

/** How a subphase stands, in words. */
export function partSays(part: Part, item: Item): string {
  const agents = part.steps.flatMap((s) => s.agents)
  const count = (state: string) => agents.filter((a) => a.state === state).length
  const state = stepState(part)
  if (state === 'waits') return 'waits'
  if (state === 'failed') return `${count('failed')} failed`
  if (state === 'live') return `${count('working')} working`
  if (state === 'todo') return plural(agents.length, 'task')
  const pr = item.prs?.findLast((p) => p.part === part.num)
  if (!pr) return 'done'
  return `#${pr.number} ${pr.owner_merges ? 'is yours' : pr.state === 'merged' ? 'merged' : 'open'}`
}

/** An agent of the plan has its title. A review or a repair has only the name of its unit, which is never shown. */
export function agentName(agent: Agent, part: Part): string {
  if (agent.role === 'build') return capital(agent.title)
  const step = part.steps.find((s) => s.agents.some((a) => a.id === agent.id)) as Step
  const n = step.n > 1 && part.steps.filter((s) => s.kind === step.kind).length > 1 ? ` ${step.n}` : ''
  if (agent.role === 'security') return `Security review${n}`
  if (agent.role === 'check') return `Check the findings${n}`
  if (agent.role === 'fix') return `${part.steps.some((s) => s.kind === 'review') ? 'Fix the findings' : 'Repair'}${n}`
  const reviewers = step.agents.filter((a) => a.role === 'review')
  const which = reviewers.findIndex((a) => a.id === agent.id)
  // the number of the step stands on the step, never on one of two reviewers
  return reviewers.length > 1 ? `${ORDER[which] ?? `${which + 1}th`} review` : `Review${n}`
}

const agentsOf = (item: Item) =>
  item.parts.flatMap((part) => part.steps.flatMap((step) => step.agents.map((agent) => ({ part, step, agent }))))

const WORKING = { build: ['Building', 'b'], review: ['Reviewing', 'r'], fix: ['Repairing', 'f'] } as const

/** What the lead's run is at, in words. */
function doing(at: NonNullable<Item['lead']['doing']>, parts: Part[]): string {
  const part = at.part === null ? '' : `${at.part} `
  if (at.step === 'wave') return capital(`${part}wave ${at.n} of ${at.of}`)
  if (at.step === 'start') return 'Starts the first wave'
  // the run says no number for a review: it is that of the last round in the part
  const rounds = parts.filter((p) => p.num === at.part).flatMap((p) => p.steps).filter((s) => s.kind === at.step)
  const round = at.step === 'review' && rounds.length > 1 ? ` ${rounds.at(-1)!.n}` : ''
  return capital(`${part}${{ gate: 'checks', review: 'review', fix: 'repair', update: 'update' }[at.step]}${round}`)
}

/** Who waits for the owner, the first that fits; null: nobody does. */
function wait(item: Item): string | null {
  const mine = item.prs?.filter((p) => p.owner_merges) ?? []
  const theirs = mine.find((p) => p.since === item.lead.since) ?? mine[0]
  if (item.lead.state !== 'waiting' && !theirs) return null
  const asking = agentsOf(item).find((a) => a.agent.state === 'asking')
  // with one subphase its number says nothing: the line stands after the word Orchestrator
  // the lead waits since the pull request was ready: a question that stands beside it is still with the orchestrator
  if (asking && !(theirs && theirs.since === item.lead.since)) return item.parts.length > 1 ? `${partNum(asking.part, item)} asks` : 'asks'
  if (theirs) return `#${theirs.number} is yours`
  if (item.stage === 'postmortem') return 'The plan is ready'
  const reviewed = item.events.find((e) => e.code === 'stage' && e.part !== undefined)
  if (reviewed?.stage === 'phase-review') return `${reviewed.part} is ready to look at`
  if (item.stage === 'phase-review') return 'Ready to look at'
  return 'Asks you in the chat'
}

/** A heal's stage never becomes 'closed': its end does. A cancelled item ends too, but was not done. */
export const over = (item: Item): boolean =>
  item.stage !== 'cancelled' && (item.stage === 'closed' || item.ended !== null || item.lead.state === 'done')

/** Whether there can be anything to merge: a phase that has only begun on paper has none. A price says that its plan was made. */
export const begun = (item: Item): boolean => over(item) || !!item.cost.usd || ran(item)

/** The colour of another item: that of the kind of step it stands at, also when it stopped there; only a wait for the owner goes first. */
export function workTone(item: Item): 'w' | 'b' | 'r' | 'f' | 'n' {
  if (orchestrator(item, false).tone === 'w') return 'w'
  const agents = agentsOf(item)
  const at = agents.find((a) => ['asking', 'failed', 'working'].includes(a.agent.state)) ?? agents.find((a) => a.agent.state === 'stopped')
  return at ? WORKING[at.step.kind][1] : 'n'
}

/** Whether an agent of the item ever ran. */
export const ran = (item: Item): boolean => agentsOf(item).some((a) => a.agent.state !== 'todo')

/** What stands beside the count with nobody at work, waiting or failed; empty: nothing is known. */
export function atRest(item: Item): string {
  if (over(item)) return 'all done'
  if (item.stage === 'cancelled') return 'cancelled'
  if (item.lead.state === 'paused') return 'paused'
  if (item.lead.state === 'stopped') return 'stopped'
  if (item.prs?.some((p) => p.owner_merges)) return 'waits for the merge'
  if (item.lead.state === 'waiting') return 'waits'
  // the working lead is asked before the empty stage
  if (item.lead.state === 'working') return ran(item) ? 'working' : 'starting'
  // a heal has no stage, so not started is a word for a phase
  return item.kind === 'phase' && !ran(item) && (item.stage === null || item.lead.state === 'idle') ? 'not started' : ''
}

/** The word of a row of which only its state is read: one that began and did not end has none. */
export const ROW_WORD: Record<Row['state'], string> = { todo: 'not started', active: '', done: 'done', cancelled: 'cancelled' }

/** null: GitHub has said of no heal which pull requests it has. */
export const mergedCount = (heals: Pick<Row, 'prs'>[]): number | null =>
  heals.every((h) => h.prs === null) ? null : heals.flatMap((h) => h.prs ?? []).length

/** The word on top and the line of the orchestrator. The first state that holds wins. */
export function orchestrator(item: Item, stale: boolean): { word: string; tone: Tone; line: string } {
  const now = current(item)
  return stale ? { ...now, word: 'No news', tone: 'w' } : now
}

function current(item: Item): { word: string; tone: Tone; line: string } {
  const says = (word: string, tone: Tone, line = word) => ({ word, tone, line })
  const waits = wait(item)
  if (waits !== null) return says('Waits for you', 'w', waits)
  const { state } = item.lead
  if (state === 'paused') return says('Paused', 'n')
  if (state === 'idle') return says('Idle', 'n')
  if (state === 'stopped') return says('Stopped', 'x')
  if (item.stage === 'cancelled') return says('Cancelled', 'n')
  if (over(item)) return says('Finished', '', `Closed the ${item.kind}`)
  const line = item.lead.doing && doing(item.lead.doing, item.parts)
  const agents = agentsOf(item)
  const busy = agents.find((a) => a.agent.state === 'working' || a.agent.state === 'asking')
  if (busy) return says(WORKING[busy.step.kind][0], WORKING[busy.step.kind][1], line ?? undefined)
  if (agents.some((a) => a.agent.state === 'failed')) return says('Failed', 'x', line ?? undefined)
  if (!agents.length && item.stage === 'discuss') return says('In discussion', 'n', line ?? undefined)
  if (state !== 'working' && item.kind === 'phase' && item.stage === null && !ran(item)) return says('Not started', 'n', line ?? undefined)
  if (state === null) return says('', 'n', line ?? '')
  // between two steps; starting only before the first agent has run
  return says(ran(item) ? 'Working' : 'Starting', 'n', line ?? undefined)
}

const REVIEWS = { low: 0, medium: 1, high: 2, critical: 2 } as const

/** What the opened severity says of a pull request: what was done or is needed, then whose move it is (`yours`: the owner's). */
export function severitySays({ state, severity }: Pr): { done: string; move: string; yours: boolean } {
  const { level, reviewed, held } = severity!
  const reviews = REVIEWS[level]
  const [count, noun] = reviews === 1 ? ['one', 'review'] : ['two', 'reviews']
  if (state === 'merged') return { done: reviews && reviewed ? `Merged, after ${count} ${noun}.` : 'Merged.', move: '', yours: false }
  const owed = reviews > 0 && !reviewed
  const done = !reviews ? 'It needs no review.'
    : owed ? `It needs ${count} ${noun}.` : `The ${noun} ${reviews === 1 ? 'is' : 'are'} done.`
  const move = held ? 'You merge it.' : 'It merges by itself.'
  return { done, move: owed ? `Then ${move.charAt(0).toLowerCase()}${move.slice(1)}` : move, yours: held }
}
