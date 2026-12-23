// The panel <-> worker contract: ui/bridge.ts and src/worker.ts both follow it.
import type { View } from './model'

export {}

type Reply = { ok: boolean; message: string }

declare module 'orca' {
  interface PluginRequests {
    /** The View of the workspace in view, read now; null where it has no apex project. */
    'sidebar.get': { output: { view: View | null } }
    /** The same, after reading the cost and the pull requests again. */
    'sidebar.refresh': { output: { view: View | null } }
    /** Show the terminal of a worker of the run (by its unit), or its workspace. */
    'sidebar.focus': { input: { unit: string }; output: Reply }
    /** A pull request's action, as the owner pressed it. */
    'sidebar.action': { input: { kind: 'arm' | 'recheck' | 'merge'; pr: number; head: string; admin: boolean }; output: Reply }
  }
  interface PluginPanelEvents {
    /** Posted to every open panel after each read. */
    'sidebar.changed': { view: View | null }
  }
}
