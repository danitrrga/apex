// The map of the waves of what is open, from left to right: each agent a tile, the open wave a tab into its agents. What does not fit is
// folded into one tile at either end.
import { Check } from 'lucide-react'
import { Fragment, useLayoutEffect, useRef, type CSSProperties } from 'react'
import type { Agent, Item, Part, Time } from '../../orca/src/reader/shape.ts'
import { Icon, Tile, tipOf, type IconName } from './parts.tsx'
import { columns, waveMap, type WaveIn } from './room.ts'
import { COLOR, plural } from './words.ts'

/** A column of the map: a wave of agents, or a step of the whole phase that has none of its own (the plan, the last review, the merge). */
export type Wave = {
  stage: 'Plan' | 'Build' | 'Review' | 'Fix' | 'Merge'
  name: string
  agents: Agent[]
  node?: { icon: IconName; color: 'n' | 'r'; state: Agent['state'] }
}

const STAGE = { build: 'Build', review: 'Review', fix: 'Fix' } as const
const live = (a: Agent) => a.state === 'working' || a.state === 'asking' || a.state === 'failed'

function stepWaves(part: Part): Wave[] {
  return part.steps.filter((s) => s.agents.length).map((s) => {
    const stage = STAGE[s.kind]
    const several = s.kind === 'build' || part.steps.filter((o) => o.kind === s.kind).length > 1
    return { stage, name: s.kind === 'build' ? `Wave ${s.n}` : several ? `${stage} ${s.n}` : stage, agents: s.agents }
  })
}

/** Where the plan, the last review and the merge stand, by the stage of the phase. */
function around(item: Item): [Agent['state'], Agent['state'], Agent['state']] {
  if (item.stage === 'closed') return ['done', 'done', item.prs?.some((p) => p.state !== 'merged') ? 'working' : 'done']
  if (item.stage === 'reviewing' || item.stage === 'phase-review') return ['done', 'working', 'todo']
  if (item.stage === 'executing') return ['done', 'todo', 'todo']
  if (item.stage === 'cancelled') return ['todo', 'todo', 'todo']
  return ['working', 'todo', 'todo']
}

/** The waves of a subphase; a phase without subphases has its plan before them and its review and merge after them. */
export function wavesOf(item: Item, part: Part): Wave[] {
  const steps = stepWaves(part)
  // a heal has no plan, last review or merge of its own
  if (item.kind === 'heal' || item.parts.length > 1) return steps
  const [plan, review, merge] = around(item)
  const node = (stage: 'Plan' | 'Review' | 'Merge', icon: IconName, color: 'n' | 'r', state: Agent['state']): Wave =>
    ({ stage, name: stage, agents: [], node: { icon, color, state } })
  return [
    node('Plan', 'plan', 'n', plan),
    ...steps,
    ...(part.steps.some((s) => s.kind === 'review') ? [] : [node('Review', 'review', 'r', review)]),
    node('Merge', 'merge', 'n', merge),
  ]
}

/** The numbers that room.ts works with. */
export const measured = (waves: Wave[]): WaveIn[] => waves.map((w) => w.node
  ? { agents: 1, live: w.node.state === 'working', todo: w.node.state === 'todo' }
  : { agents: w.agents.length, live: w.agents.some(live), todo: w.agents.every((a) => a.state === 'todo') })

/** The wave that is open unless the owner chose one: that with a question, a failure or work, else the last that is done. */
export function nowWave(waves: Wave[]): number {
  for (const state of ['asking', 'failed', 'working'] as const) {
    const at = waves.findIndex((w) => w.agents.some((a) => a.state === state))
    if (at >= 0) return at
  }
  const done = waves.findLastIndex((w) => !w.node && w.agents.every((a) => a.state === 'done'))
  return done >= 0 ? done : waves.findIndex((w) => !w.node)
}

/** The open folds, where a number is that of a wave. */
export const FOLD = { done: -1, todo: -2 } as const

const waveState = (w: Wave) => {
  if (w.node) return w.node.state === 'working' ? 'live' : w.node.state
  if (w.agents.some((a) => a.state === 'asking')) return 'wait'
  if (w.agents.some((a) => a.state === 'failed')) return 'bad'
  if (w.agents.some(live)) return 'live'
  return w.agents.every((a) => a.state === 'todo') ? 'todo' : 'done'
}
/** The state of a column for who cannot see its colour. */
const SAYS: Record<string, string> = { wait: 'waits', bad: 'failed', live: 'working', todo: 'not started', done: 'done' }
const all = (w: Wave, state: Agent['state']) => w.agents.length > 1 && w.agents.every((a) => a.state === state)
/** A column in the colour of done is read out as done only when every agent of it is. */
const readOut = (w: Wave, state: string) =>
  state === 'done' && !w.agents.every((a) => a.state === 'done') ? w.name : `${w.name}, ${SAYS[state]}`

type Props = { waves: Wave[]; width: number; open: number; item: Item; part: Part; now: Time; onOpen(wave: number): void }

export function Waves({ waves, width, open, item, part, now, onOpen }: Props) {
  const box = useRef<HTMLDivElement>(null)
  const { items } = waveMap(measured(waves), width)

  // a stage is named once, over its first tile, and only where there is room; the stage at work goes first
  useLayoutEffect(() => {
    const head = box.current!.querySelector<HTMLElement>('.hds')!
    const room = head.getBoundingClientRect()
    const names: { stage: string; x: number; wide: number; now: boolean }[] = []
    let last = ''
    for (const el of box.current!.querySelectorAll<HTMLElement>('[data-ci]')) {
      const stage = el.dataset.lb ?? ''
      const at = el.dataset.now === '1'
      if (stage && stage === last) names[names.length - 1].now ||= at
      else if (stage) names.push({ stage, x: el.getBoundingClientRect().left - room.left, wide: stage.length * 6.2 + 3, now: at })
      last = stage
    }
    const put: { left: number; wide: number }[] = []
    head.replaceChildren()
    for (const name of [...names].sort((a, b) => Number(b.now) - Number(a.now))) {
      const left = Math.max(0, Math.min(name.x, room.width - name.wide))
      if (!put.every((o) => left + name.wide + 6 <= o.left || left >= o.left + o.wide + 6)) continue
      put.push({ left, wide: name.wide })
      const label = document.createElement('span')
      label.className = name.now ? 'lb now' : 'lb'
      label.style.left = `${left}px`
      label.textContent = name.stage
      head.append(label)
    }
  })

  const line = (i: number, todo: boolean) => i > 0 && <span className={`ln ${todo ? 'todo' : ''}`} />

  return (
    <div className="wm" ref={box}>
      <div className="hds" />
      <div className="row">
        {items.map((entry, i) => {
          if ('fold' in entry) {
            const todo = entry.fold === 'todo'
            const at = FOLD[entry.fold]
            const says = `${plural(entry.waves.length, 'step')} ${todo ? 'still to come' : 'done'}`
            return (
              <Fragment key={entry.fold}>
                {line(i, todo)}
                <button className={`wc fo ${entry.fold} ${open === at ? 'sel' : ''}`} data-tab={open === at ? '1' : undefined} data-ci={i}
                  aria-label={says} aria-pressed={open === at}
                  data-tip={`${says}\n${entry.waves.map((w) => waves[w].name).join(', ')}`}
                  onClick={() => onOpen(at)}>
                  {!todo && <Check className="i" aria-hidden="true" />}
                  <b>{todo ? '+' : ''}{entry.waves.length}</b>
                </button>
              </Fragment>
            )
          }
          const wave = waves[entry.wave]
          const state = waveState(wave)
          const sel = open === entry.wave && !wave.node
          const color = wave.node?.color ?? COLOR[(wave.agents.find(live) ?? wave.agents[0]).role]
          const same = all(wave, 'failed') || all(wave, 'asking')
          const attributes = {
            className: `wc ${state} ${same ? 'same' : ''} ${color} ${sel ? 'sel' : ''} ${wave.node ? 'st' : ''}`,
            style: { '--g': columns(wave.agents.length) } as CSSProperties,
            'data-tab': sel ? '1' : undefined,
            'data-ci': i,
            'data-lb': wave.stage,
            'data-now': state === 'live' || state === 'wait' || state === 'bad' ? '1' : undefined,
          }
          return (
            <Fragment key={entry.wave}>
              {line(i, state === 'todo')}
              {wave.node ? (
                <div {...attributes} role="img" aria-label={readOut(wave, state)}>
                  <span className={`tl ${wave.node.color} ${wave.node.state}`} style={{ '--s': `${entry.size}px` } as CSSProperties}>
                    <Icon name={wave.node.icon} />
                  </span>
                </div>
              ) : (
                <button {...attributes} aria-label={readOut(wave, state)} aria-pressed={sel} onClick={() => onOpen(entry.wave)}>
                  {wave.agents.map((a) => (
                    <Tile key={a.id} role={a.role} state={a.state} size={entry.size} id={a.id} tip={tipOf(a, part, item, now)} />
                  ))}
                  {same && <span className={`mk1 ${all(wave, 'failed') ? 'x' : ''}`} />}
                </button>
              )}
            </Fragment>
          )
        })}
      </div>
    </div>
  )
}
