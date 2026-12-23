// The small pieces every view uses. referent: marshal-factory-v2 apps/web/src/components/job/replay/{run-replay,activity}.tsx
// @641b310a (MIT): the step node (check, spinner, dashed ring), the state dot and the quiet mono meta line, in code of its own.
import { Check, CircleDashed, LoaderCircle, X } from 'lucide-react'
import type { ReactNode } from 'react'
import { span } from '../../orca/src/model'

export type Tone = 'working' | 'waiting' | 'done' | 'failed' | 'idle' | 'violet'

export function Dot({ tone, pulse = false }: { tone: Tone; pulse?: boolean }) {
  return <span className={`dot dot-${tone}${pulse ? ' pulse' : ''}`} aria-hidden />
}

/** A step of a rail: done (a check), current (a spinner), upcoming (a dashed ring) or failed. */
export function StepMark({ state }: { state: 'done' | 'current' | 'upcoming' | 'failed' }) {
  if (state === 'done') return <span className="mark mark-done"><Check size={11} strokeWidth={3} /></span>
  if (state === 'failed') return <span className="mark mark-failed"><X size={11} strokeWidth={3} /></span>
  if (state === 'current') return <span className="mark mark-current"><LoaderCircle size={15} className="spin" /></span>
  return <span className="mark mark-upcoming"><CircleDashed size={15} /></span>
}

export function Pill({ tone, title, children }: { tone: Tone; title?: string; children: ReactNode }) {
  return <span className={`pill pill-${tone}`} title={title}><Dot tone={tone} />{children}</span>
}

/** How long ago `at` (epoch ms or an ISO string) was, ticking with `now`. */
export function Ago({ at, now }: { at: number | string | null; now: number }) {
  if (at === null) return <span className="muted">—</span>
  const ms = typeof at === 'string' ? Date.parse(at) : at
  return <time className="ago" title={new Date(ms).toLocaleString()}>{span((now - ms) / 1000)}</time>
}

export function Section({ title, count, right, children }: { title: string; count?: number; right?: ReactNode; children: ReactNode }) {
  return (
    <section className="section">
      <header className="section-head">
        <h2>{title}</h2>
        {count !== undefined && <span className="count">{count}</span>}
        <span className="grow" />
        {right}
      </header>
      {children}
    </section>
  )
}

export function Empty({ icon, title, children }: { icon?: ReactNode; title: string; children?: ReactNode }) {
  return (
    <div className="empty">
      {icon}
      <p className="empty-title">{title}</p>
      {children && <div className="empty-body">{children}</div>}
    </div>
  )
}
