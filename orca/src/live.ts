// What each agent does now, heard from Orca as it happens and kept only while the sidebar runs: no file holds it.
import type { Time } from './reader/shape.ts'

export type Live = {
  steps: [Time, string][] // the last three tool calls in words, the oldest first
  ticks: Time[] // the calls of the last five minutes, at most one in 5 s
}

const STEPS = 3
const SPAN = 300
const APART = 5
const LONGEST = 80

const first = (value: unknown) => (typeof value === 'string' ? value.split('\n')[0].trim() : '')
const last = (path: string) => path.replaceAll('\\', '/').split('/').filter(Boolean).at(-1) ?? path

/** One short line for a tool call. A command shows what its agent said it does, else its first line. */
export function inWords(tool: string, input: unknown): string {
  const i = (input ?? {}) as Record<string, unknown>
  const file = first(i.file_path) || first(i.notebook_path)
  const verb = tool === 'Write' ? 'Writing' : tool === 'Read' ? 'Reading' : 'Editing'
  const searched = first(i.pattern) || first(i.query)
  const words = file ? `${verb} ${last(file)}`
    : searched ? `Searching for ${searched}`
    : first(i.description) || first(i.command) || (first(i.url) && `Reading ${first(i.url)}`) || tool
  return words.length > LONGEST ? `${words.slice(0, LONGEST - 1)}…` : words
}

type Call = { workspaceId: string | null; terminalId?: string; tool: string; input: unknown }

export function hearing() {
  const heard = new Map<string, Live>() // by workspace
  const workspaces = new Map<string, string>() // by terminal, from the status events
  return {
    tie(terminalId: string, workspaceId: string): void {
      workspaces.set(terminalId, workspaceId)
    },
    call({ workspaceId, terminalId, tool, input }: Call, at: Time): void {
      const workspace = (terminalId && workspaces.get(terminalId)) || workspaceId
      if (!workspace) return
      const had = heard.get(workspace) ?? { steps: [], ticks: [] }
      const ticks = had.ticks.filter((t) => t > at - SPAN)
      if (at - (ticks.at(-1) ?? -Infinity) >= APART) ticks.push(at)
      heard.set(workspace, { steps: [...had.steps, [at, inWords(tool, input)] as [Time, string]].slice(-STEPS), ticks })
    },
    of(workspaceId: string, now: Time): Live | null {
      const had = heard.get(workspaceId)
      return had ? { steps: had.steps, ticks: had.ticks.filter((t) => t > now - SPAN) } : null
    },
  }
}
