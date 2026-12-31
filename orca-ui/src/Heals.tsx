// The history of the heals: one thin line for each heal, one dot for each merged repair, all on the same days.
// referent: the settled page of the sidebar (heals12)
import { useLayoutEffect, useRef, useState } from 'react'
import type { Row, Time } from '../../orca/src/reader/shape.ts'
import type { Block } from './Page.tsx'
import { Icon } from './parts.tsx'
import { mergedCount, money } from './words.ts'

const DAY = 86400
const midnight = (at: Time) => new Date(at * 1000).setHours(0, 0, 0, 0) / 1000
/** A day as the list says it: "12 Jul". */
export const day = (at: Time) => `${new Date(at * 1000).getDate()} ${new Date(at * 1000).toLocaleDateString('en-US', { month: 'short' })}`
export const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`

function Line({ heal, from, to, width }: { heal: Row; from: Time; to: Time; width: number }) {
  const x = (t: Time) => ((t - from) / (to - from)) * width
  const dots = new Map<number, number>() // repairs that would lie on each other are one larger dot, by steps of 6 px
  for (const pr of heal.prs ?? []) {
    const at = Math.round(x(pr.merged_at) / 6)
    dots.set(at, (dots.get(at) ?? 0) + 1)
  }
  const end = heal.closed === null ? width : x(midnight(heal.closed) + DAY - 5400)
  const begin = dots.size ? Math.min(...dots.keys()) * 6 : end
  const last = dots.size ? Math.max(...dots.keys()) * 6 : 0
  return (
    <svg className="hl1" width={width} height="12" viewBox={`0 0 ${width} 12`}>
      <path d={`M0 6H${width}`} stroke="var(--border)" />
      <path d={`M${begin} 6H${Math.max(end, last)}`} stroke="var(--off)" />
      {[...dots].map(([at, n]) => <circle key={at} cx={at * 6} cy="6" r={Math.min(4.6, 1.7 + Math.sqrt(n - 1) * 0.95).toFixed(1)} fill="var(--fix)" />)}
      {heal.closed !== null && <circle cx={end} cy="6" r="2.4" fill="var(--card)" stroke="var(--dim)" strokeWidth="1.3" />}
    </svg>
  )
}

export function Heals({ rows, open, set, host, onLoad }: Block & { rows: Row[]; onLoad(id: string): void }) {
  const box = useRef<HTMLElement>(null)
  const [width, setWidth] = useState(0)
  const find = open.search.toLowerCase()
  const heals = rows
    .filter((h) => `${h.num} ${h.name}`.toLowerCase().includes(find) ||
      h.prs?.some((p) => String(p.number).includes(find.replace('#', '')) || p.title.toLowerCase().includes(find)))
    .sort((a, b) => b.num.localeCompare(a.num, 'en', { numeric: true }))
  const none = !heals.length

  useLayoutEffect(() => {
    if (!box.current) return
    // from the panel's width, not the card's: the dots then stay where they are when a scrollbar comes, and the line shrinks with its row
    const seen = new ResizeObserver(([e]) => setWidth(Math.max(0, e.contentRect.width - 88)))
    seen.observe(box.current.closest('.p')!)
    return () => seen.disconnect()
  }, [none])

  if (none) return <div className="h"><span>No heal with that name</span></div>

  const merged = heals.flatMap((h) => (h.prs ?? []).map((p) => p.merged_at))
  const times = [...merged, ...heals.flatMap((h) => (h.closed === null ? [] : [h.closed]))]
  const from = times.length ? midnight(Math.min(...times)) : 0
  const to = times.length ? midnight(Math.max(...times)) + DAY : DAY
  const running = heals.filter((h) => h.closed === null).length
  const count = mergedCount(heals)

  return (
    <section className="hc" ref={box}>
      <div className="n2">
        {count !== null && <div><b>{count}</b><span>{count === 1 ? 'repair' : 'repairs'} merged</span></div>}
        <div className="of"><b>{heals.length}</b><span>{heals.length === 1 ? 'heal' : 'heals'}, {running ? `${running} open` : 'all closed'}</span></div>
      </div>
      <div className="hx">{times.length > 0 && <><span>{day(from)}</span><span>{day(to - DAY)}</span></>}</div>
      {heals.map((h) => {
        const on = open.heal === h.id
        const more = `heal:${h.id}`
        const prs = [...(h.prs ?? [])].sort((a, b) => b.merged_at - a.merged_at)
        const shown = open.more.includes(more) ? prs : prs.slice(0, 6)
        return (
          <div key={h.id} className={on ? 'hr on' : 'hr'}>
            <button aria-expanded={on} onClick={() => set({ heal: on ? null : h.id, more: open.more.filter((m) => m !== more) })}>
              <span className={`nu ${h.closed === null ? 'live f' : 'done'}`}>{h.num}</span>
              <b>{h.name}</b>
              <span className="d">{prs.length ? plural(prs.length, 'repair') : h.closed === null ? 'open' : 'closed'}</span>
              <Line heal={h} from={from} to={to} width={width} />
            </button>
            {on && (
              <div className="hp">
                {h.pieces > 0 && <button className="hop" onClick={() => onLoad(h.id)}><b>Its {plural(h.pieces, 'piece')}</b><Icon name="go" /></button>}
                {shown.map((p) => <button key={p.url} onClick={() => host.openLink(p.url)}><span>#{p.number}</span><b>{p.title}</b></button>)}
                {h.prs !== null && !prs.length && <p>Its record names no pull request.</p>}
                {prs.length > shown.length && <button className="mo" onClick={() => set({ more: [...open.more, more] })}>{prs.length - shown.length} earlier</button>}
                <div className="hfo"><span>{h.closed === null ? 'open' : `closed ${day(h.closed)}`}</span><span>{h.usd === null ? '' : money(h.usd)}</span></div>
              </div>
            )}
          </div>
        )
      })}
    </section>
  )
}
