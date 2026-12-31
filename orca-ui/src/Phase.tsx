// The phase: the two numbers with the counts, the time and the price, the menu of the subphases, and under it the waves and agents of the
// open one.
import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import type { Agent, By, Item, Part } from '../../orca/src/reader/shape.ts'
import { Agents, Folded } from './Agents.tsx'
import type { Block } from './Page.tsx'
import { Flow, Icon } from './parts.tsx'
import { inBlock, waveMap } from './room.ts'
import { Steps } from './Steps.tsx'
import { FOLD, measured, nowWave, Waves, wavesOf } from './Waves.tsx'
import { COLOR, money, span } from './words.ts'
import './phase.css'

const PRICE: [By, string, string][] = [
  ['plan', 'Planning', 'n'], ['lead', 'Orchestrator', 'o'], ['build', 'Building', 'b'], ['review', 'Reviews', 'r'], ['fix', 'Repairs', 'f'],
]

const agentsOf = (parts: Part[]) => parts.flatMap((p) => p.steps.flatMap((s) => s.agents))

/** The subphase the work is at: one that asks, else the one the lead is at, has trouble or work in, or has a pull request of the owner's. */
function atPart(item: Item): number {
  const holds = (state: Agent['state']) => (p: Part) => agentsOf([p]).some((a) => a.state === state)
  const theirs = item.prs?.find((p) => p.owner_merges)
  const tries = [
    holds('asking'), (p: Part) => p.num !== null && p.num === item.lead.doing?.part, holds('failed'), holds('working'),
    (p: Part) => theirs !== undefined && p.num === theirs.part, (p: Part) => p.state !== 'done',
  ]
  for (const fits of tries) {
    const at = item.parts.findIndex(fits)
    if (at >= 0) return at
  }
  return item.parts.length - 1
}

/** The counts beside the number done; with nobody at work, waiting or failed, a word for why. */
function counts(item: Item, agents: Agent[]) {
  const of = (state: Agent['state']) => agents.filter((a) => a.state === state)
  const working = of('working')
  const color = working.length ? COLOR[working[0].role] : 'b'
  const lines = [[working.length, 'working', color === 'o' ? 'b' : color], [of('asking').length, 'waiting', 'w1'], [of('failed').length, 'failed', 'x1']]
    .filter(([n]) => n)
  if (lines.length) {
    return lines.map(([n, word, tone]) => <span key={word} className={String(tone)} data-tip={`${n} ${word}`}><i />{n}<em>{word}</em></span>)
  }
  const why = item.stage === 'closed' ? 'all done'
    : item.lead.state === 'stopped' ? 'stopped'
    : item.prs?.some((p) => p.owner_merges) ? 'waits for the merge'
    : item.lead.state === 'idle' ? 'not started' : 'starting'
  return <span>{why}</span>
}

function Numbers({ item, now, open, set }: Pick<Block, 'item' | 'now' | 'open' | 'set'>) {
  const agents = agentsOf(item.parts)
  const { usd, by } = item.cost
  const ran = agents.some((a) => a.state !== 'todo')
  const shown = PRICE.filter(([key]) => by[key])
  const expanded = open.price && usd !== null
  return (
    <>
      <div className="n2">
        {agents.length > 0 && (
          <div>
            <b>{agents.filter((a) => a.state === 'done').length}<i>/{agents.length}</i></b>
            <span className="ct">{counts(item, agents)}</span>
          </div>
        )}
        <button aria-expanded={expanded} aria-label="Show what the price is made of" onClick={() => set({ price: !open.price })}>
          {/* nothing has run, so nothing has cost anything; else an unknown price stays unknown */}
          <b>{usd === null && !ran ? '$0' : money(usd)}</b>
          <span>{item.started !== null && span((item.ended ?? now) - item.started)}<Icon name="chevron" /></span>
        </button>
      </div>
      {expanded && (
        <div className="pr">
          <div className="bar">{shown.map(([key, , color]) => <u key={key} className={color} style={{ flex: by[key]! }} />)}</div>
          <ul>{shown.map(([key, label, color]) => <li key={key} className={color}>{label}<b>{money(by[key])}</b></li>)}</ul>
          <p className="up">
            {by.lead === null ? 'The public list price of the agents.' : 'The public list price, the orchestrator included.'} Gemini’s work is not counted.
          </p>
        </div>
      )}
    </>
  )
}

export function Phase({ sidebar, item, now, open, set, host }: Block) {
  const box = useRef<HTMLElement>(null)
  const [width, setWidth] = useState(inBlock(340))
  const [said, setSaid] = useState('')
  useLayoutEffect(() => {
    const seen = new ResizeObserver(([e]) => setWidth(e.contentRect.width))
    seen.observe(box.current!)
    setWidth(box.current!.clientWidth)
    return () => seen.disconnect()
  }, [])
  useEffect(() => {
    if (!said) return
    const timer = setTimeout(() => setSaid(''), 4000)
    return () => clearTimeout(timer)
  }, [said])

  const several = item.parts.length > 1
  const at = open.sub === null ? -1 : item.parts.findIndex((p) => p.num === open.sub)
  const index = at >= 0 ? at : atPart(item)
  const part: Part | undefined = item.parts[index]

  const openAgent = (agent: string) => void host.openAgent(item.id, agent).then((answer) => answer.ok || setSaid(answer.message))
  const more = (key: string) => set({ more: [...open.more, key] })
  const without = open.more.filter((k) => k !== 'agents' && k !== 'earlier')

  let panel: ((name: ReactNode) => ReactNode) | null = null
  if (part) {
    const waves = wavesOf(item, part)
    const items = waveMap(measured(waves), width).items
    const chosen = open.wave ?? nowWave(waves)
    // a chosen wave or fold that the picture no longer has falls back to the one at work
    const fold = items.find((i) => 'fold' in i && FOLD[i.fold] === chosen)
    const wave = fold || (chosen >= 0 && waves[chosen] && !waves[chosen].node) ? chosen : nowWave(waves)
    const openWave = (next: number) => set({ wave: next, agent: null, more: without })
    panel = (name) => (
      <Flow flat>
        {name}
        <Waves waves={waves} width={width} open={wave} item={item} part={part} now={now} onOpen={openWave} />
        {(fold || wave >= 0) && (
          <div className="pan2" data-pan="1">
            {fold && 'fold' in fold
              ? <Folded waves={waves} folded={fold.waves} full={open.more.includes('earlier')} onFull={() => more('earlier')} onOpen={openWave} />
              : <Agents agents={waves[wave].agents} part={part} live={sidebar.live[item.id] ?? {}} now={now} opened={open.agent}
                  full={open.more.includes('agents')} onFull={() => more('agents')} onToggle={(agent) => set({ agent })} onOpen={openAgent} />}
          </div>
        )}
      </Flow>
    )
  }

  return (
    <section className={`c1 vD ${several ? '' : 'solo'}`} ref={box}>
      <Numbers item={item} now={now} open={open} set={set} />
      {panel && (several
        ? (
          <Steps item={item} open={index} width={width} onOpen={(i) => set({ sub: item.parts[i].num, wave: null, agent: null, more: without })}>
            {panel}
          </Steps>
        )
        : <Flow><div className="pan1">{panel(null)}</div></Flow>)}
      {said && <div id="toast" role="status">{said}</div>}
    </section>
  )
}
