// The sidebar outside Orca: `npm run preview` builds it into dist/. It draws the cases of dist/settled.js when `from-settled.mjs --out` wrote
// it, else the invented ones of cases.json.
//   preview.html?state=<id>&width=340&theme=dark|light   one state
//   preview.html?look=all&theme=dark|light              every state at 280, 340 and 520 px, and a list of what does not fit
import { useEffect, useMemo, useState } from 'react'
import { createRoot } from 'react-dom/client'
import type { Sidebar } from '../../orca/src/protocol.ts'
import { SCHEMA, type Item, type Milestone, type Row } from '../../orca/src/reader/shape.ts'
import type { Host } from '../src/host.ts'
import { Page, type Initial } from '../src/Page.tsx'
import '../src/styles.css'
import cases from './cases.json'

type Case = { id: string; label: string; key: string; at: number; light: boolean; since: number | null; active: string[]; list: boolean; open: Initial['open'] }
type Cases = { agentKeys: string[]; milestones: Milestone[]; heals: Row[]; items: Record<string, any>; live: Record<string, any>; states: Case[] }

const data = ((globalThis as { SETTLED?: unknown }).SETTLED ?? cases) as Cases
const params = new URLSearchParams(location.search)

function itemOf(key: string): Item {
  const item = data.items[key]
  const agent = (row: unknown[]) => Object.fromEntries(data.agentKeys.map((name, i) => [name, row[i]]))
  return { ...item, parts: item.parts.map((p: any) => ({ ...p, steps: p.steps.map((s: any) => ({ ...s, agents: s.agents.map(agent) })) })) }
}

function sidebarOf(c: Case): Sidebar {
  const items = c.active.map(itemOf)
  const shown = items.find((i) => i.id === data.items[c.key].id)!
  const milestones = data.milestones.map((m) => {
    const missing = items.filter((i) => i.id.startsWith(`${m.id}/`) && !m.rows.some((r) => r.id === i.id))
    const added: Row[] = missing.map(({ id, project, kind, num, name }) =>
      ({ id, project, kind, num, name, state: 'active', closed: null, usd: null, pieces: 0, prs: null }))
    const current = shown.id.startsWith(`${m.id}/`)
    return { ...m, current, rows: [...m.rows, ...added, ...(current ? data.heals : [])] }
  })
  return {
    none: false, since: c.since, live: Object.fromEntries(c.active.map((key) => [data.items[key].id, data.live[key]])),
    picture: {
      schema: SCHEMA, at: c.at, projects: [{ id: 'sample', name: 'sample' }], view: shown.id, active: items.map((i) => i.id),
      milestones, items: Object.fromEntries(items.map((i) => [i.id, i])), silent: {},
    },
  }
}

function Drawn({ c, theme }: { c: Case; theme: string }) {
  const host = useMemo<Host>(() => {
    const sidebar = sidebarOf(c)
    const open = async () => ({ ok: false, message: 'Orca would go there' })
    return {
      pictures: (take) => (take(sidebar), () => {}),
      load: async () => sidebar, refresh: async () => sidebar, openAgent: open, openReport: open,
      openLink: () => {},
      theme: (take) => (take(theme === 'light' ? 'light' : 'dark'), () => {}),
    }
  }, [c, theme])
  return <Page host={host} at={c.at} initial={{ list: c.list, open: c.open }} />
}

/**
 * What leaves its block, touches its neighbour, or is a tab that does not sit on its panel. Seen failing with the orchestrator's line made
 * 600 px wide: `waits@280: leaves: button.oc o wait "Orchestrator07.2 asks3m"`.
 */
function faults(root: Element): string[] {
  const out: string[] = []
  const name = (el: Element) => `${el.tagName.toLowerCase()}.${el.getAttribute('class') ?? ''} "${el.textContent?.slice(0, 30)}"`
  const rect = (el: Element) => el.getBoundingClientRect()
  const page = rect(root)
  const cut = (el: Element) => {
    for (let up = el.parentElement; up && up !== root; up = up.parentElement) {
      const style = getComputedStyle(up)
      if (style.overflowX !== 'visible' && !up.classList.contains('sc')) return true
    }
    return false
  }
  for (const el of root.querySelectorAll('*')) {
    if (el.closest('svg') && el.tagName !== 'svg') continue
    const r = rect(el)
    if (r.width && !cut(el) && (r.left < page.left - 0.5 || r.right > page.right + 0.5)) out.push(`leaves: ${name(el)}`)
    const next = el.nextElementSibling
    if (!next || el.closest('.tl, svg, .dial')) continue
    if (![el, next].every((x) => ['static', 'relative'].includes(getComputedStyle(x).position) && rect(x).width)) continue
    const n = rect(next)
    if (Math.min(r.right, n.right) - Math.max(r.left, n.left) > 0.5 && Math.min(r.bottom, n.bottom) - Math.max(r.top, n.top) > 0.5)
      out.push(`touches: ${name(el)} and ${name(next)}`)
  }
  for (const flow of root.querySelectorAll('.flow')) {
    const own = (selector: string) => [...flow.querySelectorAll(selector)].find((x) => x.closest('.flow') === flow)
    const tab = own('[data-tab]')
    const pan = own('[data-pan]')
    if (!tab || !pan) continue
    const [a, b] = [rect(tab), rect(pan)]
    if (a.bottom > b.top + 1 || a.left < b.left - 0.5 || a.right > b.right + 0.5) out.push(`tab off its panel: ${name(tab)}`)
  }
  return out
}

function All({ theme }: { theme: string }) {
  const [found, setFound] = useState<string[] | null>(null)
  useEffect(() => {
    void document.fonts.ready.then(() => setTimeout(() => {
      const drawn = [...document.querySelectorAll<HTMLElement>('[data-case]')]
      // a look at nothing is a fault
      setFound(drawn.length === 0 ? ['nothing was drawn'] : drawn.flatMap((box) => faults(box.firstElementChild!).map((f) => `${box.dataset.case}: ${f}`)))
    }, 200))
  }, [])
  return (
    <>
      <pre id="faults">{found === null ? 'looking…' : `${data.states.length} states at 3 widths, ${found.length} faults\n${found.join('\n')}`}</pre>
      {data.states.map((c) => (
        <div key={c.id} style={{ display: 'flex', gap: 16, alignItems: 'start', marginBottom: 16 }}>
          {[280, 340, 520].map((w) => (
            <div key={w} data-case={`${c.id}@${w}`} style={{ width: w, height: 900, flex: 'none' }}><Drawn c={c} theme={theme} /></div>
          ))}
        </div>
      ))}
    </>
  )
}

const wanted = data.states.find((c) => c.id === params.get('state')) ?? data.states[0]
const theme = params.get('theme') ?? (wanted.light ? 'light' : 'dark')
document.documentElement.className = theme
const width = params.get('width')
createRoot(document.getElementById('root')!).render(params.get('look') === 'all'
  ? <All theme={theme} />
  : <div style={{ width: width ? `${width}px` : undefined }}><Drawn c={wanted} theme={theme} /></div>)
