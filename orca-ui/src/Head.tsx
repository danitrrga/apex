// The top of the page: the dial of the milestone, the name that opens the list, how the phase stands, the other phases at work, and the
// orchestrator's line.
import type { CSSProperties } from 'react'
import type { Item, Picture, Time } from '../../orca/src/reader/shape.ts'
import { Glyph, Icon, Tile } from './parts.tsx'
import { orchestrator, ROW_WORD, span, workTone } from './words.ts'

type Props = { picture: Picture; item: Item; stale: boolean; list: boolean; onList(): void; onLoad(id: string): void }

const working = (item: Item) => item.parts.flatMap((p) => p.steps.flatMap((s) => s.agents)).filter((a) => a.state === 'working').length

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
        const colour = other && workTone(other)
        const current = row.id === item.id
        const says = colour
          ? (colour === 'w' ? 'waits for you' : working(other!) ? `${working(other!)} working` : orchestrator(other!, false).word.toLowerCase())
          : ROW_WORD[row.state]
        return (
          <button key={row.id} className={`${colour ? (colour === 'w' ? 'wait' : `act ${colour}`) : row.state} ${current ? 'cur' : ''}`}
            data-tip={[`${row.num} ${row.name}`, says].filter(Boolean).join('\n')}
            aria-label={[`${row.num} ${row.name}`, says].filter(Boolean).join(', ')}
            // a tick that leads nowhere is no stop of the Tab key; `disabled` would take its small text away too
            aria-disabled={!current && !other} tabIndex={current || other ? undefined : -1}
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
    .map((other) => ({ other, colour: workTone(other) }))
    .sort((a, b) => Number(b.colour === 'w') - Number(a.colour === 'w'))
  if (!others.length) return null
  return (
    <div className="also">
      {others.map(({ other, colour }) => (
        <button key={other.id} className={colour} onClick={() => onLoad(other.id)}>
          <Icon name={colour === 'w' ? 'talk' : 'build'} />
          <span>{other.name}</span>
          <em>{colour === 'w' ? 'waits' : working(other) || orchestrator(other, false).word.toLowerCase()}</em>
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
        {word ? <span className={`pl1 ${tone}`}>{moving ? <Glyph state="working" seed="w3" /> : <i />}{word}</span> : <span />}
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
