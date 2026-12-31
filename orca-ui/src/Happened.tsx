// What happened in the open subphase: a clock with a line of dots for each agent, and the four newest events of the phase.
import { useEffect, useRef, useState } from 'react'
import type { Agent, Event, Item, Part, Time } from '../../orca/src/reader/shape.ts'
import type { Block } from './Page.tsx'
import { openPart } from './part.ts'
import { quietFor, tipOf } from './parts.tsx'
import { agentName, clock, COLOR, span } from './words.ts'

const PAUSE = 1500 // a pause longer than this is folded
const GAP = 15 // the width of a folded pause
const STEP = 5 // the width of one dot or bar

type Timed = Agent & { started: Time }

function Clock({ part, item, now, width }: { part: Part; item: Item; now: Time; width: number }) {
  const agents = part.steps.flatMap((s) => s.agents).filter((a): a is Timed => a.started !== null).sort((a, b) => a.started - b.started)
  if (!agents.length) return null
  const beatsOf = (a: Agent) => a.beats ?? []
  const live = agents.some((a) => a.state === 'working' || a.state === 'asking')
  const lastOf = (a: Timed) => a.ended ?? beatsOf(a).at(-1) ?? a.started
  const t0 = agents[0].started
  const t1 = live ? now : Math.max(...agents.map(lastOf))
  const right = live ? width - 10 : width - 3

  const moments = agents.flatMap((a) => [a.started, ...beatsOf(a)]).concat(t1).sort((a, b) => a - b)
  const cuts: [Time, Time][] = moments.slice(1).flatMap((t, i) => (t - moments[i] > PAUSE ? [[moments[i] + 60, t - 60]] : []))
  const lost = cuts.reduce((sum, [a, b]) => sum + b - a, 0)
  const scale = (right - 3 - cuts.length * GAP) / Math.max(60, t1 - t0 - lost)
  const x = (t: Time) => {
    let folded = 0
    let gaps = 0
    for (const [a, b] of cuts) {
      if (t >= b) {
        folded += b - a
        gaps += GAP
      } else if (t > a) {
        folded += t - a
        gaps += GAP / 2
      }
    }
    return 3 + (t - t0 - folded) * scale + gaps
  }

  // each agent takes the first line that is free where it starts
  const ends: number[] = []
  const rows = agents.map((a) => {
    const on = a.state === 'working' || a.state === 'asking'
    const end = on ? t1 : lastOf(a)
    let line = ends.findIndex((z) => z + 6 <= x(a.started))
    if (line < 0) line = ends.length
    ends[line] = x(end)
    return { a, line, end }
  })

  const bars = ends.length > 7
  const lineHeight = ends.length > 3 ? 8 : 10
  const height = bars ? 34 : (ends.length - 1) * lineHeight + 8

  const drawBars = () => {
    const columns = Array.from({ length: Math.max(1, Math.floor((right - 3) / STEP)) }, () => ({ b: 0, r: 0, f: 0, o: 0 }))
    for (const a of agents) {
      const hit = new Set(beatsOf(a).filter((t) => t <= t1).map((t) => Math.min(columns.length - 1, Math.floor((x(t) - 3) / STEP))))
      for (const i of hit) columns[i][COLOR[a.role]]++
    }
    const most = Math.max(1, ...columns.map((c) => c.b + c.r + c.f + c.o))
    return columns.flatMap((column, i) => {
      let y = height
      return Object.entries(column).filter(([, n]) => n).map(([kind, n]) => {
        const h = (n / most) * (height - 2)
        y -= h
        return <rect key={`${i}${kind}`} className={kind} x={3 + i * STEP} y={y} width="3.4" height={h} rx="1" fill="var(--c)" opacity=".8" />
      })
    })
  }

  const drawLines = () => rows.map(({ a, line, end }) => {
    const y = 4 + line * lineHeight
    const x0 = x(a.started)
    const dots = new Map<number, number>()
    for (const t of beatsOf(a).filter((t) => t >= a.started && t <= t1)) {
      const k = Math.round((x(t) - x0) / STEP)
      dots.set(k, (dots.get(k) ?? 0) + 1)
    }
    const last = Math.min(x0 + Math.max(0, ...dots.keys()) * STEP, right)
    const still = a.state === 'asking' || quietFor(a, now) !== null
    const xe = Math.max(last, Math.min(x(end), right))
    return (
      <g key={a.id} className={`tk1 ${COLOR[a.role]}`} data-id={a.id} data-tip={`${tipOf(a, part, item, now)}\n${beatsOf(a).length} steps`}>
        <rect x={x0 - 3} y={y - lineHeight / 2} width={xe - x0 + 6} height={lineHeight} rx="2" fill="transparent" />
        <path d={`M${x0} ${y}H${still ? last : xe}`} stroke="var(--line)" strokeWidth=".8" />
        {still && right - last > 6 && <path d={`M${last + 4} ${y}H${right}`} stroke="var(--wait)" strokeWidth="1.2" strokeDasharray="1.5 3" strokeLinecap="round" />}
        {[...dots].map(([k, n]) => (
          <circle key={k} cx={Math.min(x0 + k * STEP, right)} cy={y} r={1.1 + Math.min(1.05, Math.sqrt(n - 1) * 0.55)} fill="var(--c)"
            opacity={a.state === 'done' ? 0.62 : 1} />
        ))}
        {a.state === 'failed' && <path d={`M${xe + 3} ${y - 2.4}l4.8 4.8m0-4.8l-4.8 4.8`} stroke="var(--mfg)" strokeWidth="1.5" strokeLinecap="round" />}
      </g>
    )
  })

  const steps = agents.reduce((sum, a) => sum + beatsOf(a).length, 0)
  return (
    <>
      <svg width={width} height={height}>
        {bars ? drawBars() : drawLines()}
        {cuts.map(([a, b]) => {
          const c = x((a + b) / 2)
          return (
            <g key={a} data-tip={`${span(b - a)} without work`}>
              <rect x={c - 7} y="-3" width="14" height={height + 6} fill="var(--card)" />
              <path d={`M${c - 3} ${height / 2 + 4}l3 -8M${c + 1} ${height / 2 + 4}l3 -8`} stroke="var(--dim)" strokeWidth="1.2" strokeLinecap="round" />
            </g>
          )
        })}
        {live && (
          <>
            <path d={`M${width - 2} 0V${height}`} stroke="var(--dim)" strokeWidth="1.2" strokeLinecap="round" />
            <circle cx={width - 2} cy="-1" r="2.2" fill="var(--fg)" />
          </>
        )}
      </svg>
      <div>
        <span>{clock(t0)}</span>
        <span>{cuts.length ? `${span(lost)} without work` : `${steps} steps`}</span>
        <span>{live ? 'now' : clock(t1)}</span>
      </div>
    </>
  )
}

const STAGES: Record<string, string> = {
  discuss: 'Discussion started', premortem: 'Pre-mortem started', postmortem: 'The plan is ready', executing: 'Building started',
  reviewing: 'Review started', 'phase-review': 'Ready to look at',
}

function says(event: Event, item: Item): string {
  const part = event.part === undefined ? '' : `${event.part} `
  if (event.code === 'merged') return `#${event.number} merged`
  if (event.code === 'checks') return `${part}${event.ok ? 'Checks passed' : 'Checks failed'}`
  if (event.code === 'stage') {
    if (event.stage === 'closed' || event.stage === 'cancelled') return `${part || `The ${item.kind} `}is ${event.stage}`
    if (event.stage === 'phase-review' && part) return `${part}is ready to look at`
    return `${part}${STAGES[event.stage!] ?? event.stage}`
  }
  if (event.code === 'failed' || event.code === 'asked') {
    const of = item.parts.find((p) => p.steps.some((s) => s.agents.some((a) => a.id === event.agent)))
    const agent = of?.steps.flatMap((s) => s.agents).find((a) => a.id === event.agent)
    return `${agent ? agentName(agent, of!) : 'An agent'} ${event.code === 'failed' ? 'failed' : 'asks'}`
  }
  const [kind, how] = event.code.split('-')
  // a review or a repair has its number only where the part has more than one
  const several = item.parts.some((p) => (event.part === undefined || p.num === event.part) && p.steps.filter((s) => s.kind === kind).length > 1)
  const n = kind === 'wave' || several ? ` ${event.n}` : ''
  return `${part}${kind.charAt(0).toUpperCase()}${kind.slice(1)}${n} ${how}`
}

export function Happened({ item, now, open }: Block) {
  const box = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(0)
  const part = item.parts[openPart(item, open.sub)]
  const timed = !!part?.steps.some((s) => s.agents.some((a) => a.started !== null))
  useEffect(() => {
    if (!box.current) return
    const seen = new ResizeObserver(([e]) => setWidth(e.contentRect.width))
    seen.observe(box.current)
    return () => seen.disconnect()
  }, [timed])
  if (!timed && !item.events.length) return null
  return (
    <section className="h11">
      <h3>What happened</h3>
      {timed && <div className="tm" ref={box}>{width > 0 && <Clock part={part!} item={item} now={now} width={width} />}</div>}
      {item.events.length > 0 && (
        <ol>
          {item.events.slice(0, 4).map((e, i) => <li key={i}><span>{says(e, item)}</span><span>{clock(e.at)}</span></li>)}
        </ol>
      )}
    </section>
  )
}
