// The phase's open pull requests and the review gate, each with the owner's actions. referent: marshal-factory-v2
// apps/web/src/components/inbox/* and app/(dashboard)/jobs/[id]/controls.tsx @641b310a (MIT): one card, its one sentence of state, its
// actions at the foot, a destructive one confirmed by a second press; in code of its own.
import { ExternalLink, GitPullRequest, RefreshCw, ShieldCheck } from 'lucide-react'
import { useEffect, useState } from 'react'
import type { PanelPr, View } from '../../orca/src/model'
import { openUrl, prAction, refreshNow } from './bridge'
import { Empty, Pill, Section, type Tone } from './parts'

const SEVERITY: Record<string, Tone> = { low: 'done', medium: 'working', high: 'waiting', critical: 'failed' }

function gateTone(pr: PanelPr): Tone {
  const s = pr.gate?.state
  return s === 'success' ? 'done' : s === 'failure' || s === 'error' ? 'failed' : pr.owner ? 'waiting' : 'idle'
}

/** apex's sentences mark names with backticks: drawn as code. */
function ticks(text: string) {
  return text.split('`').map((part, i) => (i % 2 ? <code key={i}>{part}</code> : part))
}

function Card({ pr }: { pr: PanelPr }) {
  const [busy, setBusy] = useState<string | null>(null)
  const [note, setNote] = useState<{ ok: boolean; text: string } | null>(null)
  const [confirm, setConfirm] = useState(false)
  // The second press confirms what the first one showed: a push, or another way to merge, asks again.
  useEffect(() => setConfirm(false), [pr.head, pr.merge_needs_admin, pr.can_merge])
  const run = async (kind: 'arm' | 'recheck' | 'merge') => {
    setBusy(kind)
    setNote(null)
    try {
      const r = await prAction(kind, pr.number, pr.head ?? '', kind === 'merge' && Boolean(pr.merge_needs_admin))
      setNote({ ok: r.ok, text: r.message })
    } catch (e) {
      setNote({ ok: false, text: e instanceof Error ? e.message : String(e) })
    } finally {
      setBusy(null)
      setConfirm(false)
    }
  }
  if (pr.error) {
    return <article className="pr"><header className="pr-head"><span className="mono">#{pr.number}</span><span className="pr-title">{pr.title}</span></header><p className="note bad">{pr.error}</p></article>
  }
  const c = pr.checks
  return (
    <article className={`pr${pr.owner ? ' needs-you' : ''}`}>
      <header className="pr-head">
        <GitPullRequest size={14} className="tone-violet" />
        <span className="mono num">#{pr.number}</span>
        <span className="pr-title" title={pr.title ?? ''}>{pr.title}</span>
      </header>
      <div className="chips">
        {pr.severity && <Pill tone={SEVERITY[pr.severity] ?? 'idle'}>{pr.severity}</Pill>}
        <Pill tone={gateTone(pr)} title={pr.gate?.text ?? 'The Review gate has not posted on this head'}>gate {pr.gate?.state ?? 'not posted'}</Pill>
        {c && <Pill tone={c.failed.length ? 'failed' : c.pending.length || !c.total ? 'idle' : 'done'}>checks {c.passed}/{c.total}</Pill>}
        {pr.armed && <Pill tone="working">armed</Pill>}
      </div>
      <p className="pr-action"><strong>{ticks(pr.action ?? '')}</strong> {ticks(pr.why ?? '')}</p>
      <footer className="pr-foot">
        {pr.url && <button className="btn ghost" onClick={() => openUrl(pr.url!)}><ExternalLink size={12} />Open</button>}
        <button className="btn ghost" disabled={busy !== null} onClick={() => void run('recheck')}><RefreshCw size={12} className={busy === 'recheck' ? 'spin' : ''} />Re-check</button>
        <span className="grow" />
        {pr.can_arm && <button className="btn" disabled={busy !== null} onClick={() => void run('arm')}><ShieldCheck size={12} />Arm</button>}
        {pr.can_merge && (confirm
          ? <button className="btn primary" disabled={busy !== null} onClick={() => void run('merge')}>{busy === 'merge' ? 'Merging…' : pr.merge_needs_admin ? 'Confirm merge (admin)' : 'Confirm merge'}</button>
          : <button className="btn primary" disabled={busy !== null} onClick={() => setConfirm(true)}>Merge</button>)}
      </footer>
      {note && <p className={`note ${note.ok ? 'good' : 'bad'}`}>{note.text}</p>}
    </article>
  )
}

export function PrsView({ v }: { v: View }) {
  const [refreshing, setRefreshing] = useState(false)
  const again = (
    <button className="icon-btn" title="Read the PRs again" disabled={refreshing}
      onClick={() => { setRefreshing(true); void refreshNow().finally(() => setRefreshing(false)) }}>
      <RefreshCw size={12} className={refreshing ? 'spin' : ''} />
    </button>
  )
  if (v.prs === null) {
    return v.prsError ? <Empty title="Pull requests cannot be read here">{v.prsError}</Empty>
      : <Empty title="Reading the pull requests…">The first read asks GitHub; it takes a few seconds.</Empty>
  }
  const mine = [...v.prs].sort((a, b) => Number(Boolean(b.owner)) - Number(Boolean(a.owner)) || a.number - b.number)
  return (
    <Section title="Open pull requests" count={mine.length} right={again}>
      {mine.length ? mine.map((pr) => <Card key={pr.number} pr={pr} />)
        : <p className="quiet">No open pull request on <span className="mono">{v.phase?.branch}</span> or its parts.</p>}
    </Section>
  )
}
