// The panel <-> worker contract: the page's host.ts and src/worker.ts both follow it.
import type { Live } from './live.ts'
import type { Picture, Time } from './reader/shape.ts'

export type Sidebar = {
  picture: Picture | null // the last one that was read; null before the first, and with `none`
  none: boolean // the workspace in view has no Apex project
  since: Time | null // set while nothing can be read: when `picture` was
  live: Record<string, Record<string, Live>> // by item, by agent
}
/** A click's answer. `url` is for the panel to open in the browser, which only it may do. */
export type Opened = { ok: boolean; message: string; url?: string }

declare module 'orca' {
  interface PluginRequests {
    /** The workspace in view, read now. */
    'sidebar.get': { output: Sidebar }
    /** The same with another row's item in the picture: a phase, or a heal with runs here. It stays until another is asked for. */
    'sidebar.item': { input: { id: string }; output: Sidebar }
    /** The same, after asking every program again. */
    'sidebar.refresh': { output: Sidebar }
    /** An agent's tab or workspace; without `agent` the lead's chat; with `report`, or once it is done, the agent's report. */
    'sidebar.open': { input: { item: string; agent?: string; report?: boolean }; output: Opened }
  }
  interface PluginPanelEvents {
    /** Posted to every open panel after each read. */
    'sidebar.changed': Sidebar
  }
}
