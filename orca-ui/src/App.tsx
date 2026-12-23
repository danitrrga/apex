// The sidebar: a header that says where the phase is (its stage, progress, what runs, what waits, what it cost), four views behind a
// segmented control, and a footer with the keys and how fresh the read is. referent: marshal-factory-v2 apps/web/src/components/shell/
// app-shell.tsx and kit/use-list-keys.ts @641b310a (MIT): the keyboard-first footer and the J/K list cursor; in code of its own.
import { Hammer } from 'lucide-react'
import { useEffect, useState } from 'react'
import { needsYou, running, span, usd, type View } from '../../orca/src/model'
import { ActivityView } from './ActivityView'
import { focusWorker, useNow, useView } from './bridge'
import { Dot, Empty } from './parts'
import { PlanView } from './PlanView'
import { PrsView } from './PrsView'
import { WaveView } from './WaveView'

const TABS = ['wave', 'plan', 'prs', 'activity'] as const
type Tab = (typeof TABS)[number]
const TITLE: Record<Tab, string> = { wave: 'Wave', plan: 'Plan', prs: 'PRs', activity: 'Activity' }

function Header({ v }: { v: View }) {
  const p = v.phase!
  const live = running(v)
  const waits = needsYou(v)
  const progress = Math.round((p.progress ?? 0) * 100)
  return (
    <header className="head">
      <div className="crumbs">
        <span className="project">{v.project}</span>
        <span className="sep">/</span>
        <span className="mono">{p.milestone}</span>
      </div>
      <h1 className="phase" title={p.dir}>{p.name}</h1>
      <div className="bar" role="progressbar" aria-valuenow={progress} aria-valuemin={0} aria-valuemax={100}><i style={{ width: `${progress}%` }} /></div>
      <div className="facts">
        <span className="fact"><Dot tone="working" />{p.stage ?? 'no stage'}{p.part !== null ? ` · part ${p.part}/${p.parts ?? 1}` : ''}</span>
        {live > 0 && <span className="fact">{live} running</span>}
        {waits > 0 && <span className="fact tone-waiting">{waits} need you</span>}
        <span className="grow" />
        <span className="fact mono" title="API list price of the phase so far">{v.costRead ? usd(v.phaseUsd) : ''}</span>
      </div>
    </header>
  )
}

function Counts({ v, tab }: { v: View; tab: Tab }) {
  const n = tab === 'wave' ? running(v) : tab === 'prs' ? (v.prs?.length ?? 0) : 0
  return n ? <span className="tab-count">{n}</span> : null
}

export type { Tab }

/** `initialTab` is for the preview (../preview), which shows each view; in Orca the sidebar opens on the wave. */
export function App({ initialTab = 'wave' }: { initialTab?: Tab }) {
  const { view: v, loaded } = useView()
  const now = useNow()
  const [tab, setTab] = useState<Tab>(initialTab)
  const [cursor, setCursor] = useState(-1)

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLTextAreaElement || e.target instanceof HTMLInputElement || e.metaKey || e.ctrlKey || e.altKey) return
      const i = TABS.indexOf(tab)
      if (/^[1-4]$/.test(e.key)) setTab(TABS[Number(e.key) - 1])
      else if (e.key === 'h') setTab(TABS[(i + TABS.length - 1) % TABS.length])
      else if (e.key === 'l') setTab(TABS[(i + 1) % TABS.length])
      else if (tab === 'wave' && v?.run && (e.key === 'j' || e.key === 'k')) {
        const n = v.run.workers.length
        ;(document.activeElement as HTMLElement | null)?.blur() // Enter is for the worker now, not for a tab pressed before
        setCursor((c) => (n ? (e.key === 'j' ? Math.min(n - 1, c + 1) : Math.max(0, c - 1)) : -1))
      } else if (tab === 'wave' && e.key === 'Enter' && !(e.target instanceof HTMLButtonElement) && v?.run && cursor >= 0) {
        const order = [...v.run.workers.filter((w) => w.state !== 'done' && w.state !== 'failed'), ...v.run.workers.filter((w) => w.state === 'done' || w.state === 'failed')]
        const w = order[cursor]
        if (w?.canOpen) void focusWorker(w.unit)
      } else return
      e.preventDefault()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [tab, v, cursor])

  if (!loaded) return <div className="app"><Empty title="Reading the workspace…" /></div>
  if (!v || !v.project) {
    return <div className="app"><Empty icon={<Hammer size={18} />} title="No apex project here">The workspace in view is not an apex project, or apex could not be run in it.</Empty></div>
  }
  if (!v.phase) {
    return (
      <div className="app">
        <Empty icon={<Hammer size={18} />} title={v.candidates.length ? 'No phase for this workspace' : 'No open phase'}>
          {v.candidates.length ? (
            <>
              <p>The main checkout of <strong>{v.project}</strong> has {v.candidates.length} open phases. Open a phase's worktree to follow it here.</p>
              <ul className="candidates">{v.candidates.map((c) => <li key={c} className="mono">{c}</li>)}</ul>
            </>
          ) : <p><code>apex phase new</code> starts one.</p>}
        </Empty>
      </div>
    )
  }
  return (
    <div className="app">
      <Header v={v} />
      <nav className="tabs" role="tablist">
        {TABS.map((t) => (
          <button key={t} role="tab" aria-selected={tab === t} className={tab === t ? 'on' : ''} onClick={() => setTab(t)}>
            {TITLE[t]}<Counts v={v} tab={t} />
          </button>
        ))}
      </nav>
      <main className="body">
        {tab === 'wave' && <WaveView v={v} now={now} cursor={cursor} />}
        {tab === 'plan' && <PlanView v={v} />}
        {tab === 'prs' && <PrsView v={v} />}
        {tab === 'activity' && <ActivityView v={v} now={now} />}
      </main>
      <footer className="foot">
        <span className="key">1–4</span><span>view</span>
        {tab === 'wave' && <><span className="key">J</span><span className="key">K</span><span>move</span><span className="key">↵</span><span>open</span></>}
        <span className="grow" />
        <Dot tone="done" pulse /><span>Live · {span((now - v.updatedAt) / 1000)}</span>
      </footer>
    </div>
  )
}
