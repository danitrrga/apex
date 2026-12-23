// The phase's plan rail (its stages, the parts under `executing`) and the milestone's roadmap. referent: marshal-factory-v2
// apps/web/src/components/job/replay/run-replay.tsx @641b310a (MIT): Plan, StepNode and Stats, in code of its own.
import { STAGES, stageState, usd, type Stage, type View } from '../../orca/src/model'
import { Section, StepMark } from './parts'

const LABEL: Record<Stage, string> = {
  discuss: 'Discuss', premortem: 'Pre-mortem', planning: 'Plan', postmortem: 'Post-mortem', executing: 'Execute',
  reviewing: 'Review', 'phase-review': 'Phase review', closed: 'Closed'
}

export function PlanView({ v }: { v: View }) {
  const p = v.phase!
  const parts = v.roadmap.find((r) => r.current)?.parts ?? []
  const steps = STAGES.filter((s) => s !== 'closed')
  const at = p.stage ? STAGES.indexOf(p.stage as Stage) + (p.stage === 'closed' ? 1 : 0) : 0
  return (
    <>
      <Section title="Plan" right={<span className="meta">step {Math.min(at + 1, steps.length)} of {steps.length}</span>}>
        <ol className="rail">
          {steps.map((s) => {
            const state = stageState(s, p.stage)
            return (
              <li key={s} className={`step step-${state}`}>
                <StepMark state={state} />
                <div className="step-body">
                  <span className="step-name">{LABEL[s]}</span>
                  {s === 'executing' && parts.length > 0 && (
                    <ul className="parts">
                      {parts.map((x, i) => {
                        const done = x.stage === 'closed' || (p.part !== null && i + 1 < p.part)
                        const cur = p.part === i + 1 && state === 'current'
                        return <li key={x.name} className={done ? 'done' : cur ? 'current' : ''}><StepMark state={done ? 'done' : cur ? 'current' : 'upcoming'} /><span className="mono">{x.name}</span></li>
                      })}
                    </ul>
                  )}
                  {s === 'executing' && state === 'current' && p.part !== null && parts.length === 0 && <span className="meta">part {p.part} of {p.parts ?? 1}</span>}
                </div>
              </li>
            )
          })}
        </ol>
      </Section>
      <dl className="stats">
        <dt>Cost so far</dt><dd className="mono">{v.costRead ? usd(v.phaseUsd) : '…'}</dd>
        <dt>Branch</dt><dd className="mono" title={p.branch ?? ''}>{p.branch ?? '—'}</dd>
        <dt>Workers</dt><dd className="mono">{v.run?.workers.length ?? 0}</dd>
      </dl>
      {v.roadmap.length > 1 && (
        <Section title={`Milestone ${p.milestone}`} count={v.roadmap.length}>
          <ul className="roadmap">
            {v.roadmap.map((r) => (
              <li key={r.name} className={r.current ? 'current' : r.open ? '' : 'done'}>
                <StepMark state={r.current ? 'current' : r.open ? 'upcoming' : 'done'} />
                <span className="mono name">{r.name}</span>
                <span className="grow" />
                <span className="meta">{r.stage ?? '—'}</span>
              </li>
            ))}
          </ul>
        </Section>
      )}
    </>
  )
}
