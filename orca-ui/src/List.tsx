// The way to other phases: the milestones as cards, then the phases of the one chosen, or its heals.
// referent: the settled page of the sidebar (pick, inside, pick12)
import { Search } from 'lucide-react'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import type { Item, Part, Picture, Row } from '../../orca/src/reader/shape.ts'
import { day, Heals, plural } from './Heals.tsx'
import type { Block } from './Page.tsx'
import { COLOR, money, orchestrator } from './words.ts'
import './list.css'

const SHOWN = 6
const agentsOf = (part: Part) => part.steps.flatMap((s) => s.agents)
const byNum = (a: { num: string }, b: { num: string }) => a.num.localeCompare(b.num, 'en', { numeric: true })

/** How another item at work stands: it waits for the owner, or the colour of its work. */
function standing(item: Item): { waits: boolean; colour: string } {
  const { tone } = orchestrator(item, false)
  return { waits: tone === 'w', colour: tone === 'b' || tone === 'r' || tone === 'f' ? tone : 'n' }
}

function subphase(part: Part, item: Item) {
  const agents = agentsOf(part)
  const count = (state: string) => agents.filter((a) => a.state === state).length
  const live = agents.find((a) => a.state === 'working' || a.state === 'asking' || a.state === 'failed')
  const usd = agents.reduce((sum, a) => sum + (a.usd ?? 0), 0)
  const price = usd ? money(usd) : ''
  // `rank` puts what waits or failed on top
  if (count('asking')) return { rank: 0, mark: 'wait', word: 'waits', price }
  if (count('failed')) return { rank: 1, mark: 'bad', word: `${count('failed')} failed`, price }
  if (live) return { rank: 2, mark: `act ${COLOR[live.role]}`, word: `${count('working')} working`, price }
  if (count('done') < agents.length || !agents.length) return { rank: 3, mark: 'todo', word: plural(agents.length, 'task'), price }
  const pr = item.prs?.find((p) => p.part === part.num)
  const word = pr && (pr.owner_merges || pr.state === 'merged') ? `#${pr.number} ${pr.owner_merges ? 'is yours' : 'merged'}` : 'done'
  return { rank: 4, mark: 'done', word, price }
}

/** One group: its head with a count, and six rows until the owner asks for all or searches. */
function Group<T>({ title, total, rows, name, of, open, set, draw }: Pick<Block, 'open' | 'set'> &
  { title: string; total: number | string; rows: T[]; name: string; of: string; draw(row: T): ReactNode }) {
  if (!rows.length) return null
  const all = open.search !== '' || open.more.includes(name)
  const shown = all ? rows : rows.slice(0, SHOWN)
  const more = shown.length < rows.length &&
    <button className="more" onClick={() => set({ more: [...open.more, name] })}>Show {rows.length - shown.length} more</button>
  // the plain list holds its button; a card has it under itself
  const card = of !== 'pl'
  return (
    <div>
      <div className="h"><span>{title}</span><span>{total}</span></div>
      <div className={of}>
        {shown.map(draw)}
        {!card && more}
      </div>
      {card && more}
    </div>
  )
}

function Phases({ picture, rows, inside, onLoad, ...block }: Block & { picture: Picture; rows: Row[]; inside: boolean; onLoad(id: string): void }) {
  const { item, open, set } = block
  const find = open.search.toLowerCase()
  const hit = (num: string | null, name: string | null) => `${num ?? ''} ${name ?? ''}`.toLowerCase().includes(find)

  const own = inside && item.parts.length > 1
  const parts = own ? item.parts.map((part, at) => ({ part, at, ...subphase(part, item) })) : []
  const found = parts.filter((p) => hit(p.part.num, p.part.name))
  if (parts.length > SHOWN) found.sort((a, b) => a.rank - b.rank || b.at - a.at)

  // the item in view has its subphases on top, so it has no row of its own
  const listed = rows.filter((r) => !(own && r.id === item.id))
  const working = listed.filter((r) => picture.active.includes(r.id) && picture.items[r.id])
  const rest = listed.filter((r) => !working.includes(r) && hit(r.num, r.name)).sort(byNum)
  const openRows = rest.filter((r) => r.state !== 'done')
  const done = rest.filter((r) => r.state === 'done').reverse()
  const at = working.filter((r) => hit(r.num, r.name))

  const row = (r: Row) => (
    <button key={r.id} className={r.state} onClick={() => onLoad(r.id)}>
      <span className={`nt ${r.state}`}>{r.num}</span>
      <b>{r.name}</b>
      <span className="m">{r.usd === null ? '' : money(r.usd)}</span>
      <span className="z">
        {r.state === 'todo' ? 'not started' : r.state === 'cancelled' ? 'cancelled' : r.closed === null ? '' : day(r.closed)}
      </span>
    </button>
  )

  return (
    <>
      <Group title={`In ${item.name}`} total={`${parts.filter((p) => p.mark === 'done').length} of ${parts.length}`} rows={found}
        name="inside" of="pa sb" open={open} set={set}
        draw={({ part, mark, word, price }) => (
          <button key={part.num} onClick={() => {
            set({ sub: part.num, wave: null, agent: null })
            onLoad(item.id)
          }}>
            <span className={`nt ${mark}`}>{part.num?.startsWith(item.num) ? part.num.slice(item.num.length) : part.num}</span>
            <b>{part.name}</b>
            <span className="s">{word}</span>
            <span className="mi">
              {part.steps.map((step, i) => (
                <span key={i}>{step.agents.slice(0, 9).map((a) => <u key={a.id} className={`${COLOR[a.role]} ${a.state}`} />)}</span>
              ))}
            </span>
            <span className="z">{price}</span>
          </button>
        )} />
      {at.length > 0 && (
        <div>
          <div className="h"><span>At work</span><span>{working.length}</span></div>
          <div className="pa">
            {at.map((r) => {
              const other = picture.items[r.id]
              const { waits, colour } = standing(other)
              const agents = other.parts.flatMap(agentsOf)
              const failed = agents.filter((a) => a.state === 'failed').length
              return (
                <button key={r.id} onClick={() => onLoad(r.id)}>
                  <span className={`nt ${waits ? 'wait' : `act ${colour}`}`}>{r.num}</span>
                  <b>{r.name}</b>
                  <span className="s">
                    {waits ? 'waits for you' : failed ? `${failed} failed` : `${agents.filter((a) => a.state === 'working').length} working`}
                  </span>
                  <span className={`mini ${agents.length > 14 ? 'tiny' : ''}`}>
                    {other.parts.flatMap((p) => p.steps).map((step, i) => (
                      <span key={i}>{step.agents.map((a) => <u key={a.id} className={`${COLOR[a.role]} ${a.state}`} />)}</span>
                    ))}
                  </span>
                  <span className="z">{other.cost.usd === null ? '' : money(other.cost.usd)}</span>
                </button>
              )
            })}
          </div>
        </div>
      )}
      <Group title="Open" total={openRows.length} rows={openRows} name="open" of="pl" open={open} set={set} draw={row} />
      <Group title="Done" total={done.length} rows={done} name="done" of="pl" open={open} set={set} draw={row} />
      {!found.length && !at.length && !rest.length && <div className="h"><span>No phase with that name</span></div>}
    </>
  )
}

export function List({ onLoad, ...block }: Block & { onLoad(id: string): void }) {
  const { sidebar, item, open, set } = block
  const picture = sidebar.picture!
  const { milestones } = picture
  const home = milestones.find((m) => m.rows.some((r) => r.id === item.id))
  const [chosen, choose] = useState<string | null>(null)
  const cur = milestones.find((m) => m.id === chosen) ?? home ?? milestones.find((m) => m.current) ?? milestones[0]
  const phases = cur?.rows.filter((r) => r.kind === 'phase') ?? []
  const heals = cur?.rows.filter((r) => r.kind === 'heal') ?? []
  const healing = heals.length > 0 && open.side === 'heals'
  const find = healing ? 'Find a heal or a repair' : 'Find a phase'

  // the chosen card is in sight, also when it stands far to the right
  const cards = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const card = cards.current?.querySelector<HTMLElement>('[aria-pressed=true]')
    if (card) cards.current!.scrollLeft = card.offsetLeft - cards.current!.offsetLeft - 120
  }, [cur?.id])

  return (
    <div className="lst">
      <div className="ms" ref={cards}>
        {milestones.map((m) => {
          const own = m.rows.filter((r) => r.kind === 'phase').sort(byNum)
          const done = own.filter((r) => r.state === 'done' && !picture.active.includes(r.id)).length
          return (
            <button key={m.id} aria-pressed={m === cur} onClick={() => {
              choose(m.id)
              set({ more: [] })
            }}>
              <b>{m.num}<i>{done}/{own.length}</i></b>
              {m.name !== null && <span>{m.name}</span>}
              <span className="t5">
                {own.map((r) => {
                  const other = picture.active.includes(r.id) ? picture.items[r.id] : undefined
                  const state = other && standing(other)
                  return <u key={r.id} className={state ? (state.waits ? 'wait' : `act ${state.colour}`) : r.state} />
                })}
              </span>
            </button>
          )
        })}
      </div>
      {heals.length > 0 && (
        <div className="sd" role="group" aria-label="What to list">
          <button aria-pressed={!healing} onClick={() => set({ side: 'phases' })}>Phases<i>{phases.length}</i></button>
          <button aria-pressed={healing} onClick={() => set({ side: 'heals' })}>Heals<i>{heals.length}</i></button>
        </div>
      )}
      <label className="fd">
        <Search className="i" aria-hidden="true" />
        <input placeholder={find} aria-label={find} value={open.search} onChange={(e) => set({ search: e.target.value })} />
      </label>
      {healing
        ? <Heals {...block} rows={heals} silent={picture.silent.github !== undefined} onLoad={onLoad} />
        : <Phases {...block} picture={picture} rows={phases} inside={cur === home} onLoad={onLoad} />}
    </div>
  )
}
