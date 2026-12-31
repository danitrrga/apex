// The phase: the two numbers with the counts, the time and the price, the menu of the subphases, and under it the waves and agents of the
// open one.
import { useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import type { Agent, By, Item, Part } from '../../orca/src/reader/shape.ts'
import { Agents, Folded } from './Agents.tsx'
import type { Block } from './Page.tsx'
import { openPart } from './part.ts'
import { Flow, Icon } from './parts.tsx'
import { inBlock, waveMap } from './room.ts'
import { Steps } from './Steps.tsx'
import { FOLD, measured, nowWave, Waves, wavesOf } from './Waves.tsx'
import { COLOR, money, over, partNum, span } from './words.ts'
import './phase.css'

const PRICE: [By, string, string][] = [
  ['plan', 'Planning', 'n'], ['lead', 'Orchestrator', 'o'], ['build', 'Building', 'b'], ['review', 'Reviews', 'r'], ['fix', 'Repairs', 'f'],
]

const agentsOf = (parts: Part[]) => parts.flatMap((p) => p.steps.flatMap((s) => s.agents))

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
  const why = over(item) ? 'all done'
    : item.lead.state === 'stopped' ? 'stopped'
    : item.prs?.some((p) => p.owner_merges) ? 'waits for the merge'
    : item.lead.state === 'idle' ? 'not started' : 'starting'
  return <span>{why}</span>
}

function Numbers({ item, now, open, set }: Pick<Block, 'item' | 'now' | 'open' | 'set'>) {
  const agents = agentsOf(item.parts)
  const { usd, by } = item.cost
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
        <button disabled={usd === null} aria-expanded={usd === null ? undefined : expanded}
          aria-label={usd === null ? undefined : 'Show what the price is made of'} onClick={() => set({ price: !open.price })}>
          {/* a price nobody knows is left out with its place */}
          {usd !== null && <b>{usd ? money(usd) : '$0'}</b>}
          <span>{item.started !== null && span((item.ended ?? now) - item.started)}{usd !== null && <Icon name="chevron" />}</span>
        </button>
      </div>
      {expanded && (
        <div className="pr">
          <div className="bar">{shown.map(([key, , color]) => <u key={key} className={color} style={{ flex: by[key]! }} />)}</div>
          <ul>{shown.map(([key, label, color]) => <li key={key} className={color}>{label}<b>{money(by[key]!)}</b></li>)}</ul>
          <p className="up">
            {by.lead === null ? 'The public list price of the agents.' : 'The public list price, the orchestrator included.'} Gemini’s work is not counted.
          </p>
        </div>
      )}
    </>
  )
}

/** A phase made without runs, of which no price is known either, has nothing to draw. */
export const Phase = (block: Block) =>
  agentsOf(block.item.parts).length || block.item.cost.usd !== null ? <Drawn {...block} /> : null

function Drawn({ sidebar, item, now, open, set, openAgent }: Block) {
  const box = useRef<HTMLElement>(null)
  const [width, setWidth] = useState(inBlock(340))
  useLayoutEffect(() => {
    const seen = new ResizeObserver(([e]) => setWidth(e.contentRect.width))
    seen.observe(box.current!)
    setWidth(box.current!.clientWidth)
    return () => seen.disconnect()
  }, [])

  const several = item.parts.length > 1
  const index = openPart(item, open.sub)
  const part: Part | undefined = item.parts[index]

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
          <Steps item={item} open={index} width={width} onOpen={(i) => set({ sub: partNum(item.parts[i], item), wave: null, agent: null, more: without })}>
            {panel}
          </Steps>
        )
        : <Flow><div className="pan1">{panel(null)}</div></Flow>)}
    </section>
  )
}
