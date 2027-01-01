// What stands before the merge: the goals, the checks, findings and commits where they are known, the severity, and the pull requests.
import { Check, CircleCheck, GitPullRequest } from 'lucide-react'
import { useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import type { Goal, Pr } from '../../orca/src/reader/shape.ts'
import type { Block } from './Page.tsx'
import { openPart } from './part.ts'
import { Icon } from './parts.tsx'
import { fits, inBlock } from './room.ts'
import { begun, over, severitySays, shortGoal } from './words.ts'
import './merge.css'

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
                <button aria-expanded={whole} disabled={short === g.text.replace(/\.$/, '')} onClick={() => set({ goal: whole ? null : g.id })}
                  aria-label={g.met === null ? undefined : `${whole ? g.text : short}, ${g.met ? 'met' : 'not met'}`}>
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

function Severity({ pr, open, set }: { pr: Pr } & Pick<Block, 'open' | 'set'>) {
  const row = useRef<HTMLButtonElement>(null)
  const [width, setWidth] = useState(inBlock(340) - 28)
  useLayoutEffect(() => {
    const seen = new ResizeObserver(([e]) => setWidth(e.contentRect.width))
    seen.observe(row.current!)
    setWidth(row.current!.clientWidth)
    return () => seen.disconnect()
  }, [])

  const { level, why, also } = pr.severity!
  const names = why.map((t) => t.name)
  const shown = fits(names, level, width)
  const says = severitySays(pr)
  return (
    <div className={`go13 sv ${open.severity ? 'on' : ''}`}>
      <button ref={row} className="gl1" aria-expanded={open.severity} aria-label={['Severity', level, ...names].join(', ')}
        onClick={() => set({ severity: !open.severity })}>
        <span>Severity</span>
        <span className="tg">
          {names.slice(0, shown).map((name) => <em key={name}>{name}</em>)}
          {shown < names.length && <em>+{names.length - shown}</em>}
        </span>
        <b><span className={`lv ${level}`}>{level}</span><Icon name="chevron" /></b>
      </button>
      {open.severity && (
        <div className="why">
          <p>{says.done} {says.yours ? <b>{says.move}</b> : says.move}</p>
          {why.length > 0 && (
            <dl>
              {why.map((t) => <div key={t.name}><dt><em>{t.name}</em></dt><dd>{t.text}</dd></div>)}
            </dl>
          )}
          {also.length > 0 && <p className="tg"><span>also</span>{also.map((t) => <em key={t.name}>{t.name}</em>)}</p>}
        </div>
      )}
    </div>
  )
}

export function Merge({ item, open, set, host }: Block) {
  const part = item.parts[openPart(item, open.sub)]
  const prs = item.prs ?? []
  const shown = (item.parts.length > 1 ? prs.filter((p) => p.part === part?.num) : prs).at(-1)
  const rows: Pr[] = [...prs.filter((p) => p.owner_merges && p !== shown), ...(shown ? [shown] : [])]
  const { goals, findings, commits } = item
  const checks = shown?.checks
  // a phase that has only begun has nothing to merge yet
  if (!begun(item) && !prs.length && !checks && !findings && !commits) return null
  if (!goals.length && !rows.length && !checks && !findings && !commits) return null
  const closed = over(item)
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
        <Line label="Findings" kinds={findings.due ? [[findings.fixed, 'done'], [findings.due - findings.fixed, 'left']] : [[findings.found, '']]}>
          {findings.due ? <>{findings.fixed}<i>/{findings.due} fixed</i></> : <>{findings.found}<i>, none to fix</i></>}
        </Line>
      )}
      {!!commits && <Line label="Commits" kinds={[[commits, 'cm']]}>{commits}</Line>}
      {shown?.severity && <Severity pr={shown} open={open} set={set} />}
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
