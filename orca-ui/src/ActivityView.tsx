// What happened in the phase, newest first, by day. referent: marshal-factory-v2 apps/web/src/components/activity/activity-list.tsx
// @641b310a (MIT): a newest-first log with a kind mark and a relative time, grouped by day; in code of its own.
import { CircleCheck, Flag, GitCommitHorizontal, Play, RotateCcw, UserRound } from 'lucide-react'
import type { ActivityRow, View } from '../../orca/src/model'
import { Ago, Empty } from './parts'

function Mark({ row }: { row: ActivityRow }) {
  const size = 13
  if (row.kind === 'stage') return <Flag size={size} className="tone-working" />
  if (row.kind === 'evidence') return <CircleCheck size={size} className={row.text.includes('failed') ? 'tone-failed' : 'tone-done'} />
  if (row.kind === 'round') return <RotateCcw size={size} className="tone-waiting" />
  if (row.kind === 'worker') return <UserRound size={size} className="muted" />
  if (row.kind === 'run') return <Play size={size} className="tone-violet" />
  return <GitCommitHorizontal size={size} className="muted" />
}

function day(iso: string, now: number): string {
  const d = new Date(iso)
  const today = new Date(now)
  const yesterday = new Date(now - 86400000)
  if (d.toDateString() === today.toDateString()) return 'Today'
  if (d.toDateString() === yesterday.toDateString()) return 'Yesterday'
  return d.toLocaleDateString(undefined, { weekday: 'short', month: 'short', day: 'numeric' })
}

export function ActivityView({ v, now }: { v: View; now: number }) {
  if (!v.activity.length) return <Empty title="Nothing has happened in this phase yet" />
  const groups: { day: string; rows: ActivityRow[] }[] = []
  for (const row of v.activity) {
    const d = day(row.at, now)
    if (groups.at(-1)?.day !== d) groups.push({ day: d, rows: [] })
    groups.at(-1)!.rows.push(row)
  }
  return (
    <>
      {groups.map((g) => (
        <section key={g.day} className="section">
          <header className="section-head"><h2>{g.day}</h2></header>
          <ol className="activity">
            {g.rows.map((row, i) => (
              <li key={`${row.at}-${i}`}>
                <Mark row={row} />
                <span className="activity-text">{row.text}</span>
                <Ago at={row.at} now={now} />
              </li>
            ))}
          </ol>
        </section>
      ))}
    </>
  )
}
