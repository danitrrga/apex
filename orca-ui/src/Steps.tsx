// The menu of the subphases: a row of equal steps, each with its number, how many agents are done and the agents by wave. It runs as a tab
// into the panel under it, whose first line names the open step, or the one pointed at.
import { Check } from 'lucide-react'
import { useState, type CSSProperties, type ReactNode } from 'react'
import type { Item, Part } from '../../orca/src/reader/shape.ts'
import { Flow } from './parts.tsx'
import { blocks, menu, narrow, type End, type StepState } from './room.ts'
import { COLOR, money, partName, partNum } from './words.ts'

const agentsOf = (part: Part) => part.steps.flatMap((s) => s.agents)

export function stepState(part: Part): StepState {
  const agents = agentsOf(part)
  if (agents.some((a) => a.state === 'asking')) return 'waits'
  if (agents.some((a) => a.state === 'failed')) return 'failed'
  if (agents.some((a) => a.state === 'working')) return 'live'
  if (agents.length ? agents.every((a) => a.state === 'done') : part.state === 'done') return 'done'
  return 'todo'
}

/** How a subphase stands, in words. */
export function partSays(part: Part, item: Item): string {
  const agents = agentsOf(part)
  const count = (state: string) => agents.filter((a) => a.state === state).length
  const state = stepState(part)
  if (state === 'waits') return 'waits'
  if (state === 'failed') return `${count('failed')} failed`
  if (state === 'live') return `${count('working')} working`
  if (state === 'todo') return `${agents.length} task${agents.length === 1 ? '' : 's'}`
  const pr = item.prs?.findLast((p) => p.part === part.num)
  if (!pr) return 'done'
  return `#${pr.number} ${pr.owner_merges ? 'is yours' : pr.state === 'merged' ? 'merged' : 'open'}`
}

/** The number of a step: what its own adds to that of the phase. */
const short = (part: Part, item: Item) => partNum(part, item).replace(`${item.num}.`, '').replace(/^0/, '')

function Mark({ state }: { state: StepState }) {
  return state === 'waits' || state === 'failed' ? <em className={`m13 ${state}`} /> : null
}

type Props = {
  item: Item; open: number; width: number
  onOpen(part: number): void
  /** The panel under the row, given the line that names what is read. */
  children(name: ReactNode): ReactNode
}

export function Steps({ item, open, width, onOpen, children }: Props) {
  const [peek, setPeek] = useState<number | null>(null)
  const parts = item.parts
  const states = parts.map(stepState)
  const row = menu(states, open, width)
  const shown = parts.slice(row.first, row.first + row.shown)
  const size = blocks(width, row, shown.map((p) => p.steps.map((s) => s.agents.length)))
  const read = parts[peek ?? open]

  const name = (
    <div className={`nm1 ${peek !== null ? 'pv' : ''}`}>
      <b data-tip={`${partNum(read, item)} ${partName(read, item)}`}>{partName(read, item)}</b>
      <span>{partSays(read, item)}</span>
    </div>
  )

  const end = (side: End | null, before: boolean) => {
    if (!side) return null
    const hidden = parts[side.to]
    return (
      <button className="ed" data-tip={side.mark ? `${partNum(hidden, item)} ${partName(hidden, item)}\n${partSays(hidden, item)}` : `${side.more} more`}
        aria-label={`${side.more} more ${before ? 'before' : 'after'}`} onClick={() => onOpen(side.to)}>
        <span className="h13">
          <b>{before ? `‹ ${side.more}` : `+${side.more}`}</b>
          {side.mark && <Mark state={side.mark} />}
        </span>
      </button>
    )
  }

  return (
    <Flow>
      <div className={`d13 ${narrow(width) ? 'nar' : ''}`}>
        {end(row.left, true)}
        {shown.map((part, i) => {
          const at = row.first + i
          const sel = at === open
          const state = states[at]
          const agents = agentsOf(part)
          const done = agents.filter((a) => a.state === 'done').length
          const usd = agents.reduce((sum, a) => sum + (a.usd ?? 0), 0)
          const look = sel ? undefined : () => setPeek(at)
          const away = () => setPeek(null)
          return (
            <button key={partNum(part, item)} className={`${state} ${sel ? 'sel' : ''}`} data-tab={sel ? '1' : undefined}
              aria-label={`${partNum(part, item)} ${partName(part, item)}\n${partSays(part, item)}${usd ? `, ${money(usd)}` : ''}`}
              onClick={() => { away(); onOpen(at) }} onMouseEnter={look} onMouseLeave={away} onFocus={look} onBlur={away}>
              <span className="h13">
                <b>{short(part, item)}</b>
                {agents.length > 0 && done === agents.length
                  ? <span className="fr ok"><Check className="i" aria-hidden="true" /></span>
                  : <span className="fr">{done}<i>/{agents.length}</i></span>}
                <Mark state={state} />
              </span>
              <span className="st15" style={{ '--cw': `${size.w.toFixed(2)}px`, '--cg': `${size.gap}px` } as CSSProperties}>
                {part.steps.filter((s) => s.agents.length).map((step) => {
                  const high = Math.min(size.high, 29 / step.agents.length)
                  const between = high > 3 ? 1.6 : 0.7
                  return (
                    <span key={`${step.kind}${step.n}`} style={{ '--ch': `${(high - between).toFixed(2)}px`, '--cz': `${between}px` } as CSSProperties}>
                      {step.agents.map((a) => <u key={a.id} className={`t15 ${COLOR[a.role]} ${a.state}`} data-id={a.id} />)}
                    </span>
                  )
                })}
              </span>
            </button>
          )
        })}
        {end(row.right, false)}
      </div>
      <div className="pan1" data-pan="1">{children(name)}</div>
    </Flow>
  )
}
