// The panel's only way out: its own worker, through Orca's frame API (`window.orca`). Everything the panel shows comes from
// `sidebar.changed` posts and `sidebar.get`; everything it does is a request the worker carries out.
import { useEffect, useState } from 'react'
import type { View } from '../../orca/src/model'

type Reply = { ok: boolean; message: string }
type Frame = {
  plugin: {
    request(name: string, input?: unknown, options?: { timeoutMs?: number }): Promise<unknown>
    on(event: string, handler: (payload: unknown) => void): { dispose(): void } | void
  }
  shell?: { openExternal(url: string): Promise<{ opened: boolean }> }
}

const frame = (globalThis as unknown as { orca?: Frame }).orca

/** The newest View the worker posted (null until the first read, and where the workspace has no apex project). */
export function useView(): { view: View | null; loaded: boolean } {
  const [state, set] = useState<{ view: View | null; loaded: boolean }>({ view: null, loaded: false })
  useEffect(() => {
    if (!frame) return
    const take = (p: unknown) => set({ view: (p as { view: View | null } | null)?.view ?? null, loaded: true })
    const sub = frame.plugin.on('sidebar.changed', take)
    void frame.plugin.request('sidebar.get').then(take, () => set((s) => ({ ...s, loaded: true })))
    return () => sub?.dispose()
  }, [])
  return state
}

export async function focusWorker(unit: string): Promise<Reply> {
  return (await frame?.plugin.request('sidebar.focus', { unit })) as Reply
}

export async function prAction(kind: 'arm' | 'recheck' | 'merge', pr: number, head: string, admin = false): Promise<Reply> {
  return (await frame?.plugin.request('sidebar.action', { kind, pr, head, admin }, { timeoutMs: 120000 })) as Reply
}

export async function refreshNow(): Promise<void> {
  await frame?.plugin.request('sidebar.refresh', undefined, { timeoutMs: 120000 })
}

export function openUrl(url: string): void {
  void frame?.shell?.openExternal(url)
}

/** The time now, ticking each second while the panel is shown (elapsed times count up between reads). */
export function useNow(): number {
  const [now, set] = useState(() => Date.now())
  useEffect(() => {
    const t = setInterval(() => set(Date.now()), 1000)
    return () => clearInterval(t)
  }, [])
  return now
}
