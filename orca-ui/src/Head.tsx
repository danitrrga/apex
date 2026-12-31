// The top of the page: the dial of the milestone, the name that opens the list, how the phase stands, the other phases at work, and the
// orchestrator's line.
import type { CSSProperties } from 'react'
import type { Item, Picture, Time } from '../../orca/src/reader/shape.ts'
import { Glyph, Icon, Tile } from './parts.tsx'
import { orchestrator, span, type Tone } from './words.ts'

type Props = { picture: Picture; item: Item; stale: boolean; list: boolean; onList(): void; onLoad(id: string): void }

const working = (item: Item) => item.parts.flatMap((p) => p.steps.flatMap((s) => s.agents)).filter((a) => a.state === 'working').length
/** The colour of work of another item: that of its word, when that is one of work. */
const workTone = (tone: Tone) => (tone === 'b' || tone === 'r' || tone === 'f' ? tone : 'n')

function Dial({ picture, item, onList, onLoad }: Pick<Props, 'picture' | 'item' | 'onList' | 'onLoad'>) {
  const rows = picture.milestones.find((m) => m.rows.some((r) => r.id === item.id))?.rows.filter((r) => r.kind === 'phase')
  // one tick alone says nothing
  if (!rows || rows.length < 2) return <span />
  const all = [...rows].sort((a, b) => a.num.localeCompare(b.num, 'en', { numeric: true }))
  const at = all.findIndex((r) => r.id === item.id)
  const SHOWN = 17
  const long = all.length > SHOWN
  const first = long ? Math.max(0, Math.min(all.length - SHOWN, at - 8)) : 0
  return (
    <span className={`dial ${long ? 'long' : ''}`} style={{ '--dw': `${all.length <= 14 ? 11.5 : 9}px` } as CSSProperties}>
      {all.slice(first, first + SHOWN).map((row) => {
        const other = picture.active.includes(row.id) ? picture.items[row.id] : undefined
        const state = other && orchestrator(other, false)
        const current = row.id === item.id
        const says = state ? (state.tone === 'w' ? 'waits for you' : working(other!) ? `${working(other!)} working` : 'at work')
          : row.state === 'done' ? 'done' : 'not started'
        return (
          <button key={row.id} className={`${state ? (state.tone === 'w' ? 'wait' : `act ${workTone(state.tone)}`) : row.state} ${current ? 'cur' : ''}`}
            data-tip={`${row.num} ${row.name}\n${says}`} aria-label={`${row.num} ${row.name}`}
            onClick={current ? onList : other ? () => onLoad(row.id) : undefined}>
            {current && <i>{row.num}</i>}
            <u />
          </button>
        )
      })}
    </span>
  )
}

function Also({ picture, item, onLoad }: Pick<Props, 'picture' | 'item' | 'onLoad'>) {
  const others = picture.active.filter((id) => id !== item.id && picture.items[id]).map((id) => picture.items[id])
    .map((other) => ({ other, ...orchestrator(other, false) }))
    .sort((a, b) => Number(b.tone === 'w') - Number(a.tone === 'w'))
  if (!others.length) return null
  return (
    <div className="also">
      {others.map(({ other, tone }) => (
        <button key={other.id} className={tone === 'w' ? 'w' : workTone(tone)} onClick={() => onLoad(other.id)}>
          <Icon name={tone === 'w' ? 'talk' : 'build'} />
          <span>{other.name}</span>
          <em>{tone === 'w' ? 'waits' : working(other)}</em>
        </button>
      ))}
    </div>
  )
}

export function Head({ picture, item, stale, list, onList, onLoad }: Props) {
  const { word, tone } = orchestrator(item, stale)
  const milestone = picture.milestones.find((m) => m.rows.some((r) => r.id === item.id))
  const moving = working(item) > 0 && (tone === 'b' || tone === 'r' || tone === 'f')
  return (
    <>
      <div className="tp3">
        {milestone
          ? <button className="ml" data-tip={`Milestone ${milestone.num}\nClick for the other milestones`} onClick={onList}>{milestone.num}</button>
          : <span />}
        <Dial picture={picture} item={item} onList={onList} onLoad={onLoad} />
        <span className={`pl1 ${tone}`}>{moving ? <Glyph state="working" seed="w3" /> : <i />}{word}</span>
      </div>
      <button className="hd3 h10" aria-expanded={list} onClick={onList}>
        <h2 data-tip={`${item.num} ${item.name}`}>{item.name}</h2>
        <Icon name="chevron" />
      </button>
      {!list && <Also picture={picture} item={item} onLoad={onLoad} />}
    </>
  )
}

/** The orchestrator, always one line. It says that it waits and since when; what it asks is in the chat, and is never brought here. */
export function LeadLine({ item, now, onOpen }: { item: Item; now: Time; onOpen(): void }) {
  const { line, tone } = orchestrator(item, false)
  const { state, since } = item.lead
  const waits = tone === 'w'
  const bad = tone === 'x'
  // a chat that rests has the plain tile; only one of which nothing is known is drawn as not there
  const tile = waits ? 'asking' : bad ? 'failed' : state === 'working' ? 'working' : state === 'done' ? 'done' : state === null ? 'todo' : ''
  return (
    <button className={`oc o ${waits ? 'wait' : bad ? 'bad' : ''}`} onClick={onOpen}>
      <Tile role="lead" state={tile} size={24} />
      <b>Orchestrator</b>
      <p>{line}</p>
      <span className="a">
        {state === 'working' && <Glyph state="working" seed="orc" />}
        {since !== null && span(now - since)}
        {(waits || bad) && <Icon name="go" />}
      </span>
    </button>
  )
}
