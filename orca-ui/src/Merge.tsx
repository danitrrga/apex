// What stands before the merge: the goals, the checks, findings and commits where they are known, and the pull requests.
import { Check, CircleCheck, GitPullRequest } from 'lucide-react'
import type { ReactNode } from 'react'
import type { Goal, Item, Part, Pr } from '../../orca/src/reader/shape.ts'
import type { Block } from './Page.tsx'
import { Icon } from './parts.tsx'
import { shortGoal } from './words.ts'
import './merge.css'

/** The subphase that is open: the chosen one, else the one the work is at. */
export function shownPart(item: Item, sub: string | null): Part | undefined {
  const holding = (state: string) => item.parts.find((p) => p.steps.some((s) => s.agents.some((a) => a.state === state)))
  return item.parts.find((p) => p.num !== null && p.num === sub)
    ?? item.parts.find((p) => p.num !== null && p.num === item.lead.doing?.part)
    ?? holding('asking') ?? holding('failed') ?? holding('working')
    ?? item.parts.find((p) => p.state === 'active')
    ?? item.parts.findLast((p) => p.state === 'done')
    ?? item.parts[0]
}

/** At most 24 ticks; with more to count they keep their shares, and a kind that is there keeps one. */
function Ticks({ kinds }: { kinds: [count: number, kind: string][] }) {
  const all = kinds.reduce((sum, [n]) => sum + n, 0)
  const scale = Math.min(1, 24 / all)
  const drawn = kinds.flatMap(([n, kind]) => Array<string>(n && Math.max(1, Math.round(n * scale))).fill(kind))
  return <span className="gt1">{drawn.map((kind, i) => <u key={i} className={kind} />)}</span>
}

function Line({ label, kinds, children }: { label: string; kinds: [number, string][]; children: ReactNode }) {
  return <div className="gl1"><span>{label}</span><Ticks kinds={kinds} /><b>{children}</b></div>
}

const mark = (goal: Goal) => (goal.met ? 'done' : '')

function Goals({ goals, open, set }: { goals: Goal[] } & Pick<Block, 'open' | 'set'>) {
  const judged = goals.some((g) => g.met !== null)
  return (
    <div className={`go13 ${open.goals ? 'on' : ''}`}>
      <button className="gl1" aria-expanded={open.goals} onClick={() => set({ goals: !open.goals })}>
        <span>Goals</span>
        <span className="gt1">{goals.map((g) => <u key={g.id} className={mark(g)} />)}</span>
        <b>{judged ? <>{goals.filter((g) => g.met).length}<i>/{goals.length} met</i></> : goals.length}<Icon name="chevron" /></b>
      </button>
      {open.goals && (
        <ol>
          {goals.map((g) => {
            const short = shortGoal(g.text)
            const whole = open.goal === g.id
            return (
              <li key={g.id} className={mark(g)}>
                <button aria-expanded={whole} disabled={short === g.text.replace(/\.$/, '')} onClick={() => set({ goal: whole ? null : g.id })}>
                  <span className={`ck ${g.met === null ? 'un' : ''}`}>{g.met && <Check className="i" aria-hidden="true" />}</span>
                  <span>{whole ? g.text : short}</span>
                </button>
              </li>
            )
          })}
        </ol>
      )}
    </div>
  )
}

export function Merge({ item, open, set, host }: Block) {
  const part = shownPart(item, open.sub)
  const prs = item.prs ?? []
  const shown = (item.parts.length > 1 ? prs.filter((p) => p.part === part?.num) : prs).at(-1)
  const rows: Pr[] = [...prs.filter((p) => p.owner_merges && p !== shown), ...(shown ? [shown] : [])]
  const { goals, findings, commits } = item
  const checks = shown?.checks
  // a phase that has only begun has nothing to merge yet
  if (item.cost.usd === null && !prs.length && !checks && !findings && !commits) return null
  if (!goals.length && !rows.length && !checks && !findings && !commits) return null
  const closed = item.stage === 'closed'
  const merged = closed && prs.length > 0 && prs.every((p) => p.state === 'merged')
  return (
    <section className="g11">
      <h3>
        {closed ? 'The merge' : 'Before the merge'}
        {merged && <span className="ok"><CircleCheck className="i" aria-hidden="true" />merged</span>}
      </h3>
      {goals.length > 0 && <Goals goals={goals} open={open} set={set} />}
      {checks && (
        <Line label="Checks" kinds={[[checks.passed, 'done'], [checks.failed, 'fl'], [checks.total - checks.passed - checks.failed, '']]}>
          {checks.passed === checks.total ? <>{checks.total}<i> passed</i></> : <>{checks.passed}<i>/{checks.total} passed</i></>}
        </Line>
      )}
      {findings && (
        <Line label="Findings" kinds={[[findings.fixed, 'done'], [findings.found - findings.fixed, 'left']]}>
          {findings.fixed}<i>/{findings.found} fixed</i>
        </Line>
      )}
      {!!commits && <Line label="Commits" kinds={[[commits, 'cm']]}>{commits}</Line>}
      {rows.map((pr) => (
        <button key={pr.url} className={`pr2 ${pr.owner_merges ? 'yr' : ''}`} onClick={() => host.openLink(pr.url)}>
          <GitPullRequest className="i" aria-hidden="true" />
          <span>#{pr.number}</span>
          <b>{pr.title}</b>
          <em className={merged ? 'ok' : ''}>{pr.owner_merges ? 'yours to merge' : pr.state === 'merged' ? 'merged' : 'open'}</em>
        </button>
      ))}
    </section>
  )
}
