// The pieces that more than one block draws: the tile of an agent, its mark and model, the tab that runs into its panel, the ticks, the
// moving sign and the small text on pointing. The look and its values are those of the settled page of the sidebar.
import {
  ArrowUpRight, BadgeCheck, ChevronDown, Eye, GitMerge, Hammer, ListChecks, MessageCircle, Shield, Unplug, Waypoints, Wrench,
} from 'lucide-react'
import { useEffect, useLayoutEffect, useRef, useState, type CSSProperties, type ReactNode } from 'react'
import type { Agent, Item, Part, Time } from '../../orca/src/reader/shape.ts'
import { agentName, COLOR, KIND, money, span, STATE } from './words.ts'

const ICONS = {
  build: Hammer, review: Eye, security: Shield, check: BadgeCheck, fix: Wrench, lead: Waypoints,
  plan: ListChecks, talk: MessageCircle, merge: GitMerge, go: ArrowUpRight, chevron: ChevronDown, off: Unplug,
}
export type IconName = keyof typeof ICONS

export function Icon({ name }: { name: IconName }) {
  const Drawn = ICONS[name]
  return <Drawn className="i" aria-hidden="true" />
}

const MARKS = { claude: '<path d="m4.7144 15.9555 4.7174-2.6471.079-.2307-.079-.1275h-.2307l-.7893-.0486-2.6956-.0729-2.3375-.0971-2.2646-.1214-.5707-.1215-.5343-.7042.0546-.3522.4797-.3218.686.0608 1.5179.1032 2.2767.1578 1.6514.0972 2.4468.255h.3886l.0546-.1579-.1336-.0971-.1032-.0972L6.973 9.8356l-2.55-1.6879-1.3356-.9714-.7225-.4918-.3643-.4614-.1578-1.0078.6557-.7225.8803.0607.2246.0607.8925.686 1.9064 1.4754 2.4893 1.8336.3643.3035.1457-.1032.0182-.0728-.164-.2733-1.3539-2.4467-1.445-2.4893-.6435-1.032-.17-.6194c-.0607-.255-.1032-.4674-.1032-.7285L6.287.1335 6.6997 0l.9957.1336.419.3642.6192 1.4147 1.0018 2.2282 1.5543 3.0296.4553.8985.2429.8318.091.255h.1579v-.1457l.1275-1.706.2368-2.0947.2307-2.6957.0789-.7589.3764-.9107.7468-.4918.5828.2793.4797.686-.0668.4433-.2853 1.8517-.5586 2.9021-.3643 1.9429h.2125l.2429-.2429.9835-1.3053 1.6514-2.0643.7286-.8196.85-.9046.5464-.4311h1.0321l.759 1.1293-.34 1.1657-1.0625 1.3478-.8804 1.1414-1.2628 1.7-.7893 1.36.0729.1093.1882-.0183 2.8535-.607 1.5421-.2794 1.8396-.3157.8318.3886.091.3946-.3278.8075-1.967.4857-2.3072.4614-3.4364.8136-.0425.0304.0486.0607 1.5482.1457.6618.0364h1.621l3.0175.2247.7892.522.4736.6376-.079.4857-1.2142.6193-1.6393-.3886-3.825-.9107-1.3113-.3279h-.1822v.1093l1.0929 1.0686 2.0035 1.8092 2.5075 2.3314.1275.5768-.3218.4554-.34-.0486-2.2039-1.6575-.85-.7468-1.9246-1.621h-.1275v.17l.4432.6496 2.3436 3.5214.1214 1.0807-.17.3521-.6071.2125-.6679-.1214-1.3721-1.9246L14.38 17.959l-1.1414-1.9428-.1397.079-.674 7.2552-.3156.3703-.7286.2793-.6071-.4614-.3218-.7468.3218-1.4753.3886-1.9246.3157-1.53.2853-1.9004.17-.6314-.0121-.0425-.1397.0182-1.4328 1.9672-2.1796 2.9446-1.7243 1.8456-.4128.164-.7164-.3704.0667-.6618.4008-.5889 2.386-3.0357 1.4389-1.882.929-1.0868-.0062-.1579h-.0546l-6.3385 4.1164-1.1293.1457-.4857-.4554.0608-.7467.2307-.2429 1.9064-1.3114Z"/>', gemini: '<path d="M11.04 19.32Q12 21.51 12 24q0-2.49.93-4.68.96-2.19 2.58-3.81t3.81-2.55Q21.51 12 24 12q-2.49 0-4.68-.93a12.3 12.3 0 0 1-3.81-2.58 12.3 12.3 0 0 1-2.58-3.81Q12 2.49 12 0q0 2.49-.96 4.68-.93 2.19-2.55 3.81a12.3 12.3 0 0 1-3.81 2.58Q2.49 12 0 12q2.49 0 4.68.96 2.19.93 3.81 2.55t2.55 3.81"/>' }

export function Badge({ model }: { model: string | null }) {
  if (!model) return null
  const maker = /gemini/i.test(model) ? 'gemini' : 'claude'
  return <span className="bd"><svg className={`mk ${maker[0]}`} viewBox="0 0 24 24" aria-hidden="true" dangerouslySetInnerHTML={{ __html: MARKS[maker] }} /></span>
}

/** The small mark of a state: a yellow dot for waiting, a red diamond for failed. */
export const Mark = ({ kind }: { kind: 'wait' | 'bad' }) => <i className={kind === 'bad' ? 'mk1 x' : 'mk1'} />

type TileProps = { role: Agent['role'] | 'lead'; state: Agent['state'] | ''; size?: number; model?: string | null; id?: string; tip?: string }

export function Tile({ role, state, size, model, id, tip }: TileProps) {
  return (
    <span className={`tl ${COLOR[role]} ${state}`} style={size ? ({ '--s': `${size}px` } as CSSProperties) : undefined} data-id={id} data-tip={tip}>
      <Icon name={role} />
      <Badge model={model ?? null} />
    </span>
  )
}

const PATTERNS: Record<Agent['state'], string[]> = {
  working: ['0010000100111110010000100', '1000101010001000101010001', '0111010001100011000101110', '0000001110011100111000000'],
  done: ['0000000001100100110000100'],
  asking: ['0111000001001100000000100'],
  failed: ['1000101010001000101010001'],
  todo: ['0000000000001000000000000'],
  stopped: ['0000000000011100000000000'],
}

/** Five by five dots. It moves only for an agent at work, and the style sheet holds it still where the system asks for less motion. */
export function Glyph({ state, seed = '' }: { state: Agent['state']; seed?: string }) {
  const patterns = PATTERNS[state]
  const dots = patterns[(seed.charCodeAt(seed.length - 1) || 0) % patterns.length]
  return (
    <svg className="gl" viewBox="0 0 24 24" aria-hidden="true">
      {[...dots].map((on, i) => (
        <rect key={i} className={on === '1' ? 'a' : ''} style={{ '--n': (i % 5) + Math.floor(i / 5) } as CSSProperties}
          x={(i % 5) * 5} y={Math.floor(i / 5) * 5} width="3.6" height="3.6" rx="1" />
      ))}
    </svg>
  )
}

/** How long an agent at work has given no sign, once that is 15 minutes; else null. */
export function quietFor(agent: Agent, now: Time): number | null {
  const last = agent.beats?.at(-1)
  return agent.state === 'working' && last !== undefined && now - last > 900 ? now - last : null
}

const SIGN: Record<Agent['state'], string> = { working: 'Working', done: 'Done', failed: 'Failed', todo: 'Next', asking: 'Waits', stopped: 'Stopped' }

export function Sign({ agent, now }: { agent: Agent; now: Time }) {
  const silent = quietFor(agent, now) !== null
  return (
    <span className={`sg ${agent.state} ${silent ? 'still' : ''} ${COLOR[agent.role]}`}>
      <Glyph state={agent.state} seed={agent.id} />{silent ? 'Silent' : SIGN[agent.state]}
    </span>
  )
}

/** The last five minutes in 44 ticks; each lit one is a moment it did something. */
export function Ticks({ beats, now }: { beats: Time[]; now: Time }) {
  const lit = new Set(beats.map((t) => 43 - Math.floor((now - t) / (300 / 44))))
  return (
    <span className="tk" data-tip={'Its last five minutes\nEach lit tick is a moment it did something'}>
      {Array.from({ length: 44 }, (_, i) => <u key={i} className={lit.has(i) ? 'on' : ''} />)}
    </span>
  )
}

/** The small text of an agent: title, kind and model, state with its times, result, price, and what it waits for. */
export function tipOf(agent: Agent, part: Part, item: Item, now: Time): string {
  const agents = item.parts.flatMap((p) => p.steps.flatMap((s) => s.agents.map((a) => ({ a, p }))))
  const since = agent.state === 'asking' ? agent.asked : agent.state === 'failed' || agent.state === 'stopped' ? agent.ended : null
  // beside the word of a state, a time says how long that state has lasted; without a word, how long the agent has worked
  const until = since !== null ? now : agent.state === 'done' ? agent.ended : now
  const from = since ?? agent.started
  const took = from !== null && until !== null ? span(until - from) : ''
  const worked = since !== null && agent.started !== null ? `worked ${span(since - agent.started)}` : ''
  const result = agent.result && Object.entries(agent.result).map(([word, n]) => `${n} ${n === 1 ? word.slice(0, -1) : word}`).join(', ')
  const needs = agent.state === 'todo' && agent.needs.length
    ? `waits for ${agent.needs.flatMap((id) => agents.filter((x) => x.a.id === id).map((x) => agentName(x.a, x.p))).join(', ')}` : ''
  return [
    agentName(agent, part),
    [KIND[agent.role], agent.model].filter(Boolean).join(' · '),
    [STATE[agent.state] + (since !== null ? ' for' : ''), took, worked, result, agent.usd !== null ? money(agent.usd) : ''].filter(Boolean).join('   '),
    needs,
  ].filter(Boolean).join('\n')
}

/** One small text for the whole page: whatever carries `data-tip` says it, and the agent pointed at is marked wherever it stands. */
export function Tip() {
  const box = useRef<HTMLDivElement>(null)
  const [tip, set] = useState<{ text: string; x: number; y: number } | null>(null)
  useEffect(() => {
    const move = (e: MouseEvent) => {
      const at = e.target as Element
      const agent = at.closest?.('[data-id]')?.getAttribute('data-id')
      for (const el of document.querySelectorAll('.hl')) el.classList.remove('hl')
      if (agent) for (const el of document.querySelectorAll(`.tl[data-id="${CSS.escape(agent)}"], .tk1[data-id="${CSS.escape(agent)}"]`)) el.classList.add('hl')
      const text = at.closest?.('[data-tip]')?.getAttribute('data-tip')
      set(text ? { text, x: e.clientX, y: e.clientY } : null)
    }
    document.addEventListener('mousemove', move)
    return () => document.removeEventListener('mousemove', move)
  }, [])
  useLayoutEffect(() => {
    const el = box.current
    if (!el || !tip) return
    const { width, height } = el.getBoundingClientRect()
    el.style.left = `${Math.min(innerWidth - width - 8, tip.x + 12)}px`
    el.style.top = `${tip.y + 16 + height > innerHeight ? tip.y - height - 10 : tip.y + 16}px`
  }, [tip])
  return tip && <div id="tip" role="tooltip" ref={box}>{tip.text}</div>
}

/**
 * A tab that runs into its panel: the child that carries `data-tab` and the one that carries `data-pan` are joined by one drawn shape.
 * Where the tab stands at an end of the panel, the panel loses that corner. `flat` is the variant of a block laid low.
 */
export function Flow({ flat, children }: { flat?: boolean; children: ReactNode }) {
  const box = useRef<HTMLDivElement>(null)
  const shape = useRef<SVGSVGElement>(null)
  const [width, setWidth] = useState(0)
  useEffect(() => {
    const seen = new ResizeObserver(([e]) => setWidth(e.contentRect.width))
    seen.observe(box.current!)
    return () => seen.disconnect()
  }, [])
  useLayoutEffect(() => {
    const f = box.current!
    const g = shape.current!
    const own = (selector: string) => [...f.querySelectorAll<HTMLElement>(selector)].find((x) => x.closest('.flow') === f)
    const tab = own('[data-tab]')
    const pan = own('[data-pan]')
    if (!tab || !pan) {
      g.innerHTML = ''
      g.setAttribute('width', '0')
      g.setAttribute('height', '0')
      return
    }
    const [F, a, b] = [f, tab, pan].map((el) => el.getBoundingClientRect())
    const [l, r, y, h, L, R] = [a.left - F.left, a.right - F.left, a.top - F.top, b.top - F.top + 1, b.left - F.left, b.right - F.left]
    const c = flat ? 8 : 9
    const q = Math.min(9, (h - y) / 2)
    const left = l - L < c + 9
    const right = R - r < c + 9
    pan.classList.toggle('sl', left)
    pan.classList.toggle('sr', right)
    const x0 = left ? L : l
    const x1 = right ? R : r
    g.setAttribute('width', String(F.width))
    g.setAttribute('height', String(h))
    g.innerHTML = `<path d="${left ? `M${L} ${h}` : `M${l - q} ${h}Q${l} ${h} ${l} ${h - q}`}V${y + c}Q${x0} ${y} ${x0 + c} ${y}H${x1 - c}Q${x1} ${y} ${x1} ${y + c}V${right ? h : h - q}${right ? '' : `Q${r} ${h} ${r + q} ${h}`}Z"/>`
  }, [children, width, flat])
  return (
    <div className={`flow ${flat ? 'f2' : 'f1'}`} ref={box}>
      {children}
      <svg className="tabs2" ref={shape} />
    </div>
  )
}
