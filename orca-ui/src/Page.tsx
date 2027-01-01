// The page: puts the blocks in order, says what each gets, and keeps what is open, chosen or typed, for each phase while the panel
// lives. The picture belongs to the worker; here it is only held.
import { useEffect, useState, type ReactNode } from 'react'
import type { Sidebar } from '../../orca/src/protocol.ts'
import { accept, type Item, type Time } from '../../orca/src/reader/shape.ts'
import { Happened } from './Happened.tsx'
import { Head, LeadLine } from './Head.tsx'
import type { Host } from './host.ts'
import { List } from './List.tsx'
import { Merge } from './Merge.tsx'
import { Icon, Tip } from './parts.tsx'
import { Phase } from './Phase.tsx'
import { over, span } from './words.ts'

/** What the owner has opened on one item. */
export type Open = {
  price: boolean
  sub: string | null // the num of the subphase shown; null: the one the work is at
  wave: number | null
  agent: string | null // whose last steps show
  goals: boolean
  goal: string | null // whose whole text shows
  severity: boolean // why the pull request is whose it is
  side: 'phases' | 'heals'
  search: string
  heal: string | null // the heal whose row is open
  more: string[] // the lists that show all their rows
}
const CLOSED: Open = { price: false, sub: null, wave: null, agent: null, goals: false, goal: null, severity: false, side: 'phases', search: '', heal: null, more: [] }

/** What every block below the head gets. */
export type Block = {
  sidebar: Sidebar; item: Item; now: Time; open: Open; set(change: Partial<Open>): void; host: Host
  /** Without an agent, the chat of the lead. A click that opens nothing is said by the page. */
  openAgent(agent?: string): void
}

export type Initial = { item?: string; list?: boolean; open?: Partial<Open> }

function useNow(fixed: Time | undefined): Time {
  const [now, set] = useState(() => Math.floor(Date.now() / 1000))
  useEffect(() => {
    const timer = setInterval(() => set(Math.floor(Date.now() / 1000)), 1000)
    return () => clearInterval(timer)
  }, [])
  return fixed ?? now
}

const Without = ({ title, children }: { title: string; children?: ReactNode }) => (
  <div className="p"><div className="none"><b>{title}</b>{children && <p>{children}</p>}</div></div>
)

/** `initial` and `at` are for the preview, which draws a state as it stood; in Orca the page starts closed and the clock runs. */
export function Page({ host, initial, at }: { host: Host; initial?: Initial; at?: Time }) {
  const [sidebar, setSidebar] = useState<Sidebar | null>(null)
  const [chosen, setChosen] = useState<string | null>(initial?.item ?? null)
  const [list, setList] = useState(initial?.list ?? false)
  const [opened, setOpened] = useState<Record<string, Open>>({})
  const [said, setSaid] = useState('')
  const now = useNow(at)

  useEffect(() => host.pictures(setSidebar), [host])
  useEffect(() => host.theme((theme) => document.documentElement.classList.toggle('light', theme === 'light')), [host])
  useEffect(() => {
    if (!said) return
    const timer = setTimeout(() => setSaid(''), 4000)
    return () => clearTimeout(timer)
  }, [said])
  useEffect(() => {
    const escape = (e: KeyboardEvent) => e.key === 'Escape' && setList(false)
    window.addEventListener('keydown', escape)
    return () => window.removeEventListener('keydown', escape)
  }, [])

  if (!sidebar) return <Without title="Reading the workspace…" />
  if (sidebar.none) return <Without title="No Apex project here">The workspace in view has no Apex project.</Without>
  if (!sidebar.picture) return <Without title="Reading the workspace…" />
  const picture = accept(sidebar.picture)
  if (picture === 'newer') return <Without title="Apex is newer than this page">Update the Apex plugin in Orca to see this workspace.</Without>
  if (picture === 'unreadable') return <Without title="Apex sent what this page cannot read" />

  const id = (chosen !== null && picture.items[chosen] ? chosen : null) ?? picture.view ?? picture.active[0]
  const item = id === undefined ? undefined : picture.items[id]
  if (!item) return <Without title="No open phase"><code>apex phase new</code> starts one.</Without>

  const open = opened[item.id] ?? { ...CLOSED, ...initial?.open }
  const stale = sidebar.since !== null
  const refused = () => setSaid('Orca did not open it')
  const openAgent = (agent?: string) =>
    void host.openAgent(item.id, agent).then((answer) => answer.ok || setSaid(answer.message), refused)
  const block: Block = {
    sidebar, item, now, open, host, openAgent,
    set: (change) => setOpened((all) => ({ ...all, [item.id]: { ...(all[item.id] ?? open), ...change } })),
  }
  const load = (next: string) => {
    setList(false)
    setChosen(next)
    if (!picture.items[next]) void host.load(next).then(setSidebar, refused)
  }
  const finished = over(item)

  return (
    <div className="p">
      <Head picture={picture} item={item} stale={stale} list={list} onList={() => setList(!list)} onLoad={load} />
      <main className="sc">
        {list ? <List {...block} onLoad={load} /> : (
          <>
            {stale && (
              <div className="stl">
                <Icon name="off" />
                <b>No news from Apex for {span(now - sidebar.since!)}</b>
                <p>What you see is how it was then. The work itself may still go on.</p>
              </div>
            )}
            <LeadLine item={item} now={now} onOpen={() => openAgent()} />
            {finished && <Merge {...block} />}
            <Phase {...block} />
            {!finished && <Merge {...block} />}
            <Happened {...block} />
          </>
        )}
      </main>
      {said && <div id="toast" role="status">{said}</div>}
      <Tip />
    </div>
  )
}
