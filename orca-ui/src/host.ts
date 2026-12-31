// The only file that speaks to Orca: the seven things the page asks of its host.
import type { Opened, Sidebar } from '../../orca/src/protocol.ts'

export type Theme = 'dark' | 'light'
export type Host = {
  /** Hears of the picture: the current one first, then each new one. Returns how to stop. */
  pictures(take: (sidebar: Sidebar) => void): () => void
  load(id: string): Promise<Sidebar>
  refresh(): Promise<Sidebar>
  openAgent(item: string, agent?: string): Promise<Opened>
  openReport(item: string, agent: string): Promise<Opened>
  openLink(url: string): void
  theme(take: (theme: Theme) => void): () => void
}

type Frame = {
  theme?: { colorScheme: Theme }
  plugin: {
    request(name: string, input?: unknown, options?: { timeoutMs?: number }): Promise<unknown>
    on(event: string, handler: (payload: unknown) => void): { dispose(): void } | void
  }
  shell?: { openExternal(url: string): Promise<unknown> }
}

export function orcaHost(frame: Frame): Host {
  const ask = <T>(name: string, input?: unknown) => frame.plugin.request(name, input, { timeoutMs: 120000 }) as Promise<T>
  const hear = <T>(event: string, take: (value: T) => void) => {
    const sub = frame.plugin.on(event, (p) => take(p as T))
    return () => sub?.dispose()
  }
  const openLink = (url: string) => void frame.shell?.openExternal(url)
  // only the panel may open the browser, so a click that ends in a link is finished here
  const open = async (input: unknown) => {
    const answer = await ask<Opened>('sidebar.open', input)
    if (answer.url) openLink(answer.url)
    return answer
  }
  return {
    pictures(take) {
      const stop = hear<Sidebar>('sidebar.changed', take)
      void ask<Sidebar>('sidebar.get').then(take)
      return stop
    },
    load: (id) => ask('sidebar.item', { id }),
    refresh: () => ask('sidebar.refresh'),
    // Orca takes JSON alone and refuses a field that is undefined
    openAgent: (item, agent) => open(agent === undefined ? { item } : { item, agent }),
    openReport: (item, agent) => open({ item, agent, report: true }),
    openLink,
    theme(take) {
      if (frame.theme) take(frame.theme.colorScheme)
      return hear<{ colorScheme: Theme }>('theme', (t) => take(t.colorScheme))
    },
  }
}
