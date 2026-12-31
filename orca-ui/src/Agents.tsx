// The agents of the open wave: title, what it does, state, time, price, its signs of life and, when open, its last steps. And, behind a
// fold, the waves that the map has no room for.
import { Check } from 'lucide-react'
import type { KeyboardEvent } from 'react'
import type { Live } from '../../orca/src/live.ts'
import type { Agent, Part, Time } from '../../orca/src/reader/shape.ts'
import { Glyph, Icon, quietFor, Tile } from './parts.tsx'
import { earlier, listed } from './room.ts'
import type { Wave } from './Waves.tsx'
import { agentName, clock, COLOR, money, span, STATE } from './words.ts'

/** Its last five minutes, a tick for each moment; what is long ago fades. */
function Beats({ beats, now }: { beats: Time[]; now: Time }) {
  const lit = new Set(beats.map((t) => 35 - Math.floor((now - t) / (300 / 36))))
  return (
    <span className="bt" data-tip="Its last five minutes">
      {Array.from({ length: 36 }, (_, i) => <u key={i} className={lit.has(i) ? 'on' : ''} />)}
    </span>
  )
}

function took(a: Agent, now: Time): string {
  const since = a.state === 'asking' ? a.asked : a.state === 'failed' || a.state === 'stopped' ? a.ended : null
  if (since !== null) return span(now - since)
  const until = a.state === 'done' ? a.ended : now
  return a.started !== null && until !== null ? span(until - a.started) : ''
}

const resultOf = (a: Agent) =>
  Object.entries(a.result ?? {}).map(([word, n]) => `${n} ${n === 1 ? word.slice(0, -1) : word}`).join(', ')

const RANK = (a: Agent, now: Time) =>
  a.state === 'asking' ? 0 : a.state === 'failed' ? 1 : quietFor(a, now) !== null ? 2 : a.state === 'working' ? 3 : 4

type RowProps = { agent: Agent; part: Part; live: Live | undefined; now: Time; small: boolean; open: boolean; onToggle(): void; onOpen(): void }

function Row({ agent: a, part, live, now, small, open, onToggle, onOpen }: RowProps) {
  const quiet = quietFor(a, now)
  const steps = live?.steps ?? []
  const more = steps.length > 1 // one step is what the line already says
  const shown = open && more
  const word = a.state === 'stopped' ? 'Stopped' : a.state === 'asking' ? 'Waits' : a.state === 'failed' ? 'Failed' : quiet !== null ? 'Silent' : ''
  const says = a.state === 'todo' ? (a.needs.length ? '' : 'Not started')
    : a.state === 'stopped' ? 'Its work is kept'
    : quiet !== null ? `Nothing for ${span(quiet)}`
    : a.state === 'asking' ? 'Has a question'
    : (a.state === 'working' && steps.at(-1)?.[1]) || resultOf(a)
  const beats = live?.ticks.length ? live.ticks : a.beats
  const press = (e: KeyboardEvent) => {
    if (e.target !== e.currentTarget || (e.key !== 'Enter' && e.key !== ' ')) return
    e.preventDefault()
    onOpen()
  }
  return (
    <div className={`ar ${COLOR[a.role]} ${a.state} ${shown ? 'on' : ''} ${small ? 'sm' : ''}`}>
      {/* the row takes the pointer, its title takes the keys: a button may hold no other button */}
      <div className="rw" data-id={a.id} onClick={onOpen}>
        <Tile role={a.role} state={a.state} model={a.model} id={a.id} />
        <b role="button" tabIndex={0} aria-label={`${agentName(a, part)}, ${STATE[a.state]}`} onKeyDown={press}>{agentName(a, part)}</b>
        <span className="a">
          {word ? <em>{word}</em> : a.state === 'working' ? <Glyph state="working" seed={a.id} /> : a.state === 'done' && <Check className="i" aria-hidden="true" />}
          {took(a, now)}
        </span>
        {!small && (
          <>
            <p>{says}</p>
            <span className="z">
              {a.usd !== null && money(a.usd)}
              {more && (
                <button className="cv2" aria-label="Show its last steps" aria-expanded={shown}
                  onClick={(e) => { e.stopPropagation(); onToggle() }}><Icon name="chevron" /></button>
              )}
            </span>
            {a.state === 'working' && beats && beats.length > 0 && <Beats beats={beats} now={now} />}
          </>
        )}
      </div>
      {shown && <ol>{steps.map(([at, text], i) => <li key={i}><span>{text}</span><span>{clock(at)}</span></li>)}</ol>}
    </div>
  )
}

type Props = {
  agents: Agent[]; part: Part; live: Record<string, Live>; now: Time; opened: string | null; full: boolean
  onFull(): void; onToggle(agent: string | null): void; onOpen(agent: string): void
}

/** What waits, failed or is silent stands first. */
export function Agents({ agents, part, live, now, opened, full, onFull, onToggle, onOpen }: Props) {
  const sorted = [...agents].sort((a, b) => RANK(a, now) - RANK(b, now))
  const { shown, small } = listed(sorted.length)
  const cut = full ? sorted.length : shown
  const rest = sorted[cut]
  return (
    <div className="wl">
      {sorted.slice(0, cut).map((a) => (
        <Row key={a.id} agent={a} part={part} live={live[a.id]} now={now} open={opened === a.id}
          small={small && ((a.state === 'working' && quietFor(a, now) === null) || a.state === 'done' || a.state === 'todo')}
          onToggle={() => onToggle(opened === a.id ? null : a.id)} onOpen={() => onOpen(a.id)} />
      ))}
      {rest && <button className="mo" onClick={onFull}>{sorted.length - cut} more, all {rest.state === 'working' ? 'working' : STATE[rest.state]}</button>}
    </div>
  )
}

type FoldProps = { waves: Wave[]; folded: number[]; full: boolean; onFull(): void; onOpen(wave: number): void }

/** The waves behind a fold, the last seven; a click opens one. */
export function Folded({ waves, folded, full, onFull, onOpen }: FoldProps) {
  const hidden = full ? 0 : earlier(folded.length)
  return (
    <div className="wl">
      {folded.slice(hidden).map((i) => {
        const wave = waves[i]
        const usd = wave.agents.reduce((sum, a) => sum + (a.usd ?? 0), 0)
        return (
          <button key={i} className="wr" disabled={!!wave.node} onClick={() => onOpen(i)}>
            <span className="mi">
              <span>{wave.agents.slice(0, 4).map((a) => <u key={a.id} className={`${COLOR[a.role]} ${a.state}`} />)}</span>
            </span>
            <b>{wave.name}</b>
            <span className="d">{wave.node ? '' : `${wave.agents.length} agent${wave.agents.length === 1 ? '' : 's'}`}</span>
            <span className="z">{usd ? money(usd) : ''}</span>
          </button>
        )
      })}
      {hidden > 0 && <button className="mo" onClick={onFull}>{hidden} earlier</button>}
    </div>
  )
}
