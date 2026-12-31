// Which subphase is open, for the map, the merge and the clock alike.
import type { Agent, Item, Part } from '../../orca/src/reader/shape.ts'
import { partNum } from './words.ts'

/** Its place in `item.parts`: the chosen one, else the one with a question, else the one the lead is at, else one with a failure or
 *  work, else that of a pull request of the owner's, else the one not done in which an agent began last, else the first that is not
 *  done, else the last. A part whose agents are all done stays active until it is closed, so the first would not be the work. */
export function openPart(item: Item, chosen: string | null): number {
  const holds = (state: Agent['state']) => (p: Part) => p.steps.some((s) => s.agents.some((a) => a.state === state))
  const theirs = item.prs?.find((p) => p.owner_merges)
  const last = (p: Part) => Math.max(0, ...p.steps.flatMap((s) => s.agents).map((a) => a.started ?? a.ended ?? 0))
  const latest = Math.max(0, ...item.parts.filter((p) => p.state !== 'done').map(last))
  const tries = [
    (p: Part) => chosen !== null && partNum(p, item) === chosen, holds('asking'), (p: Part) => p.num !== null && p.num === item.lead.doing?.part,
    holds('failed'), holds('working'), (p: Part) => theirs !== undefined && p.num === theirs.part,
    (p: Part) => p.state !== 'done' && latest > 0 && last(p) === latest, (p: Part) => p.state !== 'done',
  ]
  for (const fits of tries) {
    const at = item.parts.findIndex(fits)
    if (at >= 0) return at
  }
  return item.parts.length - 1
}
