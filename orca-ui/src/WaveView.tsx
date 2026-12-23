// The live wave: the phase's newest run and each of its workers, the live ones first. referent: marshal-factory-v2
// apps/web/src/components/job/replay/{activity,tool-receipt,working-out-loud}.tsx @641b310a (MIT): a tool call as an icon and a mono
// one-liner, the "working" row that counts up, in code of its own.
import { FilePen, FileText, Globe, Search, SquareTerminal, Users, Wrench, Zap } from 'lucide-react'
import type { View, WorkerState, WorkerView } from '../../orca/src/model'
import { span, usd } from '../../orca/src/model'
import { focusWorker } from './bridge'
import { Ago, Dot, Empty, Pill, Section, StepMark, type Tone } from './parts'

const TONE: Record<WorkerState, Tone> = { working: 'working', waiting: 'waiting', starting: 'idle', done: 'done', failed: 'failed' }
const WORD: Record<WorkerState, string> = { working: 'Working', waiting: 'Needs you', starting: 'Starting', done: 'Done', failed: 'Failed' }

function ToolIcon({ name }: { name: string }) {
  const size = 12
  if (name === 'Bash') return <SquareTerminal size={size} />
  if (name === 'Edit' || name === 'Write' || name === 'MultiEdit' || name === 'NotebookEdit') return <FilePen size={size} />
  if (name === 'Read') return <FileText size={size} />
  if (name === 'Grep' || name === 'Glob') return <Search size={size} />
  if (name === 'WebFetch' || name === 'WebSearch') return <Globe size={size} />
  if (name === 'Task' || name === 'Agent') return <Users size={size} />
  if (name === 'Skill') return <Zap size={size} />
  return <Wrench size={size} />
}

function Worker({ w, now, selected }: { w: WorkerView; now: number; selected: boolean }) {
  const elapsed = w.started ? span(now / 1000 - w.started) : null
  return (
    <button className={`worker${selected ? ' selected' : ''}`} disabled={!w.canOpen}
      title={w.canOpen ? `Open ${w.unit}'s terminal` : 'Its Orca workspace is gone'} onClick={() => void focusWorker(w.unit)}>
      <div className="worker-top">
        <Dot tone={TONE[w.state]} pulse={w.state === 'working'} />
        <span className="unit mono">{w.unit}</span>
        <span className="meta who">{w.role} · {w.model}</span>
        <span className="grow" />
        {w.state === 'waiting' ? <Pill tone="waiting">{WORD.waiting}</Pill> : <span className="meta mono">{[elapsed, w.usd === null ? null : usd(w.usd)].filter(Boolean).join(' · ')}</span>}
      </div>
      {w.tool ? (
        <div className="tool" title={`${w.tool.name} ${w.tool.summary}`}>
          <ToolIcon name={w.tool.name} />
          <span className="tool-name">{w.tool.name}</span>
          <span className="tool-arg mono">{w.tool.summary}</span>
          <Ago at={w.tool.at} now={now} />
        </div>
      ) : <div className="tool idle"><span>{w.state === 'starting' ? 'Starting…' : 'Thinking…'}</span></div>}
    </button>
  )
}

/** A settled worker: one quiet line, its last reply as the tooltip. */
function Settled({ w, selected }: { w: WorkerView; selected: boolean }) {
  return (
    <button className={`settled-row${selected ? ' selected' : ''}`} disabled={!w.canOpen} title={w.line ?? ''} onClick={() => void focusWorker(w.unit)}>
      <StepMark state={w.state === 'done' ? 'done' : 'failed'} />
      <span className="unit mono">{w.unit}</span>
      <span className="meta who">{w.role} · {w.model}</span>
      <span className="grow" />
      <span className="meta mono">{usd(w.usd)}</span>
      {w.state === 'failed' && w.line && <span className="settled-why">{w.line}</span>}
    </button>
  )
}

/** The planned waves as chips, each task coloured by its worker's state. */
function Strip({ waves, workers }: { waves: { n: number | null; tasks: string[] }[]; workers: WorkerView[] }) {
  const by = new Map(workers.map((w) => [w.unit, w.state]))
  return (
    <div className="strip">
      {waves.map((w) => (
        <div key={w.n ?? 0} className="strip-wave">
          <span className="strip-n">{w.n ?? '?'}</span>
          {w.tasks.map((t) => {
            const st = by.get(t)
            return <span key={t} className={`chip chip-${st ? TONE[st] : 'next'}`}>{t}</span>
          })}
        </div>
      ))}
    </div>
  )
}

export function WaveView({ v, now, cursor }: { v: View; now: number; cursor: number }) {
  const run = v.run
  if (!run) return <Empty title="No wave has run in this phase yet">A wave starts with <code>apex wave run</code>; its workers show here as they work.</Empty>
  const live = run.workers.filter((w) => w.state !== 'done' && w.state !== 'failed')
  const settled = run.workers.filter((w) => w.state === 'done' || w.state === 'failed')
  return (
    <>
      <div className="run">
        <Dot tone={run.alive ? 'working' : run.result?.status === 'done' ? 'done' : 'idle'} pulse={run.alive} />
        <span className="mono run-id" title={run.run ?? ''}>{run.part || run.run}</span>
        <span className="grow" />
        <span className="meta">{run.alive ? run.step ?? 'running' : run.result?.status ?? run.state ?? 'ended'}</span>
        {run.alive && run.started && <span className="meta mono">{span(now / 1000 - run.started)}</span>}
      </div>
      {run.waves.length > 0 && <Strip waves={run.waves} workers={run.workers} />}
      <Section title="Live" count={live.length}>
        {live.length ? live.map((w, i) => <Worker key={w.unit} w={w} now={now} selected={cursor === i} />)
          : <p className="quiet">No worker is live: {run.alive ? 'the run is between steps.' : 'the run has ended.'}</p>}
      </Section>
      {settled.length > 0 && (
        <Section title="Settled" count={settled.length}>
          <div className="settled">{settled.map((w, i) => <Settled key={w.unit} w={w} selected={cursor === live.length + i} />)}</div>
        </Section>
      )}
    </>
  )
}
